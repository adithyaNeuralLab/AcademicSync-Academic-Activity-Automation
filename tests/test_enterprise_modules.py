"""Comprehensive tests for all AcademicSync v1.0 enterprise modules and web backend."""

import io
import json
import tempfile
import threading
import unittest
import urllib.request
import zipfile
from pathlib import Path

from academicsync import (
    AcademicSyncEngine,
    AuthorizationError,
    BloomLevel,
    ConflictError,
    CourseworkEvaluationManager,
    DocumentRepository,
    EventActivityManager,
    ExaminationManager,
    FacultyPortfolioManager,
    GovernanceManager,
    MeetingManager,
    MentoringManager,
    NewsletterGenerator,
    NotificationService,
    PerformanceAnalyticsManager,
    PlacementManager,
    PolicyManager,
    QuestionBankManager,
    ResearchManager,
    SQLiteStore,
    TimetableManager,
    builtin_vtu_2022_policy,
    create_demo_workspace,
)
from academicsync.web_server import AcademicSyncBackend, create_server


class TestEnterpriseModules(unittest.TestCase):
    def test_policies_vtu_three_gate(self) -> None:
        pm = PolicyManager()
        vtu = pm.set_active_policy("VTU-2022")
        self.assertEqual(vtu.min_attendance_pct, 85.0)
        # Edge case: high CIE (35/50 = 70%) + low SEE (14/50 = 28% < 35%) => total 49% >= 40% BUT FAILS SEE gate!
        res_fail = vtu.evaluate_exam_result(cie_obtained=35, cie_max=50, see_obtained=14, see_max=50)
        self.assertTrue(res_fail["cie_pass"])
        self.assertFalse(res_fail["see_pass"])
        self.assertFalse(res_fail["passed"])
        self.assertEqual(res_fail["letter_grade"], "F")

        # Passing all 3 gates: CIE 20/50 (40%), SEE 20/50 (40% >= 35%), total 40%
        res_pass = vtu.evaluate_exam_result(cie_obtained=20, cie_max=50, see_obtained=20, see_max=50)
        self.assertTrue(res_pass["passed"])
        self.assertEqual(res_pass["letter_grade"], "P")

    def test_governance_rbac_redaction_and_encrypted_backup(self) -> None:
        gov = GovernanceManager()
        gov.add_unit("U1", "Apex Tech", "CSE", "B.Tech CSE", "2026-27", 120, "Dr. Rao")
        gov.register_user("U_HOD", "Dr. Rao", ["hod"], "CSE", email="hod@apex.edu")
        gov.register_user("U_FAC", "Prof. Sen", ["faculty"], "CSE")

        gov.authorize("U_HOD", "approve_documents")
        with self.assertRaises(AuthorizationError):
            gov.authorize("U_FAC", "approve_documents")

        gov.retention.mask_pii_in_exports = True
        redacted = gov.redact_pii({"email": "hod@apex.edu", "phone": "9876543210"})
        self.assertTrue(redacted["email"].startswith("ho***@"))
        self.assertTrue(redacted["phone"].endswith("3210"))

        with tempfile.TemporaryDirectory() as tmpdir:
            bk = Path(tmpdir) / "backup.asbak"
            payload = {"institution": {"name": "Apex Tech"}, "count": 42}
            gov.create_encrypted_backup(payload, "SecretPass#2026", bk)
            restored = gov.restore_encrypted_backup(bk, "SecretPass#2026")
            self.assertEqual(restored, payload)
            with self.assertRaises(AuthorizationError):
                gov.restore_encrypted_backup(bk, "WrongPass123")

    def test_timetable_leave_substitution_and_auto_lesson_plan(self) -> None:
        tt = TimetableManager()
        tt.add_room("LH1", "Hall 1", "lecture", 60)
        tt.add_room("LAB1", "Lab 1", "lab", 30)
        tt.set_faculty_availability("F1", [(0, 1), (0, 2), (2, 1), (4, 1)])
        gen = tt.generate_timetable(
            [
                {"course_code": "CS101", "faculty_id": "F1", "hours_per_week": 2, "section": "A", "session_type": "lecture"},
                {"course_code": "CS101L", "faculty_id": "F1", "hours_per_week": 1, "section": "A", "session_type": "lab"},
            ]
        )
        self.assertEqual(gen["placed_count"], 3)
        self.assertEqual(gen["conflicts"], [])

        # F1 takes leave on Monday 2026-08-03; F2 is free and knows CS101
        leave = tt.request_leave_with_substitution(
            "LV1",
            "F1",
            "2026-08-03",
            "2026-08-03",
            candidate_faculty_ids=["F2", "F3"],
            faculty_expertise={"F2": ["CS101", "CS101L"]},
        )
        self.assertGreater(len(leave.substitutions), 0)
        self.assertEqual(leave.substitutions[0]["substitute_faculty_id"], "F2")
        eff = tt.effective_schedule_for_date("2026-08-03")
        self.assertTrue(any(r["is_substituted"] and r["effective_faculty_id"] == "F2" for r in eff))

        # Automated lesson plan generator
        engine = create_demo_workspace()
        topics = [
            {"unit_number": 1, "unit_title": "Intro", "topic_title": "Basics", "hours": 2.0},
            {"unit_number": 1, "unit_title": "Intro", "topic_title": "Architecture", "hours": 2.0},
        ]
        created = engine.lesson_plans.generate_automated_lesson_plan(
            "CS302", topics, engine.calendar, "FALL2026", weekday_slots={1: 2.0, 3: 2.0}
        )
        self.assertEqual(len(created), 2)

    def test_question_bank_exams_and_coursework(self) -> None:
        qb = QuestionBankManager()
        qb.add_question("Q1", "CS101", "Define normalization.", 5, "CO1", BloomLevel.REMEMBER, "easy", 1)
        qb.add_question("Q2", "CS101", "Design an ER diagram.", 10, "CO1", BloomLevel.CREATE, "medium", 1)
        qb.add_question("Q3", "CS101", "Analyze 2PL protocol.", 10, "CO2", BloomLevel.ANALYZE, "hard", 2)
        paper = qb.generate_question_paper("P1", "CS101", "Midterm", [{"co_code": "CO1", "marks": 10}, {"co_code": "CO2", "marks": 10}])
        self.assertEqual(paper.total_marks, 20.0)
        cov = qb.analyze_co_coverage("P1", ["CO1", "CO2", "CO3"])
        self.assertEqual(cov["missing_cos"], ["CO3"])

        ex = ExaminationManager()
        ex.schedule_exam("E1", "CS101", "SEE", "see", "2026-12-10", 100, paper_id="P1")
        ex.update_evaluation_status("E1", "evaluated")
        vtu = builtin_vtu_2022_policy()
        ex.process_student_result("Fall2026", "CS101", "S1", 30, 50, 15, 50, policy=vtu)
        self.assertFalse(ex.results[("Fall2026", "CS101", "S1")].passed)
        ex.record_revaluation("Fall2026", "CS101", "S1", new_see_marks=25, remarks="Re-totaled", policy=vtu)
        self.assertTrue(ex.results[("Fall2026", "CS101", "S1")].passed)

        cw = CourseworkEvaluationManager()
        cw.create_task("MP1", "CS101", "Mini Project", "mini_project", "2026-10-01", [{"name": "Design", "max_marks": 10}, {"name": "Demo", "max_marks": 10}])
        sub = cw.record_submission_and_evaluate("MP1", "S1", "2026-10-03", {"Design": 8, "Demo": 9}, plagiarism_pct=25.0)
        self.assertTrue(sub.is_late)
        self.assertTrue(sub.plagiarism_flagged)
        self.assertEqual(sub.total_marks, 17.0)

    def test_accreditation_research_portfolio_events_placement_newsletter(self) -> None:
        engine = create_demo_workspace()
        sfr = engine.accreditation.calculate_nba_faculty_indicators(total_students=120, total_faculty=8, phd_faculty=4)
        self.assertEqual(sfr["student_faculty_ratio"], 15.0)
        self.assertEqual(sfr["sfr_score_out_of_20"], 20.0)

        cert = engine.institutional_events.generate_certificate("EVT-HACK", "24CS001", engine.institution.name, fmt="html")
        self.assertIn("Aarav Patel", cert["content"])

        cites = engine.research.citation_metrics("FAC01")
        self.assertEqual(cites["h_index"], 1)
        self.assertEqual(cites["i10_index"], 1)

        with tempfile.TemporaryDirectory() as tmpdir:
            files = engine.generate_newsletter_bundle(tmpdir, formats=("md", "html", "pdf", "docx"))
            self.assertEqual(len(files), 4)
            pdf_bytes = (Path(tmpdir) / "department_newsletter.pdf").read_bytes()
            self.assertTrue(pdf_bytes.startswith(b"%PDF-1.4"))
            self.assertIn(b"%%EOF", pdf_bytes)
            docx_path = Path(tmpdir) / "department_newsletter.docx"
            with zipfile.ZipFile(docx_path, "r") as zf:
                self.assertIn("word/document.xml", zf.namelist())

    def test_compliance_dms_meetings_ai_connectors_templates(self) -> None:
        engine = create_demo_workspace()
        comp = engine.run_compliance_audit(dispatch_notifications=True)
        self.assertGreaterEqual(comp["compliance_score"], 0.0)
        self.assertGreater(len(engine.notifications.outbox), 0)

        # AI assistant
        bloom = engine.ai.recommend_bloom_level("Design and architect a distributed database")
        self.assertEqual(bloom["bloom_level"], BloomLevel.CREATE)
        draft = engine.ai.draft_academic_report("D1", "IQAC Review", {"compliance": comp["compliance_score"]})
        self.assertEqual(draft.approval_status, "pending_faculty_approval")
        draft.approve("FAC01", "Verified")
        self.assertEqual(draft.approval_status, "approved")

        # Connectors: Google, Outlook, ICS, XLSX roundtrip
        gcal = engine.connectors.export_google_calendar_payload(engine.calendar.list_events())
        outlook = engine.connectors.export_outlook_calendar_payload(engine.calendar.list_events())
        tt_ics = engine.connectors.export_timetable_ics([s.to_dict() for s in engine.timetable.slots.values()], "2026-08-03")
        self.assertGreater(len(gcal), 0)
        self.assertGreater(len(outlook), 0)
        self.assertIn("RRULE:FREQ=WEEKLY", tt_ics)

        with tempfile.TemporaryDirectory() as tmpdir:
            xlsx = Path(tmpdir) / "marks.xlsx"
            engine.connectors.write_xlsx(xlsx, "Marks", ["Student", "Marks"], [["24CS001", 24], ["24CS002", 25]])
            rows = engine.connectors.read_xlsx(xlsx)
            self.assertEqual(len(rows), 2)
            self.assertEqual(rows[0]["Student"], "24CS001")

        # Official report templates
        for tmpl in ("AICTE", "NBA", "NAAC", "VTU", "IQAC"):
            rep = engine.generate_official_report(tmpl)
            self.assertEqual(rep["template_id"], tmpl)

    def test_sqlite_store_and_http_backend(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "test.db"
            engine = create_demo_workspace()
            engine.save_to_db(db_path, workspace_id="ws1", snapshot_label="v1")
            loaded = AcademicSyncEngine.load_from_db(db_path, workspace_id="ws1")
            self.assertEqual(loaded.status_overview()["courses"], 2)

            backend = AcademicSyncBackend(db_path=db_path, workspace_id="ws1")
            st, dash = backend.handle_api("GET", "/api/dashboard")
            self.assertEqual(st, 200)
            self.assertEqual(dash["overview"]["courses"], 2)

            st2, doc = backend.handle_api(
                "POST",
                "/api/dms/approve",
                body={"doc_id": "DOC-CS301-CF", "approve": True},
                actor="USR-HOD",
            )
            self.assertEqual(st2, 200)
            self.assertEqual(doc["approval_status"], "approved")

            st3, events = backend.handle_api("GET", "/api/events/stream", query={"since": ["0"]})
            self.assertEqual(st3, 200)
            self.assertGreater(len(events["events"]), 0)

            st4, ai_res = backend.handle_api(
                "POST",
                "/api/ai/analyze",
                body={"mode": "bloom", "text": "Evaluate distributed consensus protocols"},
            )
            self.assertEqual(st4, 200)
            self.assertEqual(ai_res["bloom_level"], BloomLevel.EVALUATE)

            self.assertTrue((backend.static_dir / "index.html").exists())


if __name__ == "__main__":
    unittest.main()
