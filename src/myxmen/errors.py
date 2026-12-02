"""Structured domain and HTTP error types for MYXMEN."""

from __future__ import annotations

from typing import Any


class MyxmenError(Exception):
    """Base application error carrying an HTTP status code and machine-readable code."""

    status_code: int = 400
    error_code: str = "MYXMEN_ERROR"

    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        error_code: str | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        if status_code is not None:
            self.status_code = status_code
        if error_code is not None:
            self.error_code = error_code
        self.details = details or {}

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "error": {
                "code": self.error_code,
                "message": self.message,
            }
        }
        if self.details:
            payload["error"]["details"] = self.details
        return payload


class ConfigurationError(MyxmenError):
    status_code = 500
    error_code = "CONFIGURATION_ERROR"


class ValidationError(MyxmenError):
    status_code = 422
    error_code = "VALIDATION_ERROR"


class NotFoundError(MyxmenError):
    status_code = 404
    error_code = "NOT_FOUND"


class ConflictError(MyxmenError):
    status_code = 409
    error_code = "CONFLICT"


class AuthorityError(MyxmenError):
    """Raised when a governance, command hierarchy, or owner-authority rule is violated."""

    status_code = 403
    error_code = "AUTHORITY_VIOLATION"


class AuthenticationError(MyxmenError):
    status_code = 401
    error_code = "AUTHENTICATION_REQUIRED"


class GovernanceBlockedError(MyxmenError):
    """Raised when a quality gate, release blocker, or closure rule prevents transition."""

    status_code = 409
    error_code = "GOVERNANCE_BLOCKED"
