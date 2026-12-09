"""Institutional event & activity management with automated certificate generation."""

from __future__ import annotations

import html
from dataclasses import dataclass, field
from datetime import date
from typing import Any, Dict, List, Optional

from .exceptions import ConflictError, NotFoundError
from .models import parse_date


@dataclass
class InstitutionalEvent:
    """Workshop, seminar, hackathon, technical/cultural/sports event, industrial visit, or guest lecture."""

    event_id: str
    title: str
    category: str  # workshop | seminar | hackathon | technical | cultural | sports | industrial_visit | guest_lecture
    event_date: date
    organizer: str
    department: str = ""
    resource_person: str = ""
    participants: List[Dict[str, Any]] = field(default_factory=list)  # {"id", "name", "role"}
    outcomes: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "event_id": self.event_id,
            "title": self.title,
            "category": self.category,
            "event_date": self.event_date.isoformat(),
            "organizer": self.organizer,
            "department": self.department,
            "resource_person": self.resource_person,
            "participants": list(self.participants),
            "outcomes": self.outcomes,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "InstitutionalEvent":
        return cls(
            event_id=data["event_id"],
            title=data["title"],
            category=data["category"],
            event_date=parse_date(data["event_date"]),
            organizer=data["organizer"],
            department=data.get("department", ""),
            resource_person=data.get("resource_person", ""),
            participants=list(data.get("participants", [])),
            outcomes=data.get("outcomes", ""),
        )


class EventActivityManager:
    """Tracks institutional events, participation, certificates, and consolidated activity reports."""

    def __init__(self) -> None:
        self.events: Dict[str, InstitutionalEvent] = {}
        self.certificates: List[Dict[str, Any]] = []

    def add_event(
        self,
        event_id: str,
        title: str,
        category: str,
        event_date: date | str,
        organizer: str,
        department: str = "",
        resource_person: str = "",
        outcomes: str = "",
    ) -> InstitutionalEvent:
        if event_id in self.events:
            raise ConflictError(f"Institutional event '{event_id}' already exists.")
        ev = InstitutionalEvent(
            event_id=event_id,
            title=title,
            category=category,
            event_date=parse_date(event_date),
            organizer=organizer,
            department=department,
            resource_person=resource_person,
            outcomes=outcomes,
        )
        self.events[event_id] = ev
        return ev

    def record_participation(
        self,
        event_id: str,
        participant_id: str,
        participant_name: str,
        role: str = "participant",
    ) -> Dict[str, Any]:
        if event_id not in self.events:
            raise NotFoundError(f"Institutional event '{event_id}' not found.")
        entry = {"id": participant_id, "name": participant_name, "role": role}
        self.events[event_id].participants.append(entry)
        return entry

    def generate_certificate(
        self,
        event_id: str,
        participant_id: str,
        institution_name: str,
        fmt: str = "html",
    ) -> Dict[str, Any]:
        if event_id not in self.events:
            raise NotFoundError(f"Institutional event '{event_id}' not found.")
        ev = self.events[event_id]
        part = next((p for p in ev.participants if p["id"] == participant_id), None)
        if not part:
            raise NotFoundError(f"Participant '{participant_id}' not registered in event '{event_id}'.")
        cert_id = f"CERT-{ev.event_id}-{participant_id}"
        if fmt == "html":
            content = (
                f"<!DOCTYPE html><html><body style='font-family:Georgia,serif;border:8px double #1e3a8a;"
                f"padding:40px;max-width:760px;margin:24px auto;text-align:center;'>"
                f"<h1>{html.escape(institution_name)}</h1>"
                f"<h2>Certificate of {html.escape(part['role'].title())}</h2>"
                f"<p>This certifies that <strong>{html.escape(part['name'])}</strong> ({html.escape(participant_id)}) "
                f"participated in the {html.escape(ev.category.replace('_', ' '))} titled "
                f"<strong>{html.escape(ev.title)}</strong> held on {ev.event_date.isoformat()}.</p>"
                f"<p style='margin-top:32px;color:#475569;font-size:0.85rem;'>Certificate ID: {html.escape(cert_id)}</p>"
                f"</body></html>"
            )
        else:
            content = (
                f"# Certificate of {part['role'].title()}\n\n"
                f"**Institution:** {institution_name}\n\n"
                f"This certifies that **{part['name']}** (`{participant_id}`) participated in "
                f"**{ev.title}** ({ev.category}) on `{ev.event_date.isoformat()}`.\n\n"
                f"**Certificate ID:** `{cert_id}`\n"
            )
        record = {
            "certificate_id": cert_id,
            "event_id": event_id,
            "participant_id": participant_id,
            "participant_name": part["name"],
            "format": fmt,
            "content": content,
        }
        self.certificates.append(record)
        return record

    def consolidated_report(self, department: Optional[str] = None) -> Dict[str, Any]:
        selected = [
            e for e in self.events.values() if department is None or e.department in ("", department)
        ]
        by_category: Dict[str, int] = {}
        total_participants = 0
        for ev in selected:
            by_category[ev.category] = by_category.get(ev.category, 0) + 1
            total_participants += len(ev.participants)
        return {
            "total_events": len(selected),
            "total_participants": total_participants,
            "certificates_issued": len(self.certificates),
            "events_by_category": by_category,
            "events": [e.to_dict() for e in sorted(selected, key=lambda x: x.event_date)],
        }

    def to_dict(self) -> Dict[str, Any]:
        return {
            "events": {eid: e.to_dict() for eid, e in self.events.items()},
            "certificates": list(self.certificates),
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "EventActivityManager":
        mgr = cls()
        for eid, edata in data.get("events", {}).items():
            mgr.events[eid] = InstitutionalEvent.from_dict(edata)
        mgr.certificates = list(data.get("certificates", []))
        return mgr
