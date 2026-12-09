"""Unified AcademicSync automation engine, persistence, SQLite store, and demo workspace."""

from __future__ import annotations

import json
from datetime import date, datetime
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence

from .accreditation import AccreditationManager
from .ai_assistant import AcademicAIAssistant
from .analytics import PerformanceAnalyticsManager
from .assessment import InternalAssessmentManager
from .attendance import AttendanceManager
from .calendar import AcademicCalendarManager
from .compliance import ComplianceEngine
from .connectors import ConnectorManager
from .dms import DocumentRepository
from .documentation import DocumentationGenerator
from .events import EventActivityManager
from .examination import ExaminationManager
from .exceptions import ConflictError, NotFoundError
from .governance import GovernanceManager
from .lesson_plan import LessonPlanManager
from .meetings import MeetingManager
from .mentoring import MentoringManager
from .models import (
    ActivityCategory,
    ActivityLogEntry,
    AttendanceStatus,
    BloomLevel,
    Course,
    EventType,
    InstitutionInfo,
    LessonStatus,
    Student,
    parse_date,
)
from .newsletter import NewsletterGenerator
from .notifications import NotificationService
from .outcomes import OutcomeMappingManager
from .placement import PlacementManager
from .policies import PolicyManager
from .portfolio import FacultyPortfolioManager
from .projects import CourseworkEvaluationManager
from .question_bank import QuestionBankManager
from .research import ResearchManager
from .storage import SQLiteStore
from .students import StudentInformationManager
from .templates import ReportTemplateRegistry
from .timetable import TimetableManager
from .workload import WorkloadManager


