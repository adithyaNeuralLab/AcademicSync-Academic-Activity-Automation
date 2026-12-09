"""Core domain models and enumerations for AcademicSync."""

from __future__ import annotations

from dataclasses import dataclass, field, asdict
from datetime import date, datetime
from enum import Enum
from typing import Any, Dict, List, Optional


class EventType(str, Enum):
    """Types of academic calendar events."""

    INSTRUCTION = "instruction"
    HOLIDAY = "holiday"
    EXAM = "exam"
    INTERNAL_ASSESSMENT = "internal_assessment"
    SEMINAR = "seminar"
    WORKSHOP = "workshop"
    DEADLINE = "deadline"
    BREAK = "break"
    OTHER = "other"


class LessonStatus(str, Enum):
    """Delivery status of a planned lesson topic."""

    PLANNED = "planned"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    DELAYED = "delayed"
    RESCHEDULED = "rescheduled"
    SKIPPED = "skipped"


class BloomLevel(str, Enum):
    """Revised Bloom's taxonomy cognitive levels."""

    REMEMBER = "K1-Remember"
    UNDERSTAND = "K2-Understand"
    APPLY = "K3-Apply"
    ANALYZE = "K4-Analyze"
    EVALUATE = "K5-Evaluate"
    CREATE = "K6-Create"


class AttendanceStatus(str, Enum):
    """Student attendance status for a class session."""

    PRESENT = "present"
    ABSENT = "absent"
    LATE = "late"
    EXCUSED = "excused"

    @property
    def counts_as_present(self) -> bool:
        """Whether this status counts toward attended sessions."""
        return self in {AttendanceStatus.PRESENT, AttendanceStatus.LATE, AttendanceStatus.EXCUSED}


class ActivityCategory(str, Enum):
    """Category for institutional academic activity logs."""

    CALENDAR = "calendar"
    LESSON_PLAN = "lesson_plan"
    OUTCOMES = "outcomes"
    ATTENDANCE = "attendance"
    ASSESSMENT = "assessment"
    WORKLOAD = "workload"
    DOCUMENTATION = "documentation"
    EVENT = "event"


def parse_date(value: date | str) -> date:
    """Parse an ISO YYYY-MM-DD string or return a date instance."""
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        try:
            return date.fromisoformat(value.strip())
        except ValueError as exc:
            raise ValueError(f"Invalid ISO date '{value}'; expected YYYY-MM-DD.") from exc
    raise TypeError(f"Expected date or ISO string, got {type(value).__name__}.")


def parse_timestamp(value: datetime | str) -> datetime:
    """Parse an ISO timestamp string or return a datetime instance."""
    if isinstance(value, datetime):
        return value
    if isinstance(value, str):
        return datetime.fromisoformat(value.strip())
    raise TypeError(f"Expected datetime or ISO string, got {type(value).__name__}.")


@dataclass
class InstitutionInfo:
    """Institution and semester metadata."""

    name: str
    department: str
    academic_year: str
    semester: str
    program: str = ""
    head_of_department: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "InstitutionInfo":
        return cls(**data)


@dataclass
class Course:
    """Course metadata."""

    code: str
    title: str
    credits: float
    semester: str
    department: str = ""
    lecture_hours_per_week: float = 3.0
    tutorial_hours_per_week: float = 0.0
    practical_hours_per_week: float = 0.0
    faculty_id: Optional[str] = None
    max_internal_marks: float = 40.0

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Course":
        return cls(**data)


@dataclass
class Student:
    """Student record."""

    student_id: str
    name: str
    program: str = ""
    semester: str = ""
    section: str = "A"
    email: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Student":
        return cls(**data)


@dataclass
class Faculty:
    """Faculty profile and weekly workload norm."""

    faculty_id: str
    name: str
    designation: str
    department: str
    max_weekly_hours: float = 16.0
    min_weekly_hours: float = 8.0
    email: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Faculty":
        return cls(**data)


