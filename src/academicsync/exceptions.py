"""Custom exceptions for AcademicSync."""


class AcademicSyncError(Exception):
    """Base exception for all AcademicSync errors."""


class ValidationError(AcademicSyncError):
    """Raised when input data fails domain validation."""


class NotFoundError(AcademicSyncError):
    """Raised when a requested entity does not exist."""


class ConflictError(AcademicSyncError):
    """Raised when an operation conflicts with existing state."""


class AuthorizationError(AcademicSyncError):
    """Raised when a user lacks RBAC permissions for an operation."""

