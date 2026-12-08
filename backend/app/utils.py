"""Small shared helpers: UTC clock, JSON response helpers, API errors."""
from datetime import datetime, timezone

from flask import jsonify

_clock = None  # tests may replace this to simulate the passage of time


def set_clock(fn):
    """Install a custom clock (tests only). Pass None to restore the real clock."""
    global _clock
    _clock = fn


def utcnow() -> datetime:
    """Naive UTC datetime. All timestamps in the database are naive UTC."""
    if _clock is not None:
        return _clock()
    return datetime.now(timezone.utc).replace(tzinfo=None)


def iso(dt: datetime | None) -> str | None:
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ") if dt else None


class ApiError(Exception):
    """Raised anywhere in the request cycle; rendered as a uniform JSON error."""

    def __init__(self, status: int, code: str, message: str, details=None):
        super().__init__(message)
        self.status, self.code, self.message, self.details = status, code, message, details


def ok(data=None, status: int = 200):
    return jsonify({"data": data}), status


def error_response(status: int, code: str, message: str, details=None):
    body = {"error": {"code": code, "message": message}}
    if details:
        body["error"]["details"] = details
    return jsonify(body), status