class AcademicSyncEngine:
    """Unified facade coordinating all AcademicSync academic automation modules."""

    def __init__(self, institution: Optional[InstitutionInfo] = None) -> None:
        self.institution = institution or InstitutionInfo(
            name="Academic Institution",
            department="Department",
            academic_year="2026-27",
            semester="Fall 2026",
        )
        self.courses: Dict[str, Course] = {}
        self.students: Dict[str, Student] = {}
        self.enrollments: Dict[str, List[str]] = {}

        # Core v0.1 managers
        self.calendar = AcademicCalendarManager()
        self.lesson_plans = LessonPlanManager()
        self.outcomes = OutcomeMappingManager()
        self.attendance = AttendanceManager()
        self.assessments = InternalAssessmentManager()
        self.workload = WorkloadManager()
        self.activity_log: List[ActivityLogEntry] = []

        # Enterprise v1.0 managers
        self.policies = PolicyManager()
        self.governance = GovernanceManager()
        self.sim = StudentInformationManager()
        self.timetable = TimetableManager()
        self.analytics = PerformanceAnalyticsManager()
        self.accreditation = AccreditationManager()
        self.question_bank = QuestionBankManager()
        self.examinations = ExaminationManager()
        self.portfolios = FacultyPortfolioManager()
        self.mentoring = MentoringManager()
        self.institutional_events = EventActivityManager()
        self.coursework = CourseworkEvaluationManager()
        self.placement = PlacementManager()
        self.research = ResearchManager()
        self.compliance = ComplianceEngine()
        self.notifications = NotificationService()
        self.dms = DocumentRepository()
        self.meetings = MeetingManager()
        self.ai = AcademicAIAssistant()
        self.connectors = ConnectorManager()
        self.templates = ReportTemplateRegistry()

    def log_activity(
        self,
        category: ActivityCategory | str,
        title: str,
        details: str,
        actor: str = "system",
        course_code: Optional[str] = None,
    ) -> ActivityLogEntry:
        cat = category if isinstance(category, ActivityCategory) else ActivityCategory(category)
        entry = ActivityLogEntry(
            entry_id=f"ACT-{len(self.activity_log) + 1:04d}",
            timestamp=datetime.now(),
            category=cat,
            title=title,
            details=details,
            actor=actor,
            course_code=course_code,
        )
        self.activity_log.append(entry)
        return entry

    def add_course(
        self,
        code: str,
        title: str,
        credits: float,
        semester: Optional[str] = None,
        department: Optional[str] = None,
        lecture_hours_per_week: float = 3.0,
        tutorial_hours_per_week: float = 0.0,
        practical_hours_per_week: float = 0.0,
        faculty_id: Optional[str] = None,
        max_internal_marks: float = 40.0,
    ) -> Course:
        if code in self.courses:
            raise ConflictError(f"Course '{code}' already exists.")
        course = Course(
            code=code,
            title=title,
            credits=float(credits),
            semester=semester or self.institution.semester,
            department=department or self.institution.department,
            lecture_hours_per_week=float(lecture_hours_per_week),
            tutorial_hours_per_week=float(tutorial_hours_per_week),
            practical_hours_per_week=float(practical_hours_per_week),
            faculty_id=faculty_id,
            max_internal_marks=float(max_internal_marks),
        )
        self.courses[code] = course
        self.enrollments.setdefault(code, [])
        self.log_activity(ActivityCategory.EVENT, "Course registered", f"{code}: {title}", course_code=code)
        return course

    def get_course(self, course_code: str) -> Course:
        if course_code not in self.courses:
            raise NotFoundError(f"Course '{course_code}' not found.")
        return self.courses[course_code]

    def add_student(
        self,
        student_id: str,
        name: str,
        program: Optional[str] = None,
        semester: Optional[str] = None,
        section: str = "A",
        email: str = "",
        usn: str = "",
        department: Optional[str] = None,
        admission_year: int = 2024,
        current_semester: int = 5,
    ) -> Student:
        if student_id in self.students:
            raise ConflictError(f"Student '{student_id}' already exists.")
        student = Student(
            student_id=student_id,
            name=name,
            program=program or self.institution.program,
            semester=semester or self.institution.semester,
            section=section,
            email=email,
        )
        self.students[student_id] = student
        if student_id not in self.sim.profiles:
            self.sim.register_student(
                student_id=student_id,
                name=name,
                usn=usn or student_id,
                program=program or self.institution.program,
                department=department or self.institution.department,
                admission_year=admission_year,
                current_semester=current_semester,
                section=section,
                email=email,
            )
        return student

    def enroll_students(self, course_code: str, student_ids: Iterable[str]) -> List[str]:
        self.get_course(course_code)
        roster = self.enrollments.setdefault(course_code, [])
        for sid in student_ids:
            if sid not in self.students:
                raise NotFoundError(f"Student '{sid}' not found.")
            if sid not in roster:
                roster.append(sid)
            if sid in self.sim.profiles:
                self.sim.register_courses(sid, self.institution.semester, [course_code])
        roster.sort()
        return list(roster)

    def sync_lesson_plan_to_calendar(
        self,
        course_code: str,
        term_id: str,
        weekday_slots: Sequence[int] | Dict[int, float],
        start_date: Optional[date | str] = None,
        only_pending: bool = True,
    ) -> List[Any]:
        """Auto-schedule lesson plan topics onto instructional calendar dates."""
        self.get_course(course_code)
        updated = self.lesson_plans.auto_schedule_topics(
            course_code=course_code,
            calendar=self.calendar,
            term_id=term_id,
            weekday_slots=weekday_slots,
            start_date=start_date,
            only_pending=only_pending,
        )
        self.log_activity(
            ActivityCategory.LESSON_PLAN,
            "Lesson plan synced to calendar",
            f"Scheduled {len(updated)} topic(s) for {course_code} on term {term_id}.",
            course_code=course_code,
        )
        return updated

    def record_class_session(
        self,
        session_id: str,
        course_code: str,
        session_date: date | str,
        attendance_records: Dict[str, AttendanceStatus | str],
        topic_id: Optional[str] = None,
        topic: str = "",
        hours: float = 1.0,
        remarks: str = "",
    ) -> Dict[str, Any]:
        """Record attendance and optionally mark a lesson-plan topic as delivered."""
        self.get_course(course_code)
        sess_date = parse_date(session_date)
        topic_title = topic
        lesson_topic = None
        if topic_id:
            lesson_topic = self.lesson_plans.record_delivery(
                topic_id=topic_id,
                actual_date=sess_date,
                actual_hours=hours,
                status=LessonStatus.COMPLETED,
                remarks=remarks,
            )
            if not topic_title:
                topic_title = lesson_topic.topic_title

        session = self.attendance.record_session(
            session_id=session_id,
            course_code=course_code,
            session_date=sess_date,
            records=attendance_records,
            topic=topic_title,
            hours=hours,
        )
        self.log_activity(
            ActivityCategory.ATTENDANCE,
            "Class session recorded",
            f"Session {session_id} ({sess_date.isoformat()}) for {course_code}: {len(attendance_records)} students marked.",
            course_code=course_code,
        )
        return {"session": session, "lesson_topic": lesson_topic}

    def calculate_course_attainment(
        self,
        course_code: str,
        direct_weight: Optional[float] = None,
        indirect_weight: Optional[float] = None,
    ) -> Dict[str, Any]:
        """Calculate CO and PO/PSO attainment for a course using active policy & assessments."""
        self.get_course(course_code)
        pol = self.policies.get_active_policy()
        dw = direct_weight if direct_weight is not None else pol.obe_direct_weight
        iw = indirect_weight if indirect_weight is not None else pol.obe_indirect_weight
        components = self.assessments.list_components(course_code)
        scores = self.assessments.list_scores(course_code)
        thresholds = tuple((float(a), int(b)) for a, b in pol.obe_level_thresholds)
        result = self.outcomes.calculate_attainment(
            course_code=course_code,
            components=components,
            scores=scores,
            direct_weight=dw,
            indirect_weight=iw,
            level_thresholds=thresholds,
        )
        self.log_activity(
            ActivityCategory.OUTCOMES,
            "CO/PO attainment computed",
            f"Average CO attainment for {course_code}: {result['average_co_attainment']}/3.0.",
            course_code=course_code,
        )
        return result

    def run_compliance_audit(self, as_of: Optional[date | str] = None, dispatch_notifications: bool = False) -> Dict[str, Any]:
        """Execute institutional compliance audit across all academic modules."""
        report = self.compliance.audit_workspace(
            courses=self.courses,
            enrollments=self.enrollments,
            lesson_plans=self.lesson_plans,
            attendance=self.attendance,
            assessments=self.assessments,
            outcomes=self.outcomes,
            workload=self.workload,
            portfolios=self.portfolios,
            accreditation=self.accreditation,
            mentoring=self.mentoring,
            meetings=self.meetings,
            as_of=as_of,
        )
        if dispatch_notifications:
            self.notifications.dispatch_from_compliance(report)
        return report

    def generate_newsletter_bundle(
        self,
        output_dir: str | Path,
        formats: tuple[str, ...] = ("md", "html", "pdf", "docx"),
        extra_achievements: Optional[List[str]] = None,
    ) -> List[str]:
        """Collect institutional highlights and generate semester newsletter in PDF/DOCX/HTML/MD."""
        gen = NewsletterGenerator(self.institution)
        pubs = [p.to_dict() for p in self.research.publications.values()]
        fdps_certs: List[Dict[str, Any]] = []
        for fid, port in self.portfolios.portfolios.items():
            for f in port.fdps:
                fdps_certs.append({"faculty_id": fid, **f})
            for c in port.certifications:
                fdps_certs.append({"faculty_id": fid, **c})
        placements = [
            {
                **a.to_dict(),
                "company_name": self.placement.drives[a.drive_id].company_name if a.drive_id in self.placement.drives else a.drive_id,
            }
            for a in self.placement.applications.values()
            if a.offer_received
        ]
        internships = [i.to_dict() for i in self.placement.internships.values()]
        events = [e.to_dict() for e in self.institutional_events.events.values()]
        projects = [t.to_dict() for t in self.coursework.tasks.values() if "project" in t.task_type]
        highlights = gen.collect_highlights(
            publications=pubs,
            fdps_and_certs=fdps_certs,
            placements=placements,
            internships=internships,
            events=events,
            project_demos=projects,
            extra_achievements=extra_achievements,
        )
        return gen.export_bundle(highlights, output_dir=output_dir, formats=formats)

    def generate_official_report(self, template_id: str) -> Dict[str, Any]:
        """Generate an official AICTE/NBA/NAAC/VTU/IQAC/Audit report using workspace data."""
        pol = self.policies.get_active_policy()
        comp_audit = self.run_compliance_audit()
        wk = self.workload.department_summary() if self.workload.faculty else {}
        nba_readiness = self.accreditation.readiness_report("NBA")
        naac_readiness = self.accreditation.readiness_report("NAAC")
        pred = self.analytics.institutional_predictive_report(
            list(self.courses.keys()),
            self.sim,
            self.attendance,
            self.assessments,
            self.lesson_plans,
            self.workload,
            required_attendance=pol.min_attendance_pct,
        )
        co_att_summary = {
            cc: self.calculate_course_attainment(cc)["average_co_attainment"]
            for cc in self.courses
            if self.outcomes.list_course_outcomes(cc) and self.assessments.list_components(cc)
        }
        context = {
            "institution_profile": self.institution.to_dict(),
            "faculty_workload": wk,
            "student_intake_progression": self.sim.batch_summary(),
            "research_patents": self.research.research_summary(),
            "research_summary": self.research.research_summary(),
            "placements": self.placement.placement_statistics(len(self.students) or None),
            "placement_statistics": self.placement.placement_statistics(len(self.students) or None),
            "co_po_attainment": co_att_summary,
            "obe_attainment": co_att_summary,
            "nba_readiness": nba_readiness,
            "naac_readiness": naac_readiness,
            "accreditation_readiness": {"NBA": nba_readiness["score_percentage"], "NAAC": naac_readiness["score_percentage"]},
            "compliance_scorecard": comp_audit,
            "predictive_risks": pred,
            "fdp_certifications": self.portfolios.summary_stats(),
            "mentoring_action_plans": self.mentoring.mentor_summary(),
            "meetings_mom": {"total_meetings": len(self.meetings.meetings), "overdue_actions": len(self.meetings.overdue_action_items())},
            "dms_approvals": {"total_documents": len(self.dms.documents)},
        }
        return self.templates.render_report(template_id, context)

    def dashboard_snapshot(self) -> Dict[str, Any]:
        """Return comprehensive dashboard data for interactive charts and web UI."""
        pol = self.policies.get_active_policy()
        course_codes = sorted(self.courses.keys())
        syllabus_chart = [
            self.lesson_plans.course_progress(cc)
            for cc in course_codes
            if self.lesson_plans.list_topics(course_code=cc)
        ]
        attendance_heatmap: List[Dict[str, Any]] = []
        for cc in course_codes:
            if self.attendance.list_sessions(course_code=cc):
                att_sum = self.attendance.course_summary(
                    cc,
                    student_ids=self.enrollments.get(cc) or None,
                    required_pct=pol.min_attendance_pct,
                    condonation_pct=pol.condonation_attendance_pct,
                    warning_pct=pol.warning_attendance_pct,
                )
                attendance_heatmap.append(att_sum)

        co_po_summary = [
            self.calculate_course_attainment(cc)
            for cc in course_codes
            if self.outcomes.list_course_outcomes(cc) and self.assessments.list_components(cc)
        ]
        workload_dist = self.workload.department_summary() if self.workload.faculty else {"faculty_reports": []}
        predictive = self.analytics.institutional_predictive_report(
            course_codes,
            self.sim,
            self.attendance,
            self.assessments,
            self.lesson_plans,
            self.workload,
            required_attendance=pol.min_attendance_pct,
        )
        compliance = self.run_compliance_audit()
        nba = self.accreditation.readiness_report("NBA")
        naac = self.accreditation.readiness_report("NAAC")

        dept_comparison: Dict[str, Dict[str, Any]] = {}
        for unit in self.governance.units.values():
            dept_comparison[unit.department] = {
                "department": unit.department,
                "programme": unit.programme,
                "intake": unit.intake,
                "hod_name": unit.hod_name,
            }

        return {
            "overview": self.status_overview(),
            "active_policy": pol.to_dict(),
            "department_comparisons": list(dept_comparison.values()),
            "syllabus_completion": syllabus_chart,
            "attendance_heatmap": attendance_heatmap,
            "workload_distribution": workload_dist,
            "co_po_attainment": co_po_summary,
            "predictive_analytics": predictive,
            "compliance": compliance,
            "accreditation": {"NBA": nba, "NAAC": naac},
            "placement_stats": self.placement.placement_statistics(len(self.students) or None),
            "research_stats": self.research.research_summary(),
            "timetable_slots": [s.to_dict() for s in self.timetable.slots.values()],
            "documents": [d.to_dict() for d in self.dms.documents.values()],
            "activity_log": [e.to_dict() for e in self.activity_log[-25:]],
        }

    def course_dossier_data(self, course_code: str, as_of: Optional[date | str] = None) -> Dict[str, Any]:
        """Compile unified course dossier metrics across all AcademicSync modules."""
        course = self.get_course(course_code)
        faculty_name = None
        if course.faculty_id and course.faculty_id in self.workload.faculty:
            faculty_name = self.workload.faculty[course.faculty_id].name

        topics = [t.to_dict() for t in self.lesson_plans.list_topics(course_code=course_code)]
        lesson_progress = self.lesson_plans.course_progress(course_code, as_of=as_of) if topics else None

        cos = self.outcomes.list_course_outcomes(course_code)
        articulation = self.outcomes.get_articulation_matrix(course_code) if cos else None
        attainment = None
        if cos and self.assessments.list_components(course_code):
            attainment = self.calculate_course_attainment(course_code)

        roster = self.enrollments.get(course_code, [])
        att_sessions = self.attendance.list_sessions(course_code=course_code)
        pol = self.policies.get_active_policy()
        attendance_summary = (
            self.attendance.course_summary(
                course_code,
                student_ids=roster or None,
                required_pct=pol.min_attendance_pct,
                condonation_pct=pol.condonation_attendance_pct,
                warning_pct=pol.warning_attendance_pct,
            )
            if (att_sessions or roster)
            else None
        )

        comp_list = self.assessments.list_components(course_code)
        marksheet = (
            self.assessments.course_marksheet(course_code, student_ids=roster or None)
            if comp_list
            else None
        )

        activities = [
            e.to_dict() for e in self.activity_log if e.course_code in (course_code, None)
        ]

        return {
            "course": course,
            "faculty_name": faculty_name,
            "lesson_progress": lesson_progress,
            "lesson_topics": topics,
            "articulation_matrix": articulation,
            "attainment": attainment,
            "attendance": attendance_summary,
            "marksheet": marksheet,
            "activities": activities,
        }

    def generate_documentation_bundle(
        self,
        output_dir: str | Path,
        term_id: Optional[str] = None,
        formats: Sequence[str] = ("md", "html", "csv", "ics"),
        as_of: Optional[date | str] = None,
    ) -> Dict[str, List[str]]:
        """Generate complete academic activity documentation files to output_dir."""
        out = Path(output_dir)
        out.mkdir(parents=True, exist_ok=True)
        docgen = DocumentationGenerator(self.institution)
        generated: List[str] = []

        selected_term_id = term_id or next(iter(self.calendar.terms), None)
        if selected_term_id:
            term_summary = self.calendar.summary(selected_term_id)
            events = [e.to_dict() for e in self.calendar.list_events()]
            if "md" in formats:
                p = out / "academic_calendar.md"
                p.write_text(docgen.render_calendar_report(term_summary, events, fmt="md"), encoding="utf-8")
                generated.append(str(p))
            if "html" in formats:
                p = out / "academic_calendar.html"
                p.write_text(docgen.render_calendar_report(term_summary, events, fmt="html"), encoding="utf-8")
                generated.append(str(p))
            if "ics" in formats:
                p = out / "academic_calendar.ics"
                p.write_text(self.calendar.export_ics(), encoding="utf-8")
                generated.append(str(p))
            if "csv" in formats:
                p = out / "academic_calendar.csv"
                p.write_text(self.calendar.export_csv(), encoding="utf-8")
                generated.append(str(p))

        if self.workload.faculty:
            wk_summary = self.workload.department_summary(semester=self.institution.semester)
            if "md" in formats:
                p = out / "faculty_workload_report.md"
                p.write_text(docgen.render_workload_report(wk_summary, fmt="md"), encoding="utf-8")
                generated.append(str(p))
            if "html" in formats:
                p = out / "faculty_workload_report.html"
                p.write_text(docgen.render_workload_report(wk_summary, fmt="html"), encoding="utf-8")
                generated.append(str(p))

        for course_code in sorted(self.courses):
            dossier = self.course_dossier_data(course_code, as_of=as_of)
            if "md" in formats:
                p = out / f"{course_code}_dossier.md"
                p.write_text(docgen.render_course_dossier(dossier, fmt="md"), encoding="utf-8")
                generated.append(str(p))
            if "html" in formats:
                p = out / f"{course_code}_dossier.html"
                p.write_text(docgen.render_course_dossier(dossier, fmt="html"), encoding="utf-8")
                generated.append(str(p))
            if "csv" in formats:
                if self.attendance.list_sessions(course_code=course_code):
                    p = out / f"{course_code}_attendance.csv"
                    p.write_text(self.attendance.export_csv(course_code), encoding="utf-8")
                    generated.append(str(p))
                if self.assessments.list_components(course_code):
                    p = out / f"{course_code}_assessments.csv"
                    p.write_text(self.assessments.export_csv(course_code), encoding="utf-8")
                    generated.append(str(p))

        if "md" in formats:
            p = out / "activity_log.md"
            p.write_text(docgen.render_activity_log(self.activity_log, fmt="md"), encoding="utf-8")
            generated.append(str(p))
        if "html" in formats:
            p = out / "activity_log.html"
            p.write_text(docgen.render_activity_log(self.activity_log, fmt="html"), encoding="utf-8")
            generated.append(str(p))

        self.log_activity(
            ActivityCategory.DOCUMENTATION,
            "Documentation bundle generated",
            f"Generated {len(generated)} document(s) in {out}.",
        )
        return {"output_dir": str(out), "files": generated}

    def status_overview(self) -> Dict[str, Any]:
        """Return a high-level operational snapshot of the workspace."""
        return {
            "institution": self.institution.to_dict(),
            "active_policy": self.policies.active_policy_id,
            "terms": len(self.calendar.terms),
            "calendar_events": len(self.calendar.events),
            "courses": len(self.courses),
            "students": len(self.students),
            "faculty": len(self.workload.faculty),
            "lesson_topics": len(self.lesson_plans.topics),
            "course_outcomes": len(self.outcomes.course_outcomes),
            "program_outcomes": len(self.outcomes.program_outcomes),
            "attendance_sessions": len(self.attendance.sessions),
            "assessment_components": len(self.assessments.components),
            "assessment_scores": len(self.assessments.scores),
            "timetable_slots": len(self.timetable.slots),
            "question_bank_items": len(self.question_bank.questions),
            "publications": len(self.research.publications),
            "accreditation_metrics": len(self.accreditation.metrics),
            "dms_documents": len(self.dms.documents),
            "activity_log_entries": len(self.activity_log),
        }

    def to_dict(self) -> Dict[str, Any]:
        return {
            "institution": self.institution.to_dict(),
            "courses": {k: v.to_dict() for k, v in self.courses.items()},
            "students": {k: v.to_dict() for k, v in self.students.items()},
            "enrollments": {k: list(v) for k, v in self.enrollments.items()},
            "calendar": self.calendar.to_dict(),
            "lesson_plans": self.lesson_plans.to_dict(),
            "outcomes": self.outcomes.to_dict(),
            "attendance": self.attendance.to_dict(),
            "assessments": self.assessments.to_dict(),
            "workload": self.workload.to_dict(),
            "activity_log": [e.to_dict() for e in self.activity_log],
            "policies": self.policies.to_dict(),
            "governance": self.governance.to_dict(),
            "sim": self.sim.to_dict(),
            "timetable": self.timetable.to_dict(),
            "accreditation": self.accreditation.to_dict(),
            "question_bank": self.question_bank.to_dict(),
            "examinations": self.examinations.to_dict(),
            "portfolios": self.portfolios.to_dict(),
            "mentoring": self.mentoring.to_dict(),
            "institutional_events": self.institutional_events.to_dict(),
            "coursework": self.coursework.to_dict(),
            "placement": self.placement.to_dict(),
            "research": self.research.to_dict(),
            "notifications": self.notifications.to_dict(),
            "dms": self.dms.to_dict(),
            "meetings": self.meetings.to_dict(),
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "AcademicSyncEngine":
        engine = cls(institution=InstitutionInfo.from_dict(data["institution"]))
        engine.courses = {k: Course.from_dict(v) for k, v in data.get("courses", {}).items()}
        engine.students = {k: Student.from_dict(v) for k, v in data.get("students", {}).items()}
        engine.enrollments = {k: list(v) for k, v in data.get("enrollments", {}).items()}
        engine.calendar = AcademicCalendarManager.from_dict(data.get("calendar", {}))
        engine.lesson_plans = LessonPlanManager.from_dict(data.get("lesson_plans", {}))
        engine.outcomes = OutcomeMappingManager.from_dict(data.get("outcomes", {}))
        engine.attendance = AttendanceManager.from_dict(data.get("attendance", {}))
        engine.assessments = InternalAssessmentManager.from_dict(data.get("assessments", {}))
        engine.workload = WorkloadManager.from_dict(data.get("workload", {}))
        engine.activity_log = [ActivityLogEntry.from_dict(e) for e in data.get("activity_log", [])]

        if "policies" in data:
            engine.policies = PolicyManager.from_dict(data["policies"])
        if "governance" in data:
            engine.governance = GovernanceManager.from_dict(data["governance"])
        if "sim" in data:
            engine.sim = StudentInformationManager.from_dict(data["sim"])
        if "timetable" in data:
            engine.timetable = TimetableManager.from_dict(data["timetable"])
        if "accreditation" in data:
            engine.accreditation = AccreditationManager.from_dict(data["accreditation"])
        if "question_bank" in data:
            engine.question_bank = QuestionBankManager.from_dict(data["question_bank"])
        if "examinations" in data:
            engine.examinations = ExaminationManager.from_dict(data["examinations"])
        if "portfolios" in data:
            engine.portfolios = FacultyPortfolioManager.from_dict(data["portfolios"])
        if "mentoring" in data:
            engine.mentoring = MentoringManager.from_dict(data["mentoring"])
        if "institutional_events" in data:
            engine.institutional_events = EventActivityManager.from_dict(data["institutional_events"])
        if "coursework" in data:
            engine.coursework = CourseworkEvaluationManager.from_dict(data["coursework"])
        if "placement" in data:
            engine.placement = PlacementManager.from_dict(data["placement"])
        if "research" in data:
            engine.research = ResearchManager.from_dict(data["research"])
        if "notifications" in data:
            engine.notifications = NotificationService.from_dict(data["notifications"])
        if "dms" in data:
            engine.dms = DocumentRepository.from_dict(data["dms"])
        if "meetings" in data:
            engine.meetings = MeetingManager.from_dict(data["meetings"])
        return engine

    def save(self, path: str | Path) -> Path:
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(self.to_dict(), indent=2), encoding="utf-8")
        return target

    @classmethod
    def load(cls, path: str | Path) -> "AcademicSyncEngine":
        target = Path(path)
        data = json.loads(target.read_text(encoding="utf-8"))
        return cls.from_dict(data)

    def save_to_db(self, db_path: str | Path, workspace_id: str = "default", snapshot_label: Optional[str] = None) -> None:
        store = SQLiteStore(db_path)
        store.save_workspace(workspace_id, self.to_dict(), snapshot_label=snapshot_label)

    @classmethod
    def load_from_db(cls, db_path: str | Path, workspace_id: str = "default") -> "AcademicSyncEngine":
        store = SQLiteStore(db_path)
        payload = store.load_workspace(workspace_id)
        if payload is None:
            raise NotFoundError(f"Workspace '{workspace_id}' not found in SQLite store '{db_path}'.")
        return cls.from_dict(payload)


