"""Date parsing, arithmetic, and human-friendly schedule formatting utilities."""

from __future__ import annotations

from datetime import date, datetime, timedelta


def parse_iso_date(value: str | date | None, default: date | None = None) -> date | None:
    """Parse an HTML date input string (YYYY-MM-DD) into a Python date."""
    if value is None:
        return default
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    cleaned = str(value).strip()
    if not cleaned:
        return default
    try:
        return date.fromisoformat(cleaned)
    except ValueError:
        return default


def add_days(base_date: date, days: int) -> date:
    """Return a new date offset by the given integer number of days."""
    return base_date + timedelta(days=int(days))


def days_between(start: date | None, end: date | None) -> int:
    """Return signed day count (end - start)."""
    if not start or not end:
        return 0
    return (end - start).days


def format_date_human(value: date | datetime | None) -> str:
    """Format a date in crisp human-readable style (e.g., Dec 14, 2026)."""
    if not value:
        return "—"
    if isinstance(value, datetime):
        value = value.date()
    return value.strftime("%b %d, %Y").replace(" 0", " ")


def format_relative_due(due_date: date | None, status: str = "waiting") -> str:
    """Return concise human schedule status relative to today."""
    if not due_date:
        return "No target date"
    if status == "completed":
        return "Completed"
    delta = (due_date - date.today()).days
    if delta < 0:
        days_late = abs(delta)
        return f"{days_late}d overdue"
    if delta == 0:
        return "Due today"
    if delta == 1:
        return "Due tomorrow"
    return f"{delta}d remaining"
