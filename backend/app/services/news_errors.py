class NewsDomainError(Exception):
    """Base exception for news-domain business errors."""


class ResourceNotFoundError(NewsDomainError):
    """Raised when a requested domain resource does not exist."""


class ResourceConflictError(NewsDomainError):
    """Raised when a resource conflicts with existing data."""


class InvalidNewsOperationError(NewsDomainError):
    """Raised when a domain operation violates business rules."""
