"""Student mentoring & counselling management: allocations, meetings, difficulties, parent logs."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Any, Dict, List, Optional

from .exceptions import ConflictError, NotFoundError
from .models import parse_date


@dataclass
class MentoringMeeting:
    """Recorded mentoring or counselling session."""

    meeting_id: str
    mentor_id: str
    student_id: str
    meeting_date: date
    academic_progress_notes: str
    learning_difficulties: List[str] = field(default_factory=list)
    action_plan: str = ""
    parent_contacted: bool = False
    parent_remarks: str = ""
    follow_up_date: Optional[date] = None
    follow_up_completed: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "meeting_id": self.meeting_id,
            "mentor_id": self.mentor_id,
            "student_id": self.student_id,
            "meeting_date": self.meeting_date.isoformat(),
            "academic_progress_notes": self.academic_progress_notes,
            "learning_difficulties": list(self.learning_difficulties),
            "action_plan": self.action_plan,
            "parent_contacted": self.parent_contacted,
            "parent_remarks": self.parent_remarks,
            "follow_up_date": self.follow_up_date.isoformat() if self.follow_up_date else None,
            "follow_up_completed": self.follow_up_completed,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "MentoringMeeting":
        return cls(
            meeting_id=data["meeting_id"],
            mentor_id=data["mentor_id"],
            student_id=data["student_id"],
            meeting_date=parse_date(data["meeting_date"]),
            academic_progress_notes=data["academic_progress_notes"],
            learning_difficulties=list(data.get("learning_difficulties", [])),
            action_plan=data.get("action_plan", ""),
            parent_contacted=bool(data.get("parent_contacted", False)),
            parent_remarks=data.get("parent_remarks", ""),
            follow_up_date=parse_date(data["follow_up_date"]) if data.get("follow_up_date") else None,
            follow_up_completed=bool(data.get("follow_up_completed", False)),
        )


class MentoringManager:
    """Manages mentor allocations, counselling sessions, parent communication, and follow-ups."""

    def __init__(self) -> None:
        # student_id -> mentor faculty_id
        self.mentor_allocations: Dict[str, str] = {}
        self.meetings: Dict[str, MentoringMeeting] = {}

    def assign_mentor(self, student_id: str, mentor_id: str) -> None:
        self.mentor_allocations[student_id] = mentor_id

    def assign_mentees(self, mentor_id: str, student_ids: List[str]) -> None:
        for sid in student_ids:
            self.mentor_allocations[sid] = mentor_id

    def log_meeting(
        self,
        meeting_id: str,
        student_id: str,
        meeting_date: date | str,
        academic_progress_notes: str,
        mentor_id: Optional[str] = None,
        learning_difficulties: Optional[List[str]] = None,
        action_plan: str = "",
        parent_contacted: bool = False,
        parent_remarks: str = "",
        follow_up_date: Optional[date | str] = None,
    ) -> MentoringMeeting:
        if meeting_id in self.meetings:
            raise ConflictError(f"Mentoring meeting '{meeting_id}' already exists.")
        resolved_mentor = mentor_id or self.mentor_allocations.get(student_id)
        if not resolved_mentor:
            raise NotFoundError(f"No mentor assigned to student '{student_id}'.")
        meeting = MentoringMeeting(
            meeting_id=meeting_id,
            mentor_id=resolved_mentor,
            student_id=student_id,
            meeting_date=parse_date(meeting_date),
            academic_progress_notes=academic_progress_notes,
            learning_difficulties=list(learning_difficulties or []),
            action_plan=action_plan,
            parent_contacted=parent_contacted,
            parent_remarks=parent_remarks,
            follow_up_date=parse_date(follow_up_date) if follow_up_date else None,
        )
        self.meetings[meeting_id] = meeting
        return meeting

    def complete_follow_up(self, meeting_id: str) -> MentoringMeeting:
        if meeting_id not in self.meetings:
            raise NotFoundError(f"Mentoring meeting '{meeting_id}' not found.")
        self.meetings[meeting_id].follow_up_completed = True
        return self.meetings[meeting_id]

    def pending_follow_ups(self, as_of: Optional[date | str] = None) -> List[Dict[str, Any]]:
        ref = parse_date(as_of) if as_of else date.today()
        pending: List[Dict[str, Any]] = []
        for m in self.meetings.values():
            if not m.follow_up_completed and m.follow_up_date is not None:
                pending.append(
                    {
                        **m.to_dict(),
                        "overdue": m.follow_up_date < ref,
                    }
                )
        pending.sort(key=lambda item: item["follow_up_date"])
        return pending

    def mentor_summary(self, mentor_id: Optional[str] = None) -> Dict[str, Any]:
        mentees = [
            sid for sid, mid in self.mentor_allocations.items() if mentor_id is None or mid == mentor_id
        ]
        sessions = [m for m in self.meetings.values() if mentor_id is None or m.mentor_id == mentor_id]
        return {
            "mentor_id": mentor_id or "all",
            "assigned_mentees": len(mentees),
            "meetings_logged": len(sessions),
            "parent_contacts": sum(1 for m in sessions if m.parent_contacted),
            "pending_follow_ups": len([m for m in sessions if not m.follow_up_completed and m.follow_up_date]),
        }

    def to_dict(self) -> Dict[str, Any]:
        return {
            "mentor_allocations": dict(self.mentor_allocations),
            "meetings": {mid: m.to_dict() for mid, m in self.meetings.items()},
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "MentoringManager":
        mgr = cls()
        mgr.mentor_allocations = dict(data.get("mentor_allocations", {}))
        for mid, mdata in data.get("meetings", {}).items():
            mgr.meetings[mid] = MentoringMeeting.from_dict(mdata)
        return mgr
