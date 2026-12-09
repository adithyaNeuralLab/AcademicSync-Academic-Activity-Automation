"""Automated Meeting Management: agendas, attendance, MoM, action items, and reminders."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Any, Dict, List, Optional

from .exceptions import ConflictError, NotFoundError
from .models import parse_date


@dataclass
class ActionItem:
    """Action item assigned in a department/faculty/IQAC meeting."""

    item_id: str
    task: str
    owner: str
    due_date: date
    status: str = "open"  # open | in_progress | completed

    def to_dict(self) -> Dict[str, Any]:
        return {
            "item_id": self.item_id,
            "task": self.task,
            "owner": self.owner,
            "due_date": self.due_date.isoformat(),
            "status": self.status,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ActionItem":
        return cls(
            item_id=data["item_id"],
            task=data["task"],
            owner=data["owner"],
            due_date=parse_date(data["due_date"]),
            status=data.get("status", "open"),
        )


@dataclass
class MeetingRecord:
    """Academic meeting with agenda, attendees, minutes, and action items."""

    meeting_id: str
    title: str
    meeting_type: str  # department | iqac | bos | dac | mentorship | exam_committee
    meeting_date: date
    chairperson: str
    agenda: List[str] = field(default_factory=list)
    attendees: List[str] = field(default_factory=list)
    minutes: str = ""
    action_items: List[ActionItem] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "meeting_id": self.meeting_id,
            "title": self.title,
            "meeting_type": self.meeting_type,
            "meeting_date": self.meeting_date.isoformat(),
            "chairperson": self.chairperson,
            "agenda": list(self.agenda),
            "attendees": list(self.attendees),
            "minutes": self.minutes,
            "action_items": [a.to_dict() for a in self.action_items],
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "MeetingRecord":
        return cls(
            meeting_id=data["meeting_id"],
            title=data["title"],
            meeting_type=data["meeting_type"],
            meeting_date=parse_date(data["meeting_date"]),
            chairperson=data["chairperson"],
            agenda=list(data.get("agenda", [])),
            attendees=list(data.get("attendees", [])),
            minutes=data.get("minutes", ""),
            action_items=[ActionItem.from_dict(a) for a in data.get("action_items", [])],
        )


class MeetingManager:
    """Automates meeting agendas, minutes of meetings (MoM), action-item assignment, and reminders."""

    def __init__(self) -> None:
        self.meetings: Dict[str, MeetingRecord] = {}

    def schedule_meeting(
        self,
        meeting_id: str,
        title: str,
        meeting_type: str,
        meeting_date: date | str,
        chairperson: str,
        agenda: Optional[List[str]] = None,
        attendees: Optional[List[str]] = None,
    ) -> MeetingRecord:
        if meeting_id in self.meetings:
            raise ConflictError(f"Meeting '{meeting_id}' already exists.")
        rec = MeetingRecord(
            meeting_id=meeting_id,
            title=title,
            meeting_type=meeting_type,
            meeting_date=parse_date(meeting_date),
            chairperson=chairperson,
            agenda=list(agenda or []),
            attendees=list(attendees or []),
        )
        self.meetings[meeting_id] = rec
        return rec

    def record_minutes(
        self,
        meeting_id: str,
        minutes: str,
        attendees: Optional[List[str]] = None,
        action_items: Optional[List[Dict[str, Any]]] = None,
    ) -> MeetingRecord:
        if meeting_id not in self.meetings:
            raise NotFoundError(f"Meeting '{meeting_id}' not found.")
        rec = self.meetings[meeting_id]
        rec.minutes = minutes
        if attendees is not None:
            rec.attendees = list(attendees)
        for idx, item in enumerate(action_items or [], start=len(rec.action_items) + 1):
            rec.action_items.append(
                ActionItem(
                    item_id=item.get("item_id") or f"{meeting_id}-AI-{idx:02d}",
                    task=item["task"],
                    owner=item["owner"],
                    due_date=parse_date(item["due_date"]),
                    status=item.get("status", "open"),
                )
            )
        return rec

    def complete_action_item(self, meeting_id: str, item_id: str) -> ActionItem:
        if meeting_id not in self.meetings:
            raise NotFoundError(f"Meeting '{meeting_id}' not found.")
        for item in self.meetings[meeting_id].action_items:
            if item.item_id == item_id:
                item.status = "completed"
                return item
        raise NotFoundError(f"Action item '{item_id}' not found.")

    def overdue_action_items(self, as_of: Optional[date | str] = None) -> List[Dict[str, Any]]:
        ref = parse_date(as_of) if as_of else date.today()
        overdue: List[Dict[str, Any]] = []
        for m in self.meetings.values():
            for item in m.action_items:
                if item.status != "completed" and item.due_date < ref:
                    overdue.append({"meeting_id": m.meeting_id, "meeting_title": m.title, **item.to_dict()})
        return overdue

    def render_mom_markdown(self, meeting_id: str) -> str:
        if meeting_id not in self.meetings:
            raise NotFoundError(f"Meeting '{meeting_id}' not found.")
        m = self.meetings[meeting_id]
        lines = [
            f"# Minutes of Meeting: {m.title}",
            f"- **Date:** {m.meeting_date.isoformat()} | **Type:** {m.meeting_type} | **Chairperson:** {m.chairperson}",
            f"- **Attendees:** {', '.join(m.attendees) or 'None recorded'}",
            "",
            "## Agenda",
            *[f"- {a}" for a in m.agenda],
            "",
            "## Discussion & Minutes",
            m.minutes or "_No minutes recorded._",
            "",
            "## Action Items",
        ]
        for ai in m.action_items:
            lines.append(f"- [{ai.status.upper()}] `{ai.item_id}`: {ai.task} (Owner: {ai.owner}, Due: {ai.due_date.isoformat()})")
        return "\n".join(lines) + "\n"

    def to_dict(self) -> Dict[str, Any]:
        return {"meetings": {mid: m.to_dict() for mid, m in self.meetings.items()}}

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "MeetingManager":
        mgr = cls()
        for mid, mdata in data.get("meetings", {}).items():
            mgr.meetings[mid] = MeetingRecord.from_dict(mdata)
        return mgr
