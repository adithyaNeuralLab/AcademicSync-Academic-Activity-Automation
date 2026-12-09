"""Academic calendar management, schedule generation, and iCalendar export."""

from __future__ import annotations

import csv
import io
from datetime import date, timedelta
from typing import Any, Dict, Iterable, List, Optional, Sequence

from .exceptions import ConflictError, NotFoundError, ValidationError
from .models import AcademicTerm, CalendarEvent, EventType, parse_date


NON_INSTRUCTIONAL_TYPES = {EventType.HOLIDAY, EventType.BREAK}


class AcademicCalendarManager:
    """Manages academic terms, events, holidays, working days, and schedules."""

    def __init__(self) -> None:
        self.terms: Dict[str, AcademicTerm] = {}
        self.events: Dict[str, CalendarEvent] = {}

    def add_term(
        self,
        term_id: str,
        name: str,
        start_date: date | str,
        end_date: date | str,
        working_weekdays: Optional[Sequence[int]] = None,
    ) -> AcademicTerm:
        """Register a new academic term or semester."""
        if term_id in self.terms:
            raise ConflictError(f"Term '{term_id}' already exists.")
        start = parse_date(start_date)
        end = parse_date(end_date)
        if end < start:
            raise ValidationError("Term end_date cannot be earlier than start_date.")
        weekdays = list(working_weekdays) if working_weekdays is not None else [0, 1, 2, 3, 4]
        for day in weekdays:
            if day < 0 or day > 6:
                raise ValidationError(f"Invalid weekday index '{day}'; must be 0 (Mon) through 6 (Sun).")
        term = AcademicTerm(
            term_id=term_id,
            name=name,
            start_date=start,
            end_date=end,
            working_weekdays=sorted(set(weekdays)),
        )
        self.terms[term_id] = term
        return term

    def get_term(self, term_id: str) -> AcademicTerm:
        if term_id not in self.terms:
            raise NotFoundError(f"Term '{term_id}' not found.")
        return self.terms[term_id]

    def add_event(
        self,
        event_id: str,
        title: str,
        start_date: date | str,
        end_date: Optional[date | str] = None,
        event_type: EventType | str = EventType.OTHER,
        description: str = "",
        course_code: Optional[str] = None,
        is_non_instructional: Optional[bool] = None,
    ) -> CalendarEvent:
        """Add an academic event, holiday, exam window, or deadline."""
        if event_id in self.events:
            raise ConflictError(f"Event '{event_id}' already exists.")
        start = parse_date(start_date)
        end = parse_date(end_date) if end_date is not None else start
        if end < start:
            raise ValidationError("Event end_date cannot be earlier than start_date.")
        etype = event_type if isinstance(event_type, EventType) else EventType(event_type)
        non_instr = (
            is_non_instructional
            if is_non_instructional is not None
            else (etype in NON_INSTRUCTIONAL_TYPES)
        )
        event = CalendarEvent(
            event_id=event_id,
            title=title,
            start_date=start,
            end_date=end,
            event_type=etype,
            description=description,
            course_code=course_code,
            is_non_instructional=non_instr,
        )
        self.events[event_id] = event
        return event

    def add_holiday(
        self,
        event_id: str,
        title: str,
        start_date: date | str,
        end_date: Optional[date | str] = None,
        description: str = "",
    ) -> CalendarEvent:
        """Convenience helper to register a non-instructional holiday."""
        return self.add_event(
            event_id=event_id,
            title=title,
            start_date=start_date,
            end_date=end_date,
            event_type=EventType.HOLIDAY,
            description=description,
            is_non_instructional=True,
        )

    def remove_event(self, event_id: str) -> None:
        if event_id not in self.events:
            raise NotFoundError(f"Event '{event_id}' not found.")
        del self.events[event_id]

    def list_events(
        self,
        start_date: Optional[date | str] = None,
        end_date: Optional[date | str] = None,
        event_type: Optional[EventType | str] = None,
        course_code: Optional[str] = None,
    ) -> List[CalendarEvent]:
        """List events filtered by date range, event type, or course."""
        start = parse_date(start_date) if start_date else None
        end = parse_date(end_date) if end_date else None
        etype = (
            event_type
            if (event_type is None or isinstance(event_type, EventType))
            else EventType(event_type)
        )
        results: List[CalendarEvent] = []
        for event in self.events.values():
            if start and event.end_date < start:
                continue
            if end and event.start_date > end:
                continue
            if etype and event.event_type != etype:
                continue
            if course_code and event.course_code not in (None, course_code):
                continue
            results.append(event)
        results.sort(key=lambda ev: (ev.start_date, ev.end_date, ev.event_id))
        return results

    def non_instructional_dates(
        self,
        start_date: Optional[date | str] = None,
        end_date: Optional[date | str] = None,
        include_exams: bool = True,
    ) -> set[date]:
        """Return all dates blocked for regular instruction."""
        blocked: set[date] = set()
        start = parse_date(start_date) if start_date else None
        end = parse_date(end_date) if end_date else None
        for event in self.events.values():
            blocks = event.is_non_instructional or (include_exams and event.event_type == EventType.EXAM)
            if not blocks:
                continue
            cur = event.start_date
            while cur <= event.end_date:
                if (start is None or cur >= start) and (end is None or cur <= end):
                    blocked.add(cur)
                cur += timedelta(days=1)
        return blocked

    def get_working_days(
        self,
        term_id: str,
        include_exams_as_blocked: bool = True,
        start_date: Optional[date | str] = None,
        end_date: Optional[date | str] = None,
    ) -> List[date]:
        """Return ordered instructional working dates within a term."""
        term = self.get_term(term_id)
        start = max(term.start_date, parse_date(start_date)) if start_date else term.start_date
        end = min(term.end_date, parse_date(end_date)) if end_date else term.end_date
        if end < start:
            return []
        blocked = self.non_instructional_dates(start, end, include_exams=include_exams_as_blocked)
        allowed_weekdays = set(term.working_weekdays)
        days: List[date] = []
        cur = start
        while cur <= end:
            if cur.weekday() in allowed_weekdays and cur not in blocked:
                days.append(cur)
            cur += timedelta(days=1)
        return days

    def generate_class_schedule(
        self,
        term_id: str,
        weekday_slots: Sequence[int] | Dict[int, float],
        max_sessions: Optional[int] = None,
        start_date: Optional[date | str] = None,
        end_date: Optional[date | str] = None,
    ) -> List[Dict[str, Any]]:
        """Generate ordered class session dates and hours skipping holidays/exams."""
        if isinstance(weekday_slots, dict):
            slot_hours = {int(k): float(v) for k, v in weekday_slots.items()}
        else:
            slot_hours = {int(d): 1.0 for d in weekday_slots}
        if not slot_hours:
            raise ValidationError("At least one weekday slot is required to generate a schedule.")
        for day, hours in slot_hours.items():
            if day < 0 or day > 6:
                raise ValidationError(f"Invalid weekday index '{day}'.")
            if hours <= 0:
                raise ValidationError("Session hours must be positive.")

        working_days = self.get_working_days(
            term_id=term_id,
            include_exams_as_blocked=True,
            start_date=start_date,
            end_date=end_date,
        )
        schedule: List[Dict[str, Any]] = []
        for day in working_days:
            if day.weekday() in slot_hours:
                schedule.append(
                    {
                        "session_number": len(schedule) + 1,
                        "date": day,
                        "weekday": day.strftime("%A"),
                        "hours": slot_hours[day.weekday()],
                    }
                )
                if max_sessions is not None and len(schedule) >= max_sessions:
                    break
        return schedule

    def summary(self, term_id: str) -> Dict[str, Any]:
        """Compute calendar metrics for a term."""
        term = self.get_term(term_id)
        total_days = (term.end_date - term.start_date).days + 1
        instructional_days = self.get_working_days(term_id, include_exams_as_blocked=True)
        term_events = self.list_events(term.start_date, term.end_date)
        counts_by_type: Dict[str, int] = {}
        for ev in term_events:
            counts_by_type[ev.event_type.value] = counts_by_type.get(ev.event_type.value, 0) + 1
        return {
            "term_id": term.term_id,
            "term_name": term.name,
            "start_date": term.start_date.isoformat(),
            "end_date": term.end_date.isoformat(),
            "total_calendar_days": total_days,
            "instructional_days": len(instructional_days),
            "instructional_weeks": round(len(instructional_days) / max(len(term.working_weekdays), 1), 2),
            "total_events": len(term_events),
            "events_by_type": counts_by_type,
        }

    def export_ics(self, events: Optional[Iterable[CalendarEvent]] = None, calendar_name: str = "AcademicSync Calendar") -> str:
        """Export calendar events to RFC 5545 iCalendar (.ics) string."""
        items = list(events) if events is not None else self.list_events()
        lines = [
            "BEGIN:VCALENDAR",
            "VERSION:2.0",
            "PRODID:-//AcademicSync//Academic Calendar//EN",
            f"X-WR-CALNAME:{_escape_ics(calendar_name)}",
        ]
        for ev in items:
            dt_end_exclusive = ev.end_date + timedelta(days=1)
            lines.extend(
                [
                    "BEGIN:VEVENT",
                    f"UID:{ev.event_id}@academicsync",
                    f"DTSTART;VALUE=DATE:{ev.start_date.strftime('%Y%m%d')}",
                    f"DTEND;VALUE=DATE:{dt_end_exclusive.strftime('%Y%m%d')}",
                    f"SUMMARY:{_escape_ics(ev.title)}",
                    f"CATEGORIES:{ev.event_type.value.upper()}",
                    f"DESCRIPTION:{_escape_ics(ev.description)}",
                    "END:VEVENT",
                ]
            )
        lines.append("END:VCALENDAR")
        return "\r\n".join(lines) + "\r\n"

    def export_csv(self, events: Optional[Iterable[CalendarEvent]] = None) -> str:
        """Export calendar events as CSV."""
        items = list(events) if events is not None else self.list_events()
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(["event_id", "title", "start_date", "end_date", "event_type", "course_code", "is_non_instructional", "description"])
        for ev in items:
            writer.writerow([
                ev.event_id,
                ev.title,
                ev.start_date.isoformat(),
                ev.end_date.isoformat(),
                ev.event_type.value,
                ev.course_code or "",
                str(ev.is_non_instructional),
                ev.description,
            ])
        return buf.getvalue()

    def to_dict(self) -> Dict[str, Any]:
        return {
            "terms": {tid: t.to_dict() for tid, t in self.terms.items()},
            "events": {eid: e.to_dict() for eid, e in self.events.items()},
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "AcademicCalendarManager":
        mgr = cls()
        for tid, tdata in data.get("terms", {}).items():
            mgr.terms[tid] = AcademicTerm.from_dict(tdata)
        for eid, edata in data.get("events", {}).items():
            mgr.events[eid] = CalendarEvent.from_dict(edata)
        return mgr


def _escape_ics(text: str) -> str:
    return (
        text.replace("\\", "\\\\")
        .replace(";", "\\;")
        .replace(",", "\\,")
        .replace("\n", "\\n")
    )