def create_demo_workspace() -> AcademicSyncEngine:
    """Build a realistic pre-populated AcademicSync semester workspace across all modules."""
    engine = AcademicSyncEngine(
        institution=InstitutionInfo(
            name="Apex Institute of Technology",
            department="Computer Science & Engineering",
            academic_year="2026-27",
            semester="Fall 2026",
            program="B.Tech CSE",
            head_of_department="Dr. Kavita Rao",
        )
    )

    # Governance & Multi-Department Units + RBAC
    engine.governance.add_unit("U-CSE", "Apex Institute of Technology", "Computer Science & Engineering", "B.Tech CSE", "2026-27", 120, "Dr. Kavita Rao")
    engine.governance.add_unit("U-ECE", "Apex Institute of Technology", "Electronics & Communication", "B.Tech ECE", "2026-27", 60, "Dr. Vikram Joshi")
    engine.governance.register_user("USR-HOD", "Dr. Kavita Rao", ["hod", "accreditation_coordinator"], "Computer Science & Engineering")
    engine.governance.register_user("USR-FAC01", "Dr. Ananya Sharma", ["faculty", "mentor"], "Computer Science & Engineering")

    # 1. Academic Calendar
    engine.calendar.add_term("FALL2026", "Fall Semester 2026", "2026-08-03", "2026-11-27", working_weekdays=[0, 1, 2, 3, 4])
    engine.calendar.add_holiday("HOL-IND", "Independence Day", "2026-08-15", description="National holiday")
    engine.calendar.add_holiday("HOL-GAN", "Regional Festival Break", "2026-09-14", "2026-09-15")
    engine.calendar.add_event("EXM-MID", "Mid-Semester Examinations", "2026-09-28", "2026-10-02", event_type=EventType.EXAM)
    engine.calendar.add_event("EXM-END", "End-Semester Examinations", "2026-11-16", "2026-11-27", event_type=EventType.EXAM)
    engine.calendar.add_event("SEM-AI", "Industry Guest Lecture on MLOps", "2026-09-04", event_type=EventType.SEMINAR, course_code="CS301")

    # 2. Faculty, Courses & Portfolios
    engine.workload.add_faculty("FAC01", "Dr. Ananya Sharma", "Associate Professor", "Computer Science & Engineering", max_weekly_hours=16, min_weekly_hours=8)
    engine.workload.add_faculty("FAC02", "Prof. Rajesh Menon", "Assistant Professor", "Computer Science & Engineering", max_weekly_hours=18, min_weekly_hours=10)
    engine.portfolios.create_or_update_portfolio("FAC01", "Ph.D. (CSE)", "Database & Distributed Systems", 11.0, 2.0, ["IEEE", "ACM"], ["NBA Criterion 3 Coordinator"])
    engine.portfolios.add_fdp("FAC01", "Cloud-Native Data Engineering", "NIT Surathkal", "2026-06-15", 5, "2026-27")
    engine.portfolios.add_certification("FAC01", "Database Management Systems", "NPTEL", 92.0, "2026-05-10", "NPTEL26CS101")

    engine.add_course("CS301", "Database Management Systems", credits=4, lecture_hours_per_week=3, tutorial_hours_per_week=1, practical_hours_per_week=2, faculty_id="FAC01")
    engine.add_course("CS302", "Software Engineering", credits=3, lecture_hours_per_week=3, tutorial_hours_per_week=0, practical_hours_per_week=0, faculty_id="FAC02")

    engine.workload.assign_teaching("AL-CS301", "FAC01", "CS301", "Fall 2026", lecture_hours=3, tutorial_hours=1, practical_hours=2, lab_batches=2)
    engine.workload.assign_teaching("AL-CS302", "FAC02", "CS302", "Fall 2026", lecture_hours=3, tutorial_hours=0, practical_hours=0)
    engine.workload.assign_duty("DU-NBA", "FAC01", "OBE & NBA Coordinator", "Accreditation", 4.0, "Fall 2026")
    engine.workload.assign_duty("DU-PRJ", "FAC01", "Final Year Project Mentoring", "Mentoring", 5.0, "Fall 2026")
    engine.workload.assign_duty("DU-TT", "FAC02", "Department Timetable Coordinator", "Administration", 3.0, "Fall 2026")

    # Timetable rooms & automated generation
    engine.timetable.add_room("LH-101", "Lecture Hall 101", "lecture", 70)
    engine.timetable.add_room("LAB-DB", "Database Systems Lab", "lab", 40)
    engine.timetable.generate_timetable(
        [
            {"course_code": "CS301", "faculty_id": "FAC01", "hours_per_week": 3, "section": "A", "session_type": "lecture"},
            {"course_code": "CS301", "faculty_id": "FAC01", "hours_per_week": 2, "section": "A", "session_type": "lab"},
            {"course_code": "CS302", "faculty_id": "FAC02", "hours_per_week": 3, "section": "A", "session_type": "lecture"},
        ]
    )

    # 3. Students, SIM History & Enrollments
    demo_students = [
        ("24CS001", "Aarav Patel", 8.9, 9.1, 0),
        ("24CS002", "Diya Nair", 9.2, 9.4, 0),
        ("24CS003", "Ishaan Verma", 6.5, 5.8, 2),
        ("24CS004", "Meera Iyer", 8.1, 8.3, 0),
        ("24CS005", "Rohan Kulkarni", 6.1, 5.2, 3),
        ("24CS006", "Sneha Reddy", 8.5, 8.8, 0),
    ]
    for sid, name, s3, s4, bk in demo_students:
        engine.add_student(sid, name, usn=f"1AP24CS{sid[-3:]}", current_semester=5)
        engine.sim.record_semester_result(sid, 3, "Fall 2025", s3, 20, 20, 0)
        engine.sim.record_semester_result(sid, 4, "Spring 2026", s4, 20, 20 - bk * 3, bk)
    engine.enroll_students("CS301", [s[0] for s in demo_students])
    engine.enroll_students("CS302", [s[0] for s in demo_students])

    # 4. Outcomes (POs, PSOs, COs, Matrix)
    engine.outcomes.add_program_outcome("PO1", "Engineering Knowledge", "Apply mathematics, science, and computing fundamentals.")
    engine.outcomes.add_program_outcome("PO2", "Problem Analysis", "Identify, formulate, and analyze complex engineering problems.")
    engine.outcomes.add_program_outcome("PO3", "Design & Development", "Design system components or processes meeting specifications.")
    engine.outcomes.add_program_outcome("PSO1", "Software & Data Systems", "Architect scalable database and software solutions.", is_pso=True)

    engine.outcomes.add_course_outcome("CS301", "CO1", "Design normalized relational schemas using ER modeling.", BloomLevel.CREATE, target_percentage=60.0)
    engine.outcomes.add_course_outcome("CS301", "CO2", "Formulate complex SQL queries and relational algebra expressions.", BloomLevel.APPLY, target_percentage=60.0)
    engine.outcomes.add_course_outcome("CS301", "CO3", "Analyze transaction concurrency control and recovery protocols.", BloomLevel.ANALYZE, target_percentage=60.0)
    engine.outcomes.set_bulk_co_po_mapping(
        "CS301",
        {
            "CO1": {"PO1": 3, "PO2": 2, "PO3": 3, "PSO1": 3},
            "CO2": {"PO1": 2, "PO2": 3, "PO3": 2, "PSO1": 3},
            "CO3": {"PO1": 2, "PO2": 3, "PO3": 2, "PSO1": 2},
        },
    )
    engine.outcomes.set_indirect_attainment("CS301", "CO1", 2.6)
    engine.outcomes.set_indirect_attainment("CS301", "CO2", 2.4)
    engine.outcomes.set_indirect_attainment("CS301", "CO3", 2.2)
    engine.outcomes.record_yearly_attainment("CS301", "2024-25", {"CO1": 2.1, "CO2": 2.4, "CO3": 1.9})
    engine.outcomes.record_yearly_attainment("CS301", "2025-26", {"CO1": 2.3, "CO2": 2.7, "CO3": 2.0})

    # 5. Lesson Plan + Calendar Sync + Deliveries
    engine.lesson_plans.add_topic("CS301-T1", "CS301", 1, "Data Modeling", "ER & Enhanced ER Diagrams", "2026-08-03", 2.0, ["CO1"])
    engine.lesson_plans.add_topic("CS301-T2", "CS301", 1, "Data Modeling", "Relational Model & Constraints", "2026-08-05", 2.0, ["CO1"])
    engine.lesson_plans.add_topic("CS301-T3", "CS301", 2, "SQL & Normalization", "Advanced SQL Joins & Views", "2026-08-07", 2.0, ["CO2"])
    engine.lesson_plans.add_topic("CS301-T4", "CS301", 2, "SQL & Normalization", "1NF, 2NF, 3NF & BCNF", "2026-08-10", 2.0, ["CO1", "CO2"])
    engine.lesson_plans.add_topic("CS301-T5", "CS301", 3, "Transactions", "ACID Properties & Serializability", "2026-08-12", 2.0, ["CO3"])
    engine.sync_lesson_plan_to_calendar("CS301", "FALL2026", weekday_slots={0: 2.0, 2: 2.0, 4: 2.0})

    # 6. Attendance + Linked Delivery
    engine.record_class_session("SES-01", "CS301", "2026-08-03", {"24CS001": "present", "24CS002": "present", "24CS003": "absent", "24CS004": "present", "24CS005": "late", "24CS006": "present"}, topic_id="CS301-T1", hours=2.0)
    engine.record_class_session("SES-02", "CS301", "2026-08-05", {"24CS001": "present", "24CS002": "present", "24CS003": "absent", "24CS004": "present", "24CS005": "absent", "24CS006": "present"}, topic_id="CS301-T2", hours=2.0)
    engine.record_class_session("SES-03", "CS301", "2026-08-07", {"24CS001": "present", "24CS002": "present", "24CS003": "present", "24CS004": "present", "24CS005": "absent", "24CS006": "present"}, topic_id="CS301-T3", hours=2.0)
    engine.record_class_session("SES-04", "CS301", "2026-08-10", {"24CS001": "present", "24CS002": "present", "24CS003": "absent", "24CS004": "present", "24CS005": "absent", "24CS006": "present"}, topic_id="CS301-T4", hours=2.0)

    # 7. Internal Assessments + OBE Question Bank + Exam
    engine.assessments.add_component("CIA1", "CS301", "Internal Test 1", 25, 20, "2026-09-10", co_weights={"CO1": 0.6, "CO2": 0.4})
    engine.assessments.add_component("Q1", "CS301", "Quiz 1", 10, 5, "2026-08-21", co_weights={"CO1": 1.0}, group="quizzes")
    engine.assessments.add_component("Q2", "CS301", "Quiz 2", 10, 5, "2026-09-02", co_weights={"CO2": 1.0}, group="quizzes")
    engine.assessments.add_component("Q3", "CS301", "Quiz 3", 10, 5, "2026-09-18", co_weights={"CO3": 1.0}, group="quizzes")
    engine.assessments.set_group_best_n("CS301", "quizzes", best_n=2)
    engine.assessments.add_component("LAB", "CS301", "Lab Evaluation", 20, 10, "2026-10-12", co_weights={"CO2": 0.5, "CO3": 0.5})

    engine.assessments.bulk_record_scores("CS301", "CIA1", {"24CS001": 22, "24CS002": 24, "24CS003": 14, "24CS004": 19, "24CS005": 9, "24CS006": 21})
    engine.assessments.bulk_record_scores("CS301", "Q1", {"24CS001": 9, "24CS002": 10, "24CS003": 6, "24CS004": 8, "24CS005": 4, "24CS006": 9})
    engine.assessments.bulk_record_scores("CS301", "Q2", {"24CS001": 8, "24CS002": 9, "24CS003": 7, "24CS004": 7, "24CS005": 3, "24CS006": 8})
    engine.assessments.bulk_record_scores("CS301", "Q3", {"24CS001": 7, "24CS002": 9, "24CS003": 5, "24CS004": 8, "24CS005": None, "24CS006": 8})
    engine.assessments.bulk_record_scores("CS301", "LAB", {"24CS001": 18, "24CS002": 19, "24CS003": 13, "24CS004": 16, "24CS005": 8, "24CS006": 17})

    engine.question_bank.add_question("QB-1", "CS301", "Design an ER schema for a university hospital.", 10, "CO1", BloomLevel.CREATE, "medium", 1)
    engine.question_bank.add_question("QB-2", "CS301", "Write relational algebra queries for nested joins.", 10, "CO2", BloomLevel.APPLY, "medium", 2)
    engine.question_bank.add_question("QB-3", "CS301", "Analyze conflict serializability using precedence graphs.", 10, "CO3", BloomLevel.ANALYZE, "hard", 3)
    engine.question_bank.generate_question_paper("QP-CS301-MID", "CS301", "CS301 Mid-Sem Paper", [{"co_code": "CO1", "marks": 10}, {"co_code": "CO2", "marks": 10}, {"co_code": "CO3", "marks": 10}])

    # 8. Research, Accreditation, Mentoring, Events, Placement, DMS, Meetings
    engine.research.add_publication("PUB-01", "Adaptive Indexing for Distributed Lakehouses", ["Dr. Ananya Sharma", "Aarav Patel"], "FAC01", "journal", "IEEE TKDE", 2026, "10.1109/tkde.2026.001", "SCI", citations=14)
    engine.research.add_patent("PAT-01", "Zero-Copy Transaction Validator", ["Dr. Ananya Sharma"], "FAC01", "IN202641009912", 2026, "published")

    engine.accreditation.add_metric("NBA-3.1", "NBA", "NBA-C3", "Course Outcomes & Articulation Matrices", "QnM", 25, 22, evidence_refs=["CS301_dossier.md"], status="verified")
    engine.accreditation.add_metric("NAAC-2.6.1", "NAAC", "NAAC-C2", "Programme Outcomes and Course Outcomes Attainment", "QlM", 20, 17, evidence_refs=["CS301_dossier.md"], status="verified")

    engine.mentoring.assign_mentees("FAC01", ["24CS001", "24CS003", "24CS005"])
    engine.mentoring.log_meeting("MNT-01", "24CS005", "2026-08-18", "Discussed attendance shortage and backlog plan.", learning_difficulties=["SQL Joins"], action_plan="Weekly lab tutoring", parent_contacted=True, follow_up_date="2026-09-01")

    engine.institutional_events.add_event("EVT-HACK", "Apex AI & Data Hackathon 2026", "hackathon", "2026-09-19", "CSE Dept", "Computer Science & Engineering", "Industry Jury")
    engine.institutional_events.record_participation("EVT-HACK", "24CS001", "Aarav Patel", "winner")
    engine.institutional_events.record_participation("EVT-HACK", "24CS002", "Diya Nair", "participant")

    engine.placement.add_drive("DRV-01", "CloudScale Systems", "Data Engineer", 12.5, min_cgpa=7.5, max_active_backlogs=0)
    engine.placement.record_application_stage("DRV-01", "24CS001", True, True, True, offer_received=True)
    engine.placement.record_application_stage("DRV-01", "24CS002", True, True, True, offer_received=True)
    engine.placement.add_internship("INT-01", "24CS002", "CloudScale Systems", "Data Engineering", "2026-06-01", "2026-07-26", 8, 35000, "CERT-CS-01", completed=True)

    engine.dms.create_document("DOC-CS301-CF", "CS301 Course File 2026", "course_file", "FAC01", "CS301 syllabus, CO-PO matrix, and internal assessments.", evidence_tags=["NBA-3.1", "NAAC-2.6.1"])
    engine.dms.submit_for_approval("DOC-CS301-CF")

    engine.meetings.schedule_meeting("MTG-01", "Department Academic Committee Review", "dac", "2026-08-25", "Dr. Kavita Rao", ["Syllabus review", "At-risk student intervention"], ["FAC01", "FAC02"])
    engine.meetings.record_minutes("MTG-01", "Reviewed CS301 and CS302 delivery; approved remedial plan for 24CS005.", action_items=[{"task": "Conduct extra SQL lab", "owner": "FAC01", "due_date": "2026-09-05"}])

    engine.calculate_course_attainment("CS301")
    return engine
