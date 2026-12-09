"""Session attendance tracking, shortage detection, and attendance summaries."""

from __future__ import annotations

import csv
import io
from datetime import date
from typing import Any, Dict, Iterable, List, Optional

from .exceptions import ConflictError, NotFoundError, ValidationError
from .models import AttendanceSession, AttendanceStatus, parse_date


class AttendanceManager:
    """Manages session-wise attendance, thresholds, alerts, and CSV export/import."""

    def __init__(self) -> None:
        self.sessions: Dict[str, AttendanceSession] = {}

    def record_session(
        self,
        session_id: str,
        course_code: str,
        session_date: date | str,
        records: Dict[str, AttendanceStatus | str],
        topic: str = "",
        hours: float = 1.0,
    ) -> AttendanceSession:
        """Record a class session and per-student attendance statuses."""
        if session_id in self.sessions:
            raise ConflictError(f"Attendance session '{session_id}' already exists.")
        if hours <= 0:
            raise ValidationError("Session hours must be positive.")
        parsed_records: Dict[str, AttendanceStatus] = {}
        for sid, status in records.items():
            parsed_records[sid] = (
                status if isinstance(status, AttendanceStatus) else AttendanceStatus(status)
            )
        session = AttendanceSession(
            session_id=session_id,
            course_code=course_code,
            session_date=parse_date(session_date),
            topic=topic,
            hours=float(hours),
            records=parsed_records,
        )
        self.sessions[session_id] = session
        return session

    def mark_student(
        self,
        session_id: str,
        student_id: str,
        status: AttendanceStatus | str,
    ) -> AttendanceSession:
        """Update or add a single student's attendance status in an existing session."""
        if session_id not in self.sessions:
            raise NotFoundError(f"Attendance session '{session_id}' not found.")
        st = status if isinstance(status, AttendanceStatus) else AttendanceStatus(status)
        self.sessions[session_id].records[student_id] = st
        return self.sessions[session_id]

    def list_sessions(
        self,
        course_code: Optional[str] = None,
        start_date: Optional[date | str] = None,
        end_date: Optional[date | str] = None,
    ) -> List[AttendanceSession]:
        start = parse_date(start_date) if start_date else None
        end = parse_date(end_date) if end_date else None
        results: List[AttendanceSession] = []
        for sess in self.sessions.values():
            if course_code and sess.course_code != course_code:
                continue
            if start and sess.session_date < start:
                continue
            if end and sess.session_date > end:
                continue
            results.append(sess)
        results.sort(key=lambda s: (s.course_code, s.session_date, s.session_id))
        return results

    def student_summary(
        self,
        course_code: str,
        student_id: str,
        start_date: Optional[date | str] = None,
        end_date: Optional[date | str] = None,
        required_pct: float = 75.0,
        condonation_pct: float = 65.0,
        warning_pct: float = 85.0,
    ) -> Dict[str, Any]:
        """Compute attendance metrics and eligibility status for one student in a course."""
        sessions = self.list_sessions(course_code=course_code, start_date=start_date, end_date=end_date)
        total_sessions = 0
        attended_sessions = 0
        total_hours = 0.0
        attended_hours = 0.0
        counts = {st.value: 0 for st in AttendanceStatus}

        for sess in sessions:
            if student_id not in sess.records:
                continue
            st = sess.records[student_id]
            total_sessions += 1
            total_hours += sess.hours
            counts[st.value] += 1
            if st.counts_as_present:
                attended_sessions += 1
                attended_hours += sess.hours

        session_pct = round((attended_sessions / total_sessions) * 100.0, 2) if total_sessions else 0.0
        hour_pct = round((attended_hours / total_hours) * 100.0, 2) if total_hours else 0.0
        standing = _classify_attendance(hour_pct, required_pct, condonation_pct, warning_pct)

        classes_needed = 0
        if total_sessions > 0 and session_pct < required_pct:
            # Minimum consecutive future sessions required to reach required_pct
            req = required_pct / 100.0
            if req < 1.0:
                import math

                needed = (req * total_sessions - attended_sessions) / (1.0 - req)
                classes_needed = max(0, math.ceil(needed - 1e-9))

        return {
            "course_code": course_code,
            "student_id": student_id,
            "total_sessions": total_sessions,
            "attended_sessions": attended_sessions,
            "total_hours": round(total_hours, 2),
            "attended_hours": round(attended_hours, 2),
            "attendance_pct": hour_pct,
            "session_attendance_pct": session_pct,
            "status_breakdown": counts,
            "standing": standing,
            "classes_needed_for_threshold": classes_needed,
        }

    def course_summary(
        self,
        course_code: str,
        student_ids: Optional[Iterable[str]] = None,
        start_date: Optional[date | str] = None,
        end_date: Optional[date | str] = None,
        required_pct: float = 75.0,
        condonation_pct: float = 65.0,
        warning_pct: float = 85.0,
    ) -> Dict[str, Any]:
        """Compute course-wide attendance summary, student table, and shortage alerts."""
        sessions = self.list_sessions(course_code=course_code, start_date=start_date, end_date=end_date)
        discovered_ids = sorted({sid for sess in sessions for sid in sess.records.keys()})
        target_ids = sorted(set(student_ids) | set(discovered_ids)) if student_ids is not None else discovered_ids

        students_summary: List[Dict[str, Any]] = []
        alerts: List[Dict[str, Any]] = []
        for sid in target_ids:
            row = self.student_summary(
                course_code=course_code,
                student_id=sid,
                start_date=start_date,
                end_date=end_date,
                required_pct=required_pct,
                condonation_pct=condonation_pct,
                warning_pct=warning_pct,
            )
            students_summary.append(row)
            if row["standing"] in {"detained_shortage", "condonation_eligible", "warning"}:
                alerts.append(
                    {
                        "student_id": sid,
                        "attendance_pct": row["attendance_pct"],
                        "standing": row["standing"],
                        "classes_needed_for_threshold": row["classes_needed_for_threshold"],
                    }
                )

        avg_pct = (
            round(sum(r["attendance_pct"] for r in students_summary) / len(students_summary), 2)
            if students_summary
            else 0.0
        )
        return {
            "course_code": course_code,
            "total_sessions": len(sessions),
            "total_hours": round(sum(s.hours for s in sessions), 2),
            "total_students": len(students_summary),
            "average_attendance_pct": avg_pct,
            "required_pct": required_pct,
            "condonation_pct": condonation_pct,
            "shortage_count": sum(1 for r in students_summary if r["attendance_pct"] < required_pct),
            "alerts": alerts,
            "students": students_summary,
        }

    def export_csv(self, course_code: str) -> str:
        """Export attendance summary for a course as CSV."""
        summary = self.course_summary(course_code)
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(
            [
                "student_id",
                "total_sessions",
                "attended_sessions",
                "total_hours",
                "attended_hours",
                "attendance_pct",
                "standing",
                "classes_needed_for_threshold",
            ]
        )
        for row in summary["students"]:
            writer.writerow(
                [
                    row["student_id"],
                    row["total_sessions"],
                    row["attended_sessions"],
                    row["total_hours"],
                    row["attended_hours"],
                    row["attendance_pct"],
                    row["standing"],
                    row["classes_needed_for_threshold"],
                ]
            )
        return buf.getvalue()

    def import_sessions_csv(self, course_code: str, csv_text: str) -> List[AttendanceSession]:
        """Import attendance records from CSV (columns: session_id,session_date,student_id,status,topic,hours)."""
        reader = csv.DictReader(io.StringIO(csv_text.strip()))
        grouped: Dict[str, Dict[str, Any]] = {}
        for row in reader:
            sid = row["session_id"].strip()
            bucket = grouped.setdefault(
                sid,
                {
                    "session_date": row["session_date"].strip(),
                    "topic": row.get("topic", "").strip(),
                    "hours": float(row.get("hours") or 1.0),
                    "records": {},
                },
            )
            bucket["records"][row["student_id"].strip()] = AttendanceStatus(row["status"].strip().lower())

        created: List[AttendanceSession] = []
        for sid, payload in grouped.items():
            created.append(
                self.record_session(
                    session_id=sid,
                    course_code=course_code,
                    session_date=payload["session_date"],
                    records=payload["records"],
                    topic=payload["topic"],
                    hours=payload["hours"],
                )
            )
        return created

    def to_dict(self) -> Dict[str, Any]:
        return {"sessions": {sid: s.to_dict() for sid, s in self.sessions.items()}}

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "AttendanceManager":
        mgr = cls()
        for sid, sdata in data.get("sessions", {}).items():
            mgr.sessions[sid] = AttendanceSession.from_dict(sdata)
        return mgr


def _classify_attendance(
    pct: float,
    required_pct: float,
    condonation_pct: float,
    warning_pct: float,
) -> str:
    if pct < condonation_pct:
        return "detained_shortage"
    if pct < required_pct:
        return "condonation_eligible"
    if pct < warning_pct:
        return "warning"
    return "eligible"
