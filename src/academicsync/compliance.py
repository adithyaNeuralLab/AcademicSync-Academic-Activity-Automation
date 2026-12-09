"""Academic Compliance Monitoring Engine scanning institutional readiness and gaps."""

from __future__ import annotations

from datetime import date
from typing import Any, Dict, List, Optional

from .accreditation import AccreditationManager
from .assessment import InternalAssessmentManager
from .attendance import AttendanceManager
from .lesson_plan import LessonPlanManager
from .meetings import MeetingManager
from .mentoring import MentoringManager
from .models import Course, parse_date
from .outcomes import OutcomeMappingManager
from .portfolio import FacultyPortfolioManager
from .workload import WorkloadManager


class ComplianceEngine:
    """Identifies incomplete academic records, overdue activities, and missing accreditation evidence."""

    def audit_workspace(
        self,
        courses: Dict[str, Course],
        enrollments: Dict[str, List[str]],
        lesson_plans: LessonPlanManager,
        attendance: AttendanceManager,
        assessments: InternalAssessmentManager,
        outcomes: OutcomeMappingManager,
        workload: WorkloadManager,
        portfolios: FacultyPortfolioManager,
        accreditation: AccreditationManager,
        mentoring: MentoringManager,
        meetings: Optional[MeetingManager] = None,
        co_target_level: float = 2.0,
        as_of: Optional[date | str] = None,
    ) -> Dict[str, Any]:
        ref_date = parse_date(as_of) if as_of else date.today()
        findings: List[Dict[str, Any]] = []

        def _add(severity: str, category: str, target: str, message: str) -> None:
            findings.append(
                {
                    "severity": severity,  # high | medium | low
                    "category": category,
                    "target": target,
                    "message": message,
                }
            )

        for code in sorted(courses):
            topics = lesson_plans.list_topics(course_code=code)
            if not topics:
                _add("high", "lesson_plan", code, f"No lesson plan defined for {code}.")
            else:
                prog = lesson_plans.course_progress(code, as_of=ref_date)
                if prog["delayed_count"] > 0:
                    _add(
                        "medium",
                        "lesson_plan",
                        code,
                        f"{prog['delayed_count']} delayed/overdue lesson-plan topic(s) in {code}.",
                    )

            sessions = attendance.list_sessions(course_code=code)
            if not sessions:
                _add("high", "attendance", code, f"No attendance sessions recorded for {code}.")

            comps = assessments.list_components(code)
            roster = enrollments.get(code, [])
            if not comps:
                _add("medium", "assessment", code, f"No internal assessment components defined for {code}.")
            elif roster:
                for comp in comps:
                    scored_ids = {s.student_id for s in assessments.list_scores(code, comp.component_id)}
                    missing = [sid for sid in roster if sid not in scored_ids]
                    if missing:
                        _add(
                            "medium",
                            "assessment",
                            f"{code}:{comp.component_id}",
                            f"Missing assessment marks for {len(missing)} student(s) in {comp.name}.",
                        )

            cos = outcomes.list_course_outcomes(code)
            if cos and comps and assessments.list_scores(code):
                att = outcomes.calculate_attainment(code, comps, assessments.list_scores(code))
                for co in att["co_attainment"]:
                    if co["final_attainment_level"] < co_target_level:
                        _add(
                            "medium",
                            "outcomes",
                            f"{code}:{co['co_code']}",
                            f"{co['co_code']} attainment ({co['final_attainment_level']}) below target ({co_target_level}).",
                        )

        for fid, fac in workload.faculty.items():
            if fid not in portfolios.portfolios:
                _add("low", "faculty_portfolio", fid, f"Incomplete faculty portfolio for {fac.name} ({fid}).")

        for item in mentoring.pending_follow_ups(as_of=ref_date):
            if item["overdue"]:
                _add(
                    "medium",
                    "mentoring",
                    item["meeting_id"],
                    f"Overdue mentoring follow-up for student {item['student_id']} (due {item['follow_up_date']}).",
                )

        if meetings is not None:
            for act in meetings.overdue_action_items(as_of=ref_date):
                _add(
                    "medium",
                    "meetings",
                    act["meeting_id"],
                    f"Overdue meeting action item '{act['task']}' assigned to {act['owner']} (due {act['due_date']}).",
                )

        for mid, metric in accreditation.metrics.items():
            if not metric.evidence_refs:
                _add(
                    "high",
                    "accreditation",
                    mid,
                    f"Missing supporting evidence for {metric.framework} metric {mid} ({metric.title}).",
                )

        high = sum(1 for f in findings if f["severity"] == "high")
        med = sum(1 for f in findings if f["severity"] == "medium")
        low = sum(1 for f in findings if f["severity"] == "low")
        penalty = high * 10 + med * 5 + low * 2
        compliance_score = max(0.0, round(100.0 - min(100.0, penalty), 1))

        return {
            "as_of": ref_date.isoformat(),
            "compliance_score": compliance_score,
            "total_findings": len(findings),
            "severity_counts": {"high": high, "medium": med, "low": low},
            "findings": findings,
        }