@dataclass
class CalendarEvent:
    """Academic calendar event or holiday."""

    event_id: str
    title: str
    start_date: date
    end_date: date
    event_type: EventType = EventType.OTHER
    description: str = ""
    course_code: Optional[str] = None
    is_non_instructional: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "event_id": self.event_id,
            "title": self.title,
            "start_date": self.start_date.isoformat(),
            "end_date": self.end_date.isoformat(),
            "event_type": self.event_type.value,
            "description": self.description,
            "course_code": self.course_code,
            "is_non_instructional": self.is_non_instructional,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "CalendarEvent":
        return cls(
            event_id=data["event_id"],
            title=data["title"],
            start_date=parse_date(data["start_date"]),
            end_date=parse_date(data["end_date"]),
            event_type=EventType(data.get("event_type", EventType.OTHER.value)),
            description=data.get("description", ""),
            course_code=data.get("course_code"),
            is_non_instructional=bool(data.get("is_non_instructional", False)),
        )


@dataclass
class AcademicTerm:
    """Academic term/semester configuration."""

    term_id: str
    name: str
    start_date: date
    end_date: date
    working_weekdays: List[int] = field(default_factory=lambda: [0, 1, 2, 3, 4])

    def to_dict(self) -> Dict[str, Any]:
        return {
            "term_id": self.term_id,
            "name": self.name,
            "start_date": self.start_date.isoformat(),
            "end_date": self.end_date.isoformat(),
            "working_weekdays": list(self.working_weekdays),
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "AcademicTerm":
        return cls(
            term_id=data["term_id"],
            name=data["name"],
            start_date=parse_date(data["start_date"]),
            end_date=parse_date(data["end_date"]),
            working_weekdays=list(data.get("working_weekdays", [0, 1, 2, 3, 4])),
        )


@dataclass
class LessonTopic:
    """A planned lesson unit/topic and its actual delivery tracking."""

    topic_id: str
    course_code: str
    unit_number: int
    unit_title: str
    topic_title: str
    planned_date: date
    planned_hours: float = 1.0
    course_outcomes: List[str] = field(default_factory=list)
    pedagogy: str = "Lecture"
    status: LessonStatus = LessonStatus.PLANNED
    actual_date: Optional[date] = None
    actual_hours: float = 0.0
    remarks: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "topic_id": self.topic_id,
            "course_code": self.course_code,
            "unit_number": self.unit_number,
            "unit_title": self.unit_title,
            "topic_title": self.topic_title,
            "planned_date": self.planned_date.isoformat(),
            "planned_hours": self.planned_hours,
            "course_outcomes": list(self.course_outcomes),
            "pedagogy": self.pedagogy,
            "status": self.status.value,
            "actual_date": self.actual_date.isoformat() if self.actual_date else None,
            "actual_hours": self.actual_hours,
            "remarks": self.remarks,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "LessonTopic":
        return cls(
            topic_id=data["topic_id"],
            course_code=data["course_code"],
            unit_number=int(data["unit_number"]),
            unit_title=data["unit_title"],
            topic_title=data["topic_title"],
            planned_date=parse_date(data["planned_date"]),
            planned_hours=float(data.get("planned_hours", 1.0)),
            course_outcomes=list(data.get("course_outcomes", [])),
            pedagogy=data.get("pedagogy", "Lecture"),
            status=LessonStatus(data.get("status", LessonStatus.PLANNED.value)),
            actual_date=parse_date(data["actual_date"]) if data.get("actual_date") else None,
            actual_hours=float(data.get("actual_hours", 0.0)),
            remarks=data.get("remarks", ""),
        )


@dataclass
class CourseOutcome:
    """Course Outcome (CO) definition."""

    course_code: str
    co_code: str
    description: str
    bloom_level: BloomLevel = BloomLevel.UNDERSTAND
    target_percentage: float = 60.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "course_code": self.course_code,
            "co_code": self.co_code,
            "description": self.description,
            "bloom_level": self.bloom_level.value,
            "target_percentage": self.target_percentage,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "CourseOutcome":
        return cls(
            course_code=data["course_code"],
            co_code=data["co_code"],
            description=data["description"],
            bloom_level=BloomLevel(data.get("bloom_level", BloomLevel.UNDERSTAND.value)),
            target_percentage=float(data.get("target_percentage", 60.0)),
        )


@dataclass
class ProgramOutcome:
    """Program Outcome (PO) or Program Specific Outcome (PSO)."""

    po_code: str
    title: str
    description: str
    is_pso: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ProgramOutcome":
        return cls(**data)


@dataclass
class AttendanceSession:
    """Class session and per-student attendance map."""

    session_id: str
    course_code: str
    session_date: date
    topic: str = ""
    hours: float = 1.0
    records: Dict[str, AttendanceStatus] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "session_id": self.session_id,
            "course_code": self.course_code,
            "session_date": self.session_date.isoformat(),
            "topic": self.topic,
            "hours": self.hours,
            "records": {sid: st.value for sid, st in self.records.items()},
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "AttendanceSession":
        return cls(
            session_id=data["session_id"],
            course_code=data["course_code"],
            session_date=parse_date(data["session_date"]),
            topic=data.get("topic", ""),
            hours=float(data.get("hours", 1.0)),
            records={sid: AttendanceStatus(val) for sid, val in data.get("records", {}).items()},
        )


@dataclass
class AssessmentComponent:
    """Internal assessment component (e.g., CIA-1, Quiz, Lab, Assignment)."""

    component_id: str
    course_code: str
    name: str
    max_marks: float
    weightage: float
    conducted_date: Optional[date] = None
    co_weights: Dict[str, float] = field(default_factory=dict)
    group: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "component_id": self.component_id,
            "course_code": self.course_code,
            "name": self.name,
            "max_marks": self.max_marks,
            "weightage": self.weightage,
            "conducted_date": self.conducted_date.isoformat() if self.conducted_date else None,
            "co_weights": dict(self.co_weights),
            "group": self.group,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "AssessmentComponent":
        return cls(
            component_id=data["component_id"],
            course_code=data["course_code"],
            name=data["name"],
            max_marks=float(data["max_marks"]),
            weightage=float(data["weightage"]),
            conducted_date=parse_date(data["conducted_date"]) if data.get("conducted_date") else None,
            co_weights={k: float(v) for k, v in data.get("co_weights", {}).items()},
            group=data.get("group"),
        )


@dataclass
class AssessmentScore:
    """Student score for an internal assessment component."""

    course_code: str
    component_id: str
    student_id: str
    marks_obtained: float
    is_absent: bool = False
    remarks: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "AssessmentScore":
        return cls(**data)


@dataclass
class TeachingAllocation:
    """Course teaching workload allocation for a faculty member."""

    allocation_id: str
    faculty_id: str
    course_code: str
    semester: str
    lecture_hours: float = 0.0
    tutorial_hours: float = 0.0
    practical_hours: float = 0.0
    lab_batches: int = 1
    section: str = "A"

    @property
    def total_weekly_hours(self) -> float:
        return round(self.lecture_hours + self.tutorial_hours + (self.practical_hours * self.lab_batches), 2)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "TeachingAllocation":
        return cls(**data)


@dataclass
class AcademicDuty:
    """Non-teaching academic or administrative duty assigned to faculty."""

    duty_id: str
    faculty_id: str
    title: str
    category: str
    weekly_hours: float
    semester: str
    description: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "AcademicDuty":
        return cls(**data)


@dataclass
class ActivityLogEntry:
    """Audit trail record of academic activities and automation events."""

    entry_id: str
    timestamp: datetime
    category: ActivityCategory
    title: str
    details: str
    actor: str = "system"
    course_code: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "entry_id": self.entry_id,
            "timestamp": self.timestamp.isoformat(),
            "category": self.category.value,
            "title": self.title,
            "details": self.details,
            "actor": self.actor,
            "course_code": self.course_code,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ActivityLogEntry":
        return cls(
            entry_id=data["entry_id"],
            timestamp=parse_timestamp(data["timestamp"]),
            category=ActivityCategory(data["category"]),
            title=data["title"],
            details=data["details"],
            actor=data.get("actor", "system"),
            course_code=data.get("course_code"),
        )
