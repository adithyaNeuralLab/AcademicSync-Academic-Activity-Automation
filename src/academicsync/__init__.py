"""AcademicSync – Academic Activity Automation."""

from .assessment import InternalAssessmentManager
from .attendance import AttendanceManager
from .calendar import AcademicCalendarManager
from .documentation import DocumentationGenerator
from .engine import AcademicSyncEngine, create_demo_workspace
from .exceptions import AcademicSyncError, ConflictError, NotFoundError, ValidationError
from .lesson_plan import LessonPlanManager
from .models import (
    AcademicDuty,
    AcademicTerm,
    ActivityCategory,
    ActivityLogEntry,
    AssessmentComponent,
    AssessmentScore,
    AttendanceSession,
    AttendanceStatus,
    BloomLevel,
    CalendarEvent,
    Course,
    CourseOutcome,
    EventType,
    Faculty,
    InstitutionInfo,
    LessonStatus,
    LessonTopic,
    ProgramOutcome,
    Student,
    TeachingAllocation,
)
from .outcomes import OutcomeMappingManager
from .workload import WorkloadManager

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "AcademicSyncEngine",
    "create_demo_workspace",
    "AcademicCalendarManager",
    "LessonPlanManager",
    "OutcomeMappingManager",
    "AttendanceManager",
    "InternalAssessmentManager",
    "WorkloadManager",
    "DocumentationGenerator",
    "AcademicSyncError",
    "ValidationError",
    "NotFoundError",
    "ConflictError",
    "AcademicDuty",
    "AcademicTerm",
    "ActivityCategory",
    "ActivityLogEntry",
    "AssessmentComponent",
    "AssessmentScore",
    "AttendanceSession",
    "AttendanceStatus",
    "BloomLevel",
    "CalendarEvent",
    "Course",
    "CourseOutcome",
    "EventType",
    "Faculty",
    "InstitutionInfo",
    "LessonStatus",
    "LessonTopic",
    "ProgramOutcome",
    "Student",
    "TeachingAllocation",
]
