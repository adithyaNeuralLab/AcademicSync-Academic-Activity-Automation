"""Student Academic Performance Analytics & Predictive Risk Engine."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from .assessment import InternalAssessmentManager
from .attendance import AttendanceManager
from .lesson_plan import LessonPlanManager
from .students import StudentInformationManager
from .workload import WorkloadManager


class PerformanceAnalyticsManager:
    """Computes SGPA, CGPA, backlog analytics, improvement trends, and predictive risk indicators."""

    def student_cgpa_and_trends(self, sim: StudentInformationManager, student_id: str) -> Dict[str, Any]:
        """Compute semester-wise SGPA, cumulative CGPA, backlogs, and progression trend."""
        prof = sim.get_student(student_id)
        history = sorted(prof.academic_history, key=lambda h: h["semester_number"])
        total_credit_points = 0.0
        total_credits = 0.0
        total_backlogs = 0
        sgpa_series: List[Dict[str, Any]] = []

        for sem in history:
            cr = float(sem["credits_attempted"])
            sgpa = float(sem["sgpa"])
            total_credit_points += sgpa * cr
            total_credits += cr
            total_backlogs += int(sem.get("backlogs", 0))
            sgpa_series.append(
                {
                    "semester_number": sem["semester_number"],
                    "semester_label": sem["semester_label"],
                    "sgpa": sgpa,
                    "backlogs": int(sem.get("backlogs", 0)),
                }
            )

        cgpa = round(total_credit_points / total_credits, 2) if total_credits > 0 else 0.0
        trend = "stable"
        delta = 0.0
        if len(sgpa_series) >= 2:
            delta = round(sgpa_series[-1]["sgpa"] - sgpa_series[-2]["sgpa"], 2)
            if delta >= 0.3:
                trend = "improving"
            elif delta <= -0.3:
                trend = "declining"

        return {
            "student_id": prof.student_id,
            "name": prof.name,
            "usn": prof.usn or prof.student_id,
            "current_semester": prof.current_semester,
            "cgpa": cgpa,
            "total_credits_attempted": round(total_credits, 2),
            "total_backlogs": total_backlogs,
            "trend": trend,
            "latest_sgpa_delta": delta,
            "semester_wise": sgpa_series,
        }

    def predict_student_risk(
        self,
        student_id: str,
        attendance_pct: Optional[float] = None,
        internal_pct: Optional[float] = None,
        past_backlogs: int = 0,
        sgpa_delta: float = 0.0,
        required_attendance: float = 75.0,
    ) -> Dict[str, Any]:
        """Predict academic risk score (0..100) and intervention priority for a student."""
        risk_score = 0.0
        factors: List[str] = []

        if attendance_pct is not None:
            if attendance_pct < required_attendance - 10:
                risk_score += 35.0
                factors.append(f"Severe attendance shortage ({attendance_pct}% < {required_attendance}%)")
            elif attendance_pct < required_attendance:
                risk_score += 22.0
                factors.append(f"Attendance below threshold ({attendance_pct}% < {required_attendance}%)")
            elif attendance_pct < required_attendance + 5:
                risk_score += 10.0
                factors.append(f"Borderline attendance ({attendance_pct}%)")

        if internal_pct is not None:
            if internal_pct < 40.0:
                risk_score += 35.0
                factors.append(f"Internal assessment below pass gate ({internal_pct}%)")
            elif internal_pct < 55.0:
                risk_score += 18.0
                factors.append(f"Low internal marks ({internal_pct}%)")

        if past_backlogs > 0:
            backlog_pts = min(25.0, past_backlogs * 8.0)
            risk_score += backlog_pts
            factors.append(f"Active/historical backlogs ({past_backlogs})")

        if sgpa_delta <= -0.5:
            risk_score += 12.0
            factors.append(f"Declining SGPA trend ({sgpa_delta:+.2f})")

        risk_score = min(100.0, round(risk_score, 1))
        if risk_score >= 60.0:
            level = "high"
            recommendation = "Immediate faculty mentoring, parent notification, and remedial classes"
        elif risk_score >= 30.0:
            level = "medium"
            recommendation = "Assign mentor check-in and weekly attendance/quiz monitoring"
        else:
            level = "low"
            recommendation = "On track"

        return {
            "student_id": student_id,
            "risk_score": risk_score,
            "risk_level": level,
            "factors": factors,
            "recommended_action": recommendation,
        }

    def institutional_predictive_report(
        self,
        course_codes: List[str],
        sim: StudentInformationManager,
        attendance: AttendanceManager,
        assessments: InternalAssessmentManager,
        lesson_plans: LessonPlanManager,
        workload: WorkloadManager,
        required_attendance: float = 75.0,
    ) -> Dict[str, Any]:
        """Generate predictive risk alerts for students, syllabus delays, and faculty workload."""
        at_risk_students: List[Dict[str, Any]] = []
        potential_backlog_courses: List[Dict[str, Any]] = []
        syllabus_delay_risks: List[Dict[str, Any]] = []

        # Student risk aggregation across enrolled/scored courses
        all_student_ids = sorted(
            set(sim.profiles.keys())
            | {sid for sess in attendance.sessions.values() for sid in sess.records.keys()}
        )

        for sid in all_student_ids:
            att_vals: List[float] = []
            ia_vals: List[float] = []
            for cc in course_codes:
                if attendance.list_sessions(course_code=cc):
                    s_att = attendance.student_summary(cc, sid, required_pct=required_attendance)
                    if s_att["total_sessions"] > 0:
                        att_vals.append(s_att["attendance_pct"])
                if assessments.list_components(cc):
                    s_ia = assessments.student_summary(cc, sid)
                    if any(v["recorded"] for v in s_ia["components"].values()):
                        ia_vals.append(s_ia["percentage"])

            avg_att = round(sum(att_vals) / len(att_vals), 2) if att_vals else None
            avg_ia = round(sum(ia_vals) / len(ia_vals), 2) if ia_vals else None
            backlogs = 0
            sgpa_delta = 0.0
            if sid in sim.profiles:
                trend_info = self.student_cgpa_and_trends(sim, sid)
                backlogs = trend_info["total_backlogs"]
                sgpa_delta = trend_info["latest_sgpa_delta"]

            pred = self.predict_student_risk(
                student_id=sid,
                attendance_pct=avg_att,
                internal_pct=avg_ia,
                past_backlogs=backlogs,
                sgpa_delta=sgpa_delta,
                required_attendance=required_attendance,
            )
            if pred["risk_level"] in {"high", "medium"}:
                at_risk_students.append({**pred, "avg_attendance_pct": avg_att, "avg_internal_pct": avg_ia})

        for cc in course_codes:
            if assessments.list_components(cc):
                sheet = assessments.course_marksheet(cc)
                fail_count = sheet["statistics"]["fail_count"]
                if fail_count > 0:
                    potential_backlog_courses.append(
                        {
                            "course_code": cc,
                            "students_at_backlog_risk": fail_count,
                            "pass_rate_pct": sheet["statistics"]["pass_rate_pct"],
                        }
                    )
            if lesson_plans.list_topics(course_code=cc):
                prog = lesson_plans.course_progress(cc)
                if prog["delayed_count"] > 0 or prog["hours_variance"] < -2.0:
                    syllabus_delay_risks.append(
                        {
                            "course_code": cc,
                            "completion_percentage": prog["completion_percentage"],
                            "delayed_topics": prog["delayed_count"],
                            "hours_variance": prog["hours_variance"],
                        }
                    )

        wk_summary = workload.department_summary() if workload.faculty else {"faculty_reports": []}
        workload_imbalances = [
            {
                "faculty_id": f["faculty_id"],
                "name": f["name"],
                "status": f["status"],
                "total_weekly_hours": f["total_weekly_hours"],
                "utilization_pct": f["utilization_pct"],
            }
            for f in wk_summary["faculty_reports"]
            if f["status"] in {"overloaded", "underloaded"}
        ]

        at_risk_students.sort(key=lambda r: r["risk_score"], reverse=True)
        return {
            "at_risk_students": at_risk_students,
            "potential_backlog_courses": potential_backlog_courses,
            "syllabus_delay_risks": syllabus_delay_risks,
            "workload_imbalances": workload_imbalances,
        }
