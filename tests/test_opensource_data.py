"""Validation tests against real open-source UCI datasets and published university calendars."""

import unittest
from pathlib import Path

from academicsync import AcademicSyncEngine, BloomLevel, EventType, InstitutionInfo


DATA_DIR = Path(__file__).resolve().parents[1] / "examples" / "data"


class TestOpenSourceAcademicValidation(unittest.TestCase):
    def test_uci_student_performance_dataset_accuracy(self) -> None:
        mat_path = DATA_DIR / "student-mat.csv"
        por_path = DATA_DIR / "student-por.csv"
        self.assertTrue(mat_path.exists(), "UCI student-mat.csv fixture missing")
        self.assertTrue(por_path.exists(), "UCI student-por.csv fixture missing")

        engine = AcademicSyncEngine(
            InstitutionInfo(
                name="Open-Source Validation Institution",
                department="Mathematics & Languages",
                academic_year="2025-26",
                semester="Annual",
            )
        )
        mat_rows = engine.connectors.parse_uci_student_performance_csv(mat_path.read_text(encoding="utf-8"))
        por_rows = engine.connectors.parse_uci_student_performance_csv(por_path.read_text(encoding="utf-8"))

        self.assertEqual(len(mat_rows), 395)
        self.assertEqual(len(por_rows), 649)

        # Load all 395 Mathematics students into AcademicSync assessments & outcomes
        engine.add_course("MATH101", "Secondary Mathematics", credits=4)
        engine.outcomes.add_program_outcome("PO1", "Quantitative Reasoning", "Mathematical problem solving")
        engine.outcomes.add_course_outcome("MATH101", "CO1", "Apply algebra and calculus concepts", BloomLevel.APPLY, target_percentage=50.0)
        engine.outcomes.set_co_po_mapping("MATH101", "CO1", "PO1", 3)

        engine.assessments.add_component("G1", "MATH101", "Period 1", max_marks=20, weightage=25, co_weights={"CO1": 0.4})
        engine.assessments.add_component("G2", "MATH101", "Period 2", max_marks=20, weightage=25, co_weights={"CO1": 0.6})
        engine.assessments.add_component("G3", "MATH101", "Final Exam", max_marks=20, weightage=50, co_weights={"CO1": 1.0})

        for row in mat_rows:
            sid = row["student_id"]
            engine.add_student(sid, sid, current_semester=1)
            engine.assessments.record_score("MATH101", "G1", sid, row["g1"])
            engine.assessments.record_score("MATH101", "G2", sid, row["g2"])
            engine.assessments.record_score("MATH101", "G3", sid, row["g3"])

        sheet = engine.assessments.course_marksheet("MATH101", pass_percentage=50.0)
        self.assertEqual(sheet["statistics"]["student_count"], 395)

        # Verify mean G3 aligns with known UCI Math dataset mean (~10.42 / 20 => ~52.1%)
        mean_g3 = sum(r["g3"] for r in mat_rows) / len(mat_rows)
        self.assertAlmostEqual(mean_g3, 10.415, places=2)

        # Predictive risk engine accuracy: students with failures > 0 or low G1+G2 or high absences
        high_risk_predicted = []
        actual_failures = set()
        for row in mat_rows:
            if not row["passed"]:
                actual_failures.add(row["student_id"])
            pred = engine.analytics.predict_student_risk(
                student_id=row["student_id"],
                attendance_pct=row["attendance_pct"],
                internal_pct=row["internal_pct"],
                past_backlogs=row["failures"],
                required_attendance=85.0,
            )
            if pred["risk_level"] in {"high", "medium"}:
                high_risk_predicted.append(row["student_id"])

        # Majority of high/medium-risk flagged students should overlap with actual failing/struggling cohort
        overlap = len(set(high_risk_predicted) & actual_failures)
        precision_proxy = overlap / max(len(high_risk_predicted), 1)
        self.assertGreater(precision_proxy, 0.70)

        # Verify CO attainment calculation runs cleanly over 395 real student rows
        att = engine.calculate_course_attainment("MATH101")
        self.assertEqual(att["co_attainment"][0]["evaluated_students"], 395)

    def test_vtu_real_calendar_and_regulation_validation(self) -> None:
        """Validate against published VTU Odd Semester 2025-26 calendar and 2022 Three-Gate rules."""
        engine = AcademicSyncEngine(
            InstitutionInfo(
                name="VTU Affiliated Engineering College",
                department="Computer Science & Engineering",
                academic_year="2025-26",
                semester="Odd 2025-26",
            )
        )
        engine.policies.set_active_policy("VTU-2022")

        # VTU Odd Semester (V & VII Sem): Commencement 2025-08-04, Last Working Day 2025-12-04
        # Theory Exams: 2025-12-06 to 2026-01-03
        engine.calendar.add_term("VTU-ODD-25", "VTU Odd Sem 2025-26", "2025-08-04", "2025-12-04", working_weekdays=[0, 1, 2, 3, 4, 5])
        engine.calendar.add_holiday("INDEP", "Independence Day", "2025-08-15")
        engine.calendar.add_holiday("GANDHI", "Gandhi Jayanti", "2025-10-02")
        engine.calendar.add_event("SEE-25", "VTU Theory Examinations", "2025-12-06", "2026-01-03", event_type=EventType.EXAM)

        cal_sum = engine.calendar.summary("VTU-ODD-25")
        self.assertGreaterEqual(cal_sum["instructional_days"], 100)

        # Verify VTU 85% attendance rule enforcement via active policy
        engine.add_course("BCS501", "Software Engineering & Project Management", credits=4)
        engine.add_student("1VT23CS001", "Student A")
        engine.add_student("1VT23CS002", "Student B")
        engine.enroll_students("BCS501", ["1VT23CS001", "1VT23CS002"])
        # 5 sessions: Student A attends 5/5 (100%), Student B attends 4/5 (80% -> short under VTU 85%!)
        for idx, dt in enumerate(["2025-08-04", "2025-08-05", "2025-08-06", "2025-08-07", "2025-08-08"], start=1):
            engine.attendance.record_session(
                f"S{idx}",
                "BCS501",
                dt,
                {"1VT23CS001": "present", "1VT23CS002": "present" if idx <= 4 else "absent"},
            )
        dossier = engine.course_dossier_data("BCS501")
        self.assertEqual(dossier["attendance"]["required_pct"], 85.0)
        self.assertEqual(dossier["attendance"]["shortage_count"], 1)


if __name__ == "__main__":
    unittest.main()
