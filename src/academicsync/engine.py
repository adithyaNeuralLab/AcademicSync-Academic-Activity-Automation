"""Unified AcademicSync automation engine, persistence, and demo workspace."""

from __future__ import annotations

import json
from datetime import date, datetime
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence

from .assessment import InternalAssessmentManager
from .attendance import AttendanceManager
from .calendar import AcademicCalendarManager
from .documentation import DocumentationGenerator
from .exceptions import ConflictError, NotFoundError
from .lesson_plan import LessonPlanManager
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
from .outcomes import OutcomeMappingManager
from .workload import WorkloadManager


class AcademicSyncEngine:
    """Facade coordinating calendars, lesson plans, outcomes, attendance, assessments, workload, and docs."""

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
        self.calendar = AcademicCalendarManager()
        self.lesson_plans = LessonPlanManager()
        self.outcomes = OutcomeMappingManager()
        self.attendance = AttendanceManager()
        self.assessments = InternalAssessmentManager()
        self.workload = WorkloadManager()
        self.activity_log: List[ActivityLogEntry] = []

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
        return student

    def enroll_students(self, course_code: str, student_ids: Iterable[str]) -> List[str]:
        self.get_course(course_code)
        roster = self.enrollments.setdefault(course_code, [])
        for sid in student_ids:
            if sid not in self.students:
                raise NotFoundError(f"Student '{sid}' not found.")
            if sid not in roster:
                roster.append(sid)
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
        direct_weight: float = 0.8,
        indirect_weight: float = 0.2,
    ) -> Dict[str, Any]:
        """Calculate CO and PO/PSO attainment for a course from internal assessment records."""
        self.get_course(course_code)
        components = self.assessments.list_components(course_code)
        scores = self.assessments.list_scores(course_code)
        result = self.outcomes.calculate_attainment(
            course_code=course_code,
            components=components,
            scores=scores,
            direct_weight=direct_weight,
            indirect_weight=indirect_weight,
        )
        self.log_activity(
            ActivityCategory.OUTCOMES,
            "CO/PO attainment computed",
            f"Average CO attainment for {course_code}: {result['average_co_attainment']}/3.0.",
            course_code=course_code,
        )
        return result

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
            attainment = self.outcomes.calculate_attainment(
                course_code=course_code,
                components=self.assessments.list_components(course_code),
                scores=self.assessments.list_scores(course_code),
            )

        roster = self.enrollments.get(course_code, [])
        att_sessions = self.attendance.list_sessions(course_code=course_code)
        attendance_summary = (
            self.attendance.course_summary(course_code, student_ids=roster or None)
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


def create_demo_workspace() -> AcademicSyncEngine:
    """Build a realistic pre-populated AcademicSync semester workspace for demonstration."""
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

    # 1. Academic Calendar
    engine.calendar.add_term(
        term_id="FALL2026",
        name="Fall Semester 2026",
        start_date="2026-08-03",
        end_date="2026-11-27",
        working_weekdays=[0, 1, 2, 3, 4],
    )
    engine.calendar.add_holiday("HOL-IND", "Independence Day", "2026-08-15", description="National holiday")
    engine.calendar.add_holiday("HOL-GAN", "Regional Festival Break", "2026-09-14", "2026-09-15")
    engine.calendar.add_event(
        "EXM-MID", "Mid-Semester Examinations", "2026-09-28", "2026-10-02", event_type=EventType.EXAM
    )
    engine.calendar.add_event(
        "EXM-END", "End-Semester Examinations", "2026-11-16", "2026-11-27", event_type=EventType.EXAM
    )
    engine.calendar.add_event(
        "SEM-AI", "Industry Guest Lecture on MLOps", "2026-09-04", event_type=EventType.SEMINAR, course_code="CS301"
    )

    # 2. Faculty & Courses
    engine.workload.add_faculty("FAC01", "Dr. Ananya Sharma", "Associate Professor", "Computer Science & Engineering", max_weekly_hours=16, min_weekly_hours=8)
    engine.workload.add_faculty("FAC02", "Prof. Rajesh Menon", "Assistant Professor", "Computer Science & Engineering", max_weekly_hours=18, min_weekly_hours=10)

    engine.add_course("CS301", "Database Management Systems", credits=4, lecture_hours_per_week=3, tutorial_hours_per_week=1, practical_hours_per_week=2, faculty_id="FAC01")
    engine.add_course("CS302", "Software Engineering", credits=3, lecture_hours_per_week=3, tutorial_hours_per_week=0, practical_hours_per_week=0, faculty_id="FAC02")

    engine.workload.assign_teaching("AL-CS301", "FAC01", "CS301", "Fall 2026", lecture_hours=3, tutorial_hours=1, practical_hours=2, lab_batches=2)
    engine.workload.assign_teaching("AL-CS302", "FAC02", "CS302", "Fall 2026", lecture_hours=3, tutorial_hours=0, practical_hours=0)
    engine.workload.assign_duty("DU-NBA", "FAC01", "OBE & NBA Coordinator", "Accreditation", 4.0, "Fall 2026")
    engine.workload.assign_duty("DU-PRJ", "FAC01", "Final Year Project Mentoring", "Mentoring", 5.0, "Fall 2026")
    engine.workload.assign_duty("DU-TT", "FAC02", "Department Timetable Coordinator", "Administration", 3.0, "Fall 2026")

    # 3. Students & Enrollments
    demo_students = [
        ("24CS001", "Aarav Patel"),
        ("24CS002", "Diya Nair"),
        ("24CS003", "Ishaan Verma"),
        ("24CS004", "Meera Iyer"),
        ("24CS005", "Rohan Kulkarni"),
        ("24CS006", "Sneha Reddy"),
    ]
    for sid, name in demo_students:
        engine.add_student(sid, name)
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

    # 5. Lesson Plan + Calendar Sync + Deliveries
    engine.lesson_plans.add_topic("CS301-T1", "CS301", 1, "Data Modeling", "ER & Enhanced ER Diagrams", "2026-08-03", 2.0, ["CO1"])
    engine.lesson_plans.add_topic("CS301-T2", "CS301", 1, "Data Modeling", "Relational Model & Constraints", "2026-08-05", 2.0, ["CO1"])
    engine.lesson_plans.add_topic("CS301-T3", "CS301", 2, "SQL & Normalization", "Advanced SQL Joins & Views", "2026-08-07", 2.0, ["CO2"])
    engine.lesson_plans.add_topic("CS301-T4", "CS301", 2, "SQL & Normalization", "1NF, 2NF, 3NF & BCNF", "2026-08-10", 2.0, ["CO1", "CO2"])
    engine.lesson_plans.add_topic("CS301-T5", "CS301", 3, "Transactions", "ACID Properties & Serializability", "2026-08-12", 2.0, ["CO3"])
    engine.sync_lesson_plan_to_calendar("CS301", "FALL2026", weekday_slots={0: 2.0, 2: 2.0, 4: 2.0})

    # 6. Attendance + Linked Delivery
    engine.record_class_session(
        "SES-01",
        "CS301",
        "2026-08-03",
        {"24CS001": "present", "24CS002": "present", "24CS003": "absent", "24CS004": "present", "24CS005": "late", "24CS006": "present"},
        topic_id="CS301-T1",
        hours=2.0,
    )
    engine.record_class_session(
        "SES-02",
        "CS301",
        "2026-08-05",
        {"24CS001": "present", "24CS002": "present", "24CS003": "absent", "24CS004": "present", "24CS005": "absent", "24CS006": "present"},
        topic_id="CS301-T2",
        hours=2.0,
    )
    engine.record_class_session(
        "SES-03",
        "CS301",
        "2026-08-07",
        {"24CS001": "present", "24CS002": "present", "24CS003": "present", "24CS004": "present", "24CS005": "absent", "24CS006": "present"},
        topic_id="CS301-T3",
        hours=2.0,
    )
    engine.record_class_session(
        "SES-04",
        "CS301",
        "2026-08-10",
        {"24CS001": "present", "24CS002": "present", "24CS003": "absent", "24CS004": "present", "24CS005": "absent", "24CS006": "present"},
        topic_id="CS301-T4",
        hours=2.0,
    )

    # 7. Internal Assessments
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

    engine.calculate_course_attainment("CS301")
    return engine
