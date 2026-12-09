"""Automated timetable generation, conflict detection, and faculty leave/substitution."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

from .exceptions import ConflictError, NotFoundError, ValidationError
from .models import parse_date


@dataclass
class Room:
    """Classroom or laboratory space."""

    room_id: str
    name: str
    room_type: str = "lecture"  # lecture | lab | seminar
    capacity: int = 60

    def to_dict(self) -> Dict[str, Any]:
        return {"room_id": self.room_id, "name": self.name, "room_type": self.room_type, "capacity": self.capacity}

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Room":
        return cls(**data)


@dataclass
class TimetableSlot:
    """Single weekly timetable allocation."""

    slot_id: str
    weekday: int  # 0=Mon .. 6=Sun
    period: int  # 1..N
    start_time: str
    end_time: str
    course_code: str
    faculty_id: str
    room_id: str
    section: str = "A"
    session_type: str = "lecture"  # lecture | tutorial | lab

    def to_dict(self) -> Dict[str, Any]:
        return {
            "slot_id": self.slot_id,
            "weekday": self.weekday,
            "period": self.period,
            "start_time": self.start_time,
            "end_time": self.end_time,
            "course_code": self.course_code,
            "faculty_id": self.faculty_id,
            "room_id": self.room_id,
            "section": self.section,
            "session_type": self.session_type,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "TimetableSlot":
        return cls(**data)


@dataclass
class FacultyLeaveRequest:
    """Faculty leave request and automated substitution mapping."""

    leave_id: str
    faculty_id: str
    start_date: date
    end_date: date
    leave_type: str = "casual"  # casual | sick | duty | conference
    reason: str = ""
    status: str = "approved"  # pending | approved | rejected
    substitutions: List[Dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "leave_id": self.leave_id,
            "faculty_id": self.faculty_id,
            "start_date": self.start_date.isoformat(),
            "end_date": self.end_date.isoformat(),
            "leave_type": self.leave_type,
            "reason": self.reason,
            "status": self.status,
            "substitutions": list(self.substitutions),
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "FacultyLeaveRequest":
        return cls(
            leave_id=data["leave_id"],
            faculty_id=data["faculty_id"],
            start_date=parse_date(data["start_date"]),
            end_date=parse_date(data["end_date"]),
            leave_type=data.get("leave_type", "casual"),
            reason=data.get("reason", ""),
            status=data.get("status", "approved"),
            substitutions=list(data.get("substitutions", [])),
        )


DEFAULT_PERIOD_TIMES: Dict[int, Tuple[str, str]] = {
    1: ("09:00", "10:00"),
    2: ("10:00", "11:00"),
    3: ("11:15", "12:15"),
    4: ("12:15", "13:15"),
    5: ("14:00", "15:00"),
    6: ("15:00", "16:00"),
    7: ("16:00", "17:00"),
}


class TimetableManager:
    """Automated timetable generator, conflict detector, and leave substitution engine."""

    def __init__(self) -> None:
        self.rooms: Dict[str, Room] = {}
        self.slots: Dict[str, TimetableSlot] = {}
        # faculty_id -> set of (weekday, period) available; if absent, all slots are considered available
        self.faculty_availability: Dict[str, Set[Tuple[int, int]]] = {}
        self.leaves: Dict[str, FacultyLeaveRequest] = {}

    def add_room(self, room_id: str, name: str, room_type: str = "lecture", capacity: int = 60) -> Room:
        if room_id in self.rooms:
            raise ConflictError(f"Room '{room_id}' already exists.")
        room = Room(room_id=room_id, name=name, room_type=room_type, capacity=int(capacity))
        self.rooms[room_id] = room
        return room

    def set_faculty_availability(self, faculty_id: str, available_slots: Sequence[Tuple[int, int]]) -> None:
        """Restrict a faculty member's available (weekday, period) pairs."""
        self.faculty_availability[faculty_id] = {(int(w), int(p)) for w, p in available_slots}

    def add_slot(
        self,
        slot_id: str,
        weekday: int,
        period: int,
        course_code: str,
        faculty_id: str,
        room_id: str,
        section: str = "A",
        session_type: str = "lecture",
        start_time: Optional[str] = None,
        end_time: Optional[str] = None,
        check_conflicts: bool = True,
    ) -> TimetableSlot:
        if slot_id in self.slots:
            raise ConflictError(f"Timetable slot '{slot_id}' already exists.")
        if room_id not in self.rooms:
            raise NotFoundError(f"Room '{room_id}' not found.")
        st, et = DEFAULT_PERIOD_TIMES.get(period, ("09:00", "10:00"))
        slot = TimetableSlot(
            slot_id=slot_id,
            weekday=int(weekday),
            period=int(period),
            start_time=start_time or st,
            end_time=end_time or et,
            course_code=course_code,
            faculty_id=faculty_id,
            room_id=room_id,
            section=section,
            session_type=session_type,
        )
        if check_conflicts:
            conflicts = self._slot_conflicts(slot)
            if conflicts:
                raise ConflictError("; ".join(conflicts))
        self.slots[slot_id] = slot
        return slot

    def _slot_conflicts(self, candidate: TimetableSlot) -> List[str]:
        issues: List[str] = []
        avail = self.faculty_availability.get(candidate.faculty_id)
        if avail is not None and (candidate.weekday, candidate.period) not in avail:
            issues.append(f"Faculty {candidate.faculty_id} unavailable at ({candidate.weekday}, P{candidate.period})")

        for existing in self.slots.values():
            if existing.weekday == candidate.weekday and existing.period == candidate.period:
                if existing.faculty_id == candidate.faculty_id:
                    issues.append(f"Faculty clash for {candidate.faculty_id} at ({candidate.weekday}, P{candidate.period})")
                if existing.room_id == candidate.room_id:
                    issues.append(f"Room clash for {candidate.room_id} at ({candidate.weekday}, P{candidate.period})")
                if existing.section == candidate.section:
                    issues.append(f"Section clash for {candidate.section} at ({candidate.weekday}, P{candidate.period})")
        return issues

    def detect_conflicts(self) -> List[Dict[str, Any]]:
        """Scan the entire timetable for faculty, room, section, or availability conflicts."""
        issues: List[Dict[str, Any]] = []
        ordered = list(self.slots.values())
        for i, a in enumerate(ordered):
            avail = self.faculty_availability.get(a.faculty_id)
            if avail is not None and (a.weekday, a.period) not in avail:
                issues.append({"type": "availability", "slot_id": a.slot_id, "faculty_id": a.faculty_id})
            for b in ordered[i + 1 :]:
                if a.weekday == b.weekday and a.period == b.period:
                    if a.faculty_id == b.faculty_id:
                        issues.append({"type": "faculty_clash", "slots": [a.slot_id, b.slot_id], "faculty_id": a.faculty_id})
                    if a.room_id == b.room_id:
                        issues.append({"type": "room_clash", "slots": [a.slot_id, b.slot_id], "room_id": a.room_id})
                    if a.section == b.section:
                        issues.append({"type": "section_clash", "slots": [a.slot_id, b.slot_id], "section": a.section})
        return issues

    def generate_timetable(
        self,
        requirements: List[Dict[str, Any]],
        weekdays: Sequence[int] = (0, 1, 2, 3, 4),
        periods: Sequence[int] = (1, 2, 3, 4, 5, 6),
        faculty_max_hours: Optional[Dict[str, float]] = None,
        clear_existing: bool = True,
    ) -> Dict[str, Any]:
        """Automatically optimize and generate conflict-free weekly timetable slots.

        Each item in `requirements`:
          {"course_code", "faculty_id", "hours_per_week", "section" (opt), "session_type" (opt), "min_capacity" (opt)}
        """
        if clear_existing:
            self.slots.clear()
        if not self.rooms:
            raise ValidationError("At least one room must be registered before generating a timetable.")

        # Expand sessions and sort harder-to-place (labs, constrained faculty) first
        expanded: List[Dict[str, Any]] = []
        for req in requirements:
            hrs = int(round(float(req["hours_per_week"])))
            for idx in range(hrs):
                expanded.append(
                    {
                        "course_code": req["course_code"],
                        "faculty_id": req["faculty_id"],
                        "section": req.get("section", "A"),
                        "session_type": req.get("session_type", "lecture"),
                        "min_capacity": int(req.get("min_capacity", 30)),
                        "seq": idx + 1,
                    }
                )
        expanded.sort(
            key=lambda x: (
                0 if x["session_type"] == "lab" else 1,
                len(self.faculty_availability.get(x["faculty_id"], set())) or 999,
                x["course_code"],
            )
        )

        assigned_faculty_hours: Dict[str, int] = {}
        course_day_counts: Dict[Tuple[str, str, int], int] = {}
        placed: List[TimetableSlot] = []
        unplaced: List[Dict[str, Any]] = []

        for item in expanded:
            fid = item["faculty_id"]
            if faculty_max_hours and fid in faculty_max_hours:
                if assigned_faculty_hours.get(fid, 0) + 1 > faculty_max_hours[fid]:
                    unplaced.append({**item, "reason": "exceeds_faculty_max_hours"})
                    continue

            req_room_type = "lab" if item["session_type"] == "lab" else "lecture"
            candidate_rooms = [
                r
                for r in self.rooms.values()
                if r.capacity >= item["min_capacity"]
                and (r.room_type == req_room_type or (req_room_type == "lecture" and r.room_type == "seminar"))
            ]
            if not candidate_rooms:
                candidate_rooms = [r for r in self.rooms.values() if r.capacity >= item["min_capacity"]] or list(self.rooms.values())

            # Balance slots across weekdays by preferring days with fewer sessions for this course/section
            best_slot: Optional[TimetableSlot] = None
            best_score = 10_000
            for w in weekdays:
                for p in periods:
                    for room in candidate_rooms:
                        slot_id = f"TT-{item['course_code']}-{item['section']}-{w}-{p}"
                        if slot_id in self.slots:
                            continue
                        st, et = DEFAULT_PERIOD_TIMES.get(p, ("09:00", "10:00"))
                        cand = TimetableSlot(
                            slot_id=slot_id,
                            weekday=w,
                            period=p,
                            start_time=st,
                            end_time=et,
                            course_code=item["course_code"],
                            faculty_id=fid,
                            room_id=room.room_id,
                            section=item["section"],
                            session_type=item["session_type"],
                        )
                        if self._slot_conflicts(cand):
                            continue
                        # Optimization heuristic: spread course across distinct days & prefer earlier periods
                        same_day = course_day_counts.get((item["course_code"], item["section"], w), 0)
                        score = same_day * 100 + p
                        if score < best_score:
                            best_score = score
                            best_slot = cand

            if best_slot is not None:
                self.slots[best_slot.slot_id] = best_slot
                placed.append(best_slot)
                assigned_faculty_hours[fid] = assigned_faculty_hours.get(fid, 0) + 1
                key = (item["course_code"], item["section"], best_slot.weekday)
                course_day_counts[key] = course_day_counts.get(key, 0) + 1
            else:
                unplaced.append({**item, "reason": "no_conflict_free_slot"})

        return {
            "placed_count": len(placed),
            "unplaced_count": len(unplaced),
            "placed_slots": [s.to_dict() for s in placed],
            "unplaced": unplaced,
            "conflicts": self.detect_conflicts(),
        }

    def request_leave_with_substitution(
        self,
        leave_id: str,
        faculty_id: str,
        start_date: date | str,
        end_date: date | str,
        candidate_faculty_ids: Sequence[str],
        leave_type: str = "casual",
        reason: str = "",
        faculty_expertise: Optional[Dict[str, Sequence[str]]] = None,
        faculty_load: Optional[Dict[str, float]] = None,
    ) -> FacultyLeaveRequest:
        """Register faculty leave and automatically assign available replacement faculty to affected slots."""
        if leave_id in self.leaves:
            raise ConflictError(f"Leave request '{leave_id}' already exists.")
        s_date = parse_date(start_date)
        e_date = parse_date(end_date)
        if e_date < s_date:
            raise ValidationError("end_date cannot be earlier than start_date.")

        substitutions: List[Dict[str, Any]] = []
        cur = s_date
        while cur <= e_date:
            w = cur.weekday()
            affected = [
                sl for sl in self.slots.values() if sl.faculty_id == faculty_id and sl.weekday == w
            ]
            affected.sort(key=lambda s: s.period)
            for slot in affected:
                replacement = self._find_replacement(
                    slot=slot,
                    leave_date=cur,
                    absent_faculty_id=faculty_id,
                    candidate_faculty_ids=candidate_faculty_ids,
                    faculty_expertise=faculty_expertise or {},
                    faculty_load=faculty_load or {},
                )
                substitutions.append(
                    {
                        "date": cur.isoformat(),
                        "slot_id": slot.slot_id,
                        "period": slot.period,
                        "course_code": slot.course_code,
                        "room_id": slot.room_id,
                        "section": slot.section,
                        "original_faculty_id": faculty_id,
                        "substitute_faculty_id": replacement,
                        "status": "assigned" if replacement else "unassigned",
                    }
                )
            cur += timedelta(days=1)

        leave = FacultyLeaveRequest(
            leave_id=leave_id,
            faculty_id=faculty_id,
            start_date=s_date,
            end_date=e_date,
            leave_type=leave_type,
            reason=reason,
            status="approved",
            substitutions=substitutions,
        )
        self.leaves[leave_id] = leave
        return leave

    def _find_replacement(
        self,
        slot: TimetableSlot,
        leave_date: date,
        absent_faculty_id: str,
        candidate_faculty_ids: Sequence[str],
        faculty_expertise: Dict[str, Sequence[str]],
        faculty_load: Dict[str, float],
    ) -> Optional[str]:
        busy_at_slot = {
            sl.faculty_id
            for sl in self.slots.values()
            if sl.weekday == slot.weekday and sl.period == slot.period
        }
        on_leave = {
            lv.faculty_id
            for lv in self.leaves.values()
            if lv.status == "approved" and lv.start_date <= leave_date <= lv.end_date
        }
        eligible: List[Tuple[int, float, str]] = []
        for fid in candidate_faculty_ids:
            if fid == absent_faculty_id or fid in busy_at_slot or fid in on_leave:
                continue
            avail = self.faculty_availability.get(fid)
            if avail is not None and (slot.weekday, slot.period) not in avail:
                continue
            knows_course = 0 if slot.course_code in faculty_expertise.get(fid, []) else 1
            load = float(faculty_load.get(fid, 0.0))
            eligible.append((knows_course, load, fid))
        if not eligible:
            return None
        eligible.sort()
        return eligible[0][2]

    def effective_schedule_for_date(self, target_date: date | str) -> List[Dict[str, Any]]:
        """Return class schedule for a specific date with active leave substitutions applied."""
        d = parse_date(target_date)
        sub_map: Dict[str, Optional[str]] = {}
        for lv in self.leaves.values():
            if lv.status == "approved" and lv.start_date <= d <= lv.end_date:
                for sub in lv.substitutions:
                    if sub["date"] == d.isoformat():
                        sub_map[sub["slot_id"]] = sub["substitute_faculty_id"]

        rows: List[Dict[str, Any]] = []
        for sl in sorted(self.slots.values(), key=lambda s: (s.period, s.section)):
            if sl.weekday != d.weekday():
                continue
            sub_fid = sub_map.get(sl.slot_id)
            rows.append(
                {
                    **sl.to_dict(),
                    "date": d.isoformat(),
                    "effective_faculty_id": sub_fid if sl.slot_id in sub_map else sl.faculty_id,
                    "is_substituted": sl.slot_id in sub_map and sub_fid is not None,
                    "cancelled_no_substitute": sl.slot_id in sub_map and sub_fid is None,
                }
            )
        return rows

    def to_dict(self) -> Dict[str, Any]:
        return {
            "rooms": {rid: r.to_dict() for rid, r in self.rooms.items()},
            "slots": {sid: s.to_dict() for sid, s in self.slots.items()},
            "faculty_availability": {
                fid: [list(pair) for pair in sorted(pairs)]
                for fid, pairs in self.faculty_availability.items()
            },
            "leaves": {lid: l.to_dict() for lid, l in self.leaves.items()},
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "TimetableManager":
        mgr = cls()
        for rid, rdata in data.get("rooms", {}).items():
            mgr.rooms[rid] = Room.from_dict(rdata)
        for sid, sdata in data.get("slots", {}).items():
            mgr.slots[sid] = TimetableSlot.from_dict(sdata)
        for fid, pairs in data.get("faculty_availability", {}).items():
            mgr.faculty_availability[fid] = {(int(w), int(p)) for w, p in pairs}
        for lid, ldata in data.get("leaves", {}).items():
            mgr.leaves[lid] = FacultyLeaveRequest.from_dict(ldata)
        return mgr
