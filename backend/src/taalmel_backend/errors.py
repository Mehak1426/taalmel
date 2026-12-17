"""API errors. Every error response has the same shape:

    {"error": {"code": "machine_readable_code", "message": "Human sentence.", "details": {...}}}

Codes are stable (the frontend switches on them); messages may change.
"""
from __future__ import annotations


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str, details: dict | None = None):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
        self.details = details or {}

    def body(self) -> dict:
        err = {"code": self.code, "message": self.message}
        if self.details:
            err["details"] = self.details
        return {"error": err}


def bad_request(code: str, message: str, **details) -> ApiError:
    return ApiError(400, code, message, details)


def not_found(what: str) -> ApiError:
    return ApiError(404, "not_found", f"{what} was not found.")


def unauthorized() -> ApiError:
    # Same message whether the session is missing or the token is wrong, so a
    # guessed session id reveals nothing.
    return ApiError(401, "unauthorized", "Missing or invalid session token.")


def conflict(code: str, message: str, **details) -> ApiError:
    return ApiError(409, code, message, details)
