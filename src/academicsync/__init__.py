"""AcademicSync – Academic Activity Automation."""

from .accreditation import AccreditationManager, AccreditationMetric
from .ai_assistant import AcademicAIAssistant, DraftedReport
from .analytics import PerformanceAnalyticsManager
from .assessment import InternalAssessmentManager
from .attendance import AttendanceManager
from .calendar import AcademicCalendarManager
from .compliance import ComplianceEngine
from .connectors import ConnectorManager
from .dms import DocumentRepository, DocumentVersion, ManagedDocument
from .documentation import DocumentationGenerator
from .engine import AcademicSyncEngine, create_demo_workspace
from .events import EventActivityManager, InstitutionalEvent
from .examination import ExamResultRecord, ExamSchedule, ExaminationManager
from .exceptions import (
    AcademicSyncError,
    AuthorizationError,
    ConflictError,
    NotFoundError,
    ValidationError,
)
from .governance import AcademicRole, GovernanceManager, InstitutionUnit, RetentionPolicy, UserAccount
from .lesson_plan import LessonPlanManager
from .meetings import ActionItem, MeetingManager, MeetingRecord
from .mentoring import MentoringManager, MentoringMeeting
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
from .newsletter import NewsletterGenerator
from .notifications import NotificationMessage, NotificationService
from .outcomes import OutcomeMappingManager
from .placement import InternshipRecord, PlacementApplication, PlacementDrive, PlacementManager
from .policies import (
    AcademicPolicy,
    GradeBand,
    PolicyManager,
    builtin_aicte_obe_policy,
    builtin_vtu_2022_policy,
)
from .portfolio import FacultyPortfolio, FacultyPortfolioManager
from .projects import CourseworkEvaluationManager, CourseworkSubmission, CourseworkTask, RubricCriterion
from .question_bank import QuestionBankManager, QuestionItem, QuestionPaper
from .research import FundedProject, PatentRecord, Publication, ResearchManager
from .storage import SQLiteStore
from .students import StudentInformationManager, StudentProfile
from .templates import ReportTemplateRegistry
from .timetable import FacultyLeaveRequest, Room, TimetableManager, TimetableSlot
from .workload import WorkloadManager

__version__ = "1.0.0"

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
    "PolicyManager",
    "AcademicPolicy",
    "GradeBand",
    "builtin_vtu_2022_policy",
    "builtin_aicte_obe_policy",
    "GovernanceManager",
    "AcademicRole",
    "InstitutionUnit",
    "UserAccount",
    "RetentionPolicy",
    "SQLiteStore",
    "StudentInformationManager",
    "StudentProfile",
    "TimetableManager",
    "TimetableSlot",
    "Room",
    "FacultyLeaveRequest",
    "PerformanceAnalyticsManager",
    "AccreditationManager",
    "AccreditationMetric",
    "QuestionBankManager",
    "QuestionItem",
    "QuestionPaper",
    "ExaminationManager",
    "ExamSchedule",
    "ExamResultRecord",
    "FacultyPortfolioManager",
    "FacultyPortfolio",
    "MentoringManager",
    "MentoringMeeting",
    "EventActivityManager",
    "InstitutionalEvent",
    "NewsletterGenerator",
    "CourseworkEvaluationManager",
    "CourseworkTask",
    "CourseworkSubmission",
    "RubricCriterion",
    "PlacementManager",
    "PlacementDrive",
    "PlacementApplication",
    "InternshipRecord",
    "ResearchManager",
    "Publication",
    "FundedProject",
    "PatentRecord",
    "ComplianceEngine",
    "NotificationService",
    "NotificationMessage",
    "DocumentRepository",
    "ManagedDocument",
    "DocumentVersion",
    "MeetingManager",
    "MeetingRecord",
    "ActionItem",
    "AcademicAIAssistant",
    "DraftedReport",
    "ConnectorManager",
    "ReportTemplateRegistry",
    "AcademicSyncError",
    "ValidationError",
    "NotFoundError",
    "ConflictError",
    "AuthorizationError",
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
