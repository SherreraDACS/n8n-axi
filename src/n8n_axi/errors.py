"""Exit codes and structured errors for n8n-axi."""

from __future__ import annotations

from typing import Any, Optional

EXIT_OK = 0
EXIT_USAGE = 2
EXIT_NOT_FOUND = 3
EXIT_FORBIDDEN = 4
EXIT_REDACTION = 5
EXIT_LIVE_DISABLED = 10

CODE_USAGE = "usage"
CODE_NOT_FOUND = "not-found"
CODE_FORBIDDEN_PLANE = "forbidden-plane"
CODE_DRIFT = "drift"
CODE_REDACTION_FAILED = "redaction-failed"
CODE_AUTH = "auth"
CODE_LIVE_DISABLED = "live-disabled"


class AxiError(Exception):
    def __init__(
        self,
        code: str,
        message: str,
        exit_code: int,
        result: Any = None,
        warnings: Optional[list[str]] = None,
        retryable: bool = False,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.exit_code = exit_code
        self.result = result
        self.warnings = warnings or []
        self.retryable = retryable

    def as_error(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "message": self.message,
            "retryable": self.retryable,
        }


def usage(message: str, result: Any = None) -> AxiError:
    return AxiError(CODE_USAGE, message, EXIT_USAGE, result=result)


def not_found(message: str, result: Any = None) -> AxiError:
    return AxiError(CODE_NOT_FOUND, message, EXIT_NOT_FOUND, result=result)


def forbidden_plane(message: str, result: Any = None) -> AxiError:
    return AxiError(CODE_FORBIDDEN_PLANE, message, EXIT_FORBIDDEN, result=result)


def live_disabled(message: str, result: Any = None) -> AxiError:
    return AxiError(CODE_LIVE_DISABLED, message, EXIT_LIVE_DISABLED, result=result)


def redaction_failed(message: str, result: Any = None) -> AxiError:
    return AxiError(CODE_REDACTION_FAILED, message, EXIT_REDACTION, result=result)


def auth(message: str, result: Any = None) -> AxiError:
    return AxiError(CODE_AUTH, message, EXIT_USAGE, result=result)
