"""Lesson-plan planning, delivery tracking, variance analysis, and auto-rescheduling."""

from __future__ import annotations

from datetime import date
from typing import Any, Dict, List, Optional, Sequence

from .calendar import AcademicCalendarManager
from .exceptions import ConflictError, NotFoundError, ValidationError
from .models import LessonStatus, LessonTopic, parse_date


class LessonPlanManager:
    """Manages syllabus lesson plans, delivery logs, and schedule alignment."""

    def __init__(self) -> None:
        self.topics: Dict[str, LessonTopic] = {}

    def add_topic(
        self,
        topic_id: str,
        course_code: str,
        unit_number: int,
        unit_title: str,
        topic_title: str,
        planned_date: date | str,
        planned_hours: float = 1.0,
        course_outcomes: Optional[Sequence[str]] = None,
        pedagogy: str = "Lecture",
    ) -> LessonTopic:
        """Add a planned topic to a course's lesson plan."""
        if topic_id in self.topics:
            raise ConflictError(f"Lesson topic '{topic_id}' already exists.")
        if unit_number <= 0:
            raise ValidationError("unit_number must be positive.")
        if planned_hours <= 0:
            raise ValidationError("planned_hours must be positive.")
        topic = LessonTopic(
            topic_id=topic_id,
            course_code=course_code,
            unit_number=unit_number,
            unit_title=unit_title,
            topic_title=topic_title,
            planned_date=parse_date(planned_date),
            planned_hours=float(planned_hours),
            course_outcomes=list(course_outcomes or []),
            pedagogy=pedagogy,
        )
        self.topics[topic_id] = topic
        return topic

    def get_topic(self, topic_id: str) -> LessonTopic:
        if topic_id not in self.topics:
            raise NotFoundError(f"Lesson topic '{topic_id}' not found.")
        return self.topics[topic_id]

    def list_topics(
        self,
        course_code: Optional[str] = None,
        status: Optional[LessonStatus | str] = None,
        unit_number: Optional[int] = None,
    ) -> List[LessonTopic]:
        """Return lesson topics filtered by course, status, or unit."""
        st = (
            status
            if (status is None or isinstance(status, LessonStatus))
            else LessonStatus(status)
        )
        result = []
        for topic in self.topics.values():
            if course_code and topic.course_code != course_code:
                continue
            if st and topic.status != st:
                continue
            if unit_number is not None and topic.unit_number != unit_number:
                continue
            result.append(topic)
        result.sort(key=lambda t: (t.course_code, t.unit_number, t.planned_date, t.topic_id))
        return result

    def record_delivery(
        self,
        topic_id: str,
        actual_date: date | str,
        actual_hours: Optional[float] = None,
        status: Optional[LessonStatus | str] = None,
        remarks: str = "",
    ) -> LessonTopic:
        """Record actual delivery for a planned topic."""
        topic = self.get_topic(topic_id)
        delivered_on = parse_date(actual_date)
        hours = float(actual_hours) if actual_hours is not None else topic.planned_hours
        if hours < 0:
            raise ValidationError("actual_hours cannot be negative.")
        if status is not None:
            new_status = status if isinstance(status, LessonStatus) else LessonStatus(status)
        else:
            new_status = LessonStatus.COMPLETED

        topic.actual_date = delivered_on
        topic.actual_hours = hours
        topic.status = new_status
        if remarks:
            topic.remarks = remarks
        return topic

    def auto_schedule_topics(
        self,
        course_code: str,
        calendar: AcademicCalendarManager,
        term_id: str,
        weekday_slots: Sequence[int] | Dict[int, float],
        start_date: Optional[date | str] = None,
        only_pending: bool = True,
    ) -> List[LessonTopic]:
        """Automatically assign planned dates to topics using calendar working days."""
        topics = self.list_topics(course_code=course_code)
        target_topics = [
            t
            for t in topics
            if (not only_pending or t.status in {LessonStatus.PLANNED, LessonStatus.DELAYED, LessonStatus.RESCHEDULED})
        ]
        if not target_topics:
            return []
        schedule = calendar.generate_class_schedule(
            term_id=term_id,
            weekday_slots=weekday_slots,
            start_date=start_date,
        )
        if not schedule:
            raise ValidationError("No available instructional sessions found in the calendar.")

        slot_idx = 0
        for topic in target_topics:
            if slot_idx >= len(schedule):
                break
            topic.planned_date = schedule[slot_idx]["date"]
            if topic.status == LessonStatus.DELAYED:
                topic.status = LessonStatus.RESCHEDULED
            slot_idx += 1
        return target_topics

    def detect_delays(
        self,
        course_code: Optional[str] = None,
        as_of: Optional[date | str] = None,
        mark_delayed: bool = False,
    ) -> List[Dict[str, Any]]:
        """Identify overdue or late-delivered topics."""
        ref_date = parse_date(as_of) if as_of is not None else date.today()
        delayed: List[Dict[str, Any]] = []
        for topic in self.list_topics(course_code=course_code):
            if topic.status == LessonStatus.COMPLETED and topic.actual_date and topic.actual_date > topic.planned_date:
                lag = (topic.actual_date - topic.planned_date).days
                delayed.append(
                    {
                        "topic_id": topic.topic_id,
                        "course_code": topic.course_code,
                        "topic_title": topic.topic_title,
                        "planned_date": topic.planned_date.isoformat(),
                        "actual_date": topic.actual_date.isoformat(),
                        "delay_days": lag,
                        "state": "delivered_late",
                    }
                )
            elif topic.status in {LessonStatus.PLANNED, LessonStatus.IN_PROGRESS, LessonStatus.DELAYED, LessonStatus.RESCHEDULED} and topic.planned_date < ref_date:
                lag = (ref_date - topic.planned_date).days
                if mark_delayed and topic.status == LessonStatus.PLANNED:
                    topic.status = LessonStatus.DELAYED
                delayed.append(
                    {
                        "topic_id": topic.topic_id,
                        "course_code": topic.course_code,
                        "topic_title": topic.topic_title,
                        "planned_date": topic.planned_date.isoformat(),
                        "actual_date": None,
                        "delay_days": lag,
                        "state": "overdue",
                    }
                )
        return delayed

    def course_progress(self, course_code: str, as_of: Optional[date | str] = None) -> Dict[str, Any]:
        """Compute syllabus completion, hours variance, and unit breakdown for a course."""
        topics = self.list_topics(course_code=course_code)
        total_topics = len(topics)
        completed = [t for t in topics if t.status == LessonStatus.COMPLETED]
        in_progress = [t for t in topics if t.status == LessonStatus.IN_PROGRESS]
        planned_hours = sum(t.planned_hours for t in topics)
        actual_hours = sum(t.actual_hours for t in topics)

        units: Dict[int, Dict[str, Any]] = {}
        for t in topics:
            u = units.setdefault(
                t.unit_number,
                {
                    "unit_number": t.unit_number,
                    "unit_title": t.unit_title,
                    "total_topics": 0,
                    "completed_topics": 0,
                    "planned_hours": 0.0,
                    "actual_hours": 0.0,
                },
            )
            u["total_topics"] += 1
            if t.status == LessonStatus.COMPLETED:
                u["completed_topics"] += 1
            u["planned_hours"] = round(u["planned_hours"] + t.planned_hours, 2)
            u["actual_hours"] = round(u["actual_hours"] + t.actual_hours, 2)

        for u in units.values():
            u["completion_pct"] = round((u["completed_topics"] / u["total_topics"]) * 100, 2) if u["total_topics"] else 0.0

        delays = self.detect_delays(course_code=course_code, as_of=as_of, mark_delayed=False)
        completion_pct = round((len(completed) / total_topics) * 100, 2) if total_topics else 0.0
        return {
            "course_code": course_code,
            "total_topics": total_topics,
            "completed_topics": len(completed),
            "in_progress_topics": len(in_progress),
            "pending_topics": total_topics - len(completed) - len(in_progress),
            "completion_percentage": completion_pct,
            "planned_hours": round(planned_hours, 2),
            "actual_hours": round(actual_hours, 2),
            "hours_variance": round(actual_hours - planned_hours, 2),
            "delayed_count": len(delays),
            "delays": delays,
            "units": [units[k] for k in sorted(units)],
        }

    def generate_automated_lesson_plan(
        self,
        course_code: str,
        syllabus_topics: Sequence[Dict[str, Any]],
        calendar: AcademicCalendarManager,
        term_id: str,
        weekday_slots: Sequence[int] | Dict[int, float],
        unavailable_dates: Optional[Sequence[date | str]] = None,
        target_completion_date: Optional[date | str] = None,
        start_date: Optional[date | str] = None,
    ) -> List[LessonTopic]:
        """Distribute syllabus topics across available teaching hours skipping holidays, exams, and leave dates.

        Each item in `syllabus_topics`:
          {"topic_id" (opt), "unit_number", "unit_title", "topic_title", "hours" (opt), "course_outcomes" (opt), "pedagogy" (opt)}
        """
        if not syllabus_topics:
            raise ValidationError("syllabus_topics cannot be empty.")
        blocked = {parse_date(d) for d in (unavailable_dates or [])}
        schedule = calendar.generate_class_schedule(
            term_id=term_id,
            weekday_slots=weekday_slots,
            start_date=start_date,
            end_date=target_completion_date,
        )
        available = [s for s in schedule if s["date"] not in blocked]
        if not available:
            raise ValidationError("No available teaching slots found before target completion date.")

        created: List[LessonTopic] = []
        slot_idx = 0
        remaining_slot_hours = available[0]["hours"]
        for idx, item in enumerate(syllabus_topics, start=1):
            needed = float(item.get("hours", 1.0))
            if slot_idx >= len(available):
                raise ValidationError(
                    f"Insufficient available teaching hours to fit all {len(syllabus_topics)} syllabus topics."
                )
            assigned_date = available[slot_idx]["date"]
            remaining_slot_hours -= needed
            while remaining_slot_hours <= 1e-6 and slot_idx + 1 < len(available):
                slot_idx += 1
                remaining_slot_hours += available[slot_idx]["hours"]
            if remaining_slot_hours <= 1e-6:
                slot_idx += 1
                if slot_idx < len(available):
                    remaining_slot_hours = available[slot_idx]["hours"]

            tid = item.get("topic_id") or f"{course_code}-AUTO-{idx:02d}"
            topic = self.add_topic(
                topic_id=tid,
                course_code=course_code,
                unit_number=int(item["unit_number"]),
                unit_title=item["unit_title"],
                topic_title=item["topic_title"],
                planned_date=assigned_date,
                planned_hours=needed,
                course_outcomes=item.get("course_outcomes", []),
                pedagogy=item.get("pedagogy", "Lecture"),
            )
            created.append(topic)
        return created

    def to_dict(self) -> Dict[str, Any]:
        return {"topics": {tid: t.to_dict() for tid, t in self.topics.items()}}

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "LessonPlanManager":
        mgr = cls()
        for tid, tdata in data.get("topics", {}).items():
            mgr.topics[tid] = LessonTopic.from_dict(tdata)
        return mgr
