"""Input validation routines for projects, tasks, dependencies, and milestones."""

from __future__ import annotations

import re
from datetime import date
from urllib.parse import urlparse

from models.dependency import VALID_DEPENDENCY_TYPES
from models.milestone import VALID_MILESTONE_STATUSES
from models.project import VALID_PROJECT_STATUSES
from models.task import VALID_TASK_PRIORITIES, VALID_TASK_STATUSES
from utils.date_helpers import parse_iso_date

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def validate_email(email: str | None) -> bool:
    """Return True if email matches standard email syntax."""
    if not email:
        return False
    return bool(EMAIL_REGEX.match(email.strip()))


def validate_project_input(
    name: str | None,
    start_date_raw: str | date | None,
    deadline_raw: str | date | None,
    status: str = "active",
) -> tuple[list[str], dict]:
    """Validate project creation/edit input and return (errors, parsed_fields)."""
    errors: list[str] = []
    clean_name = (name or "").strip()
    if len(clean_name) < 2:
        errors.append("Project name must be at least 2 characters.")

    start_dt = parse_iso_date(start_date_raw)
    deadline_dt = parse_iso_date(deadline_raw)
    if not start_dt:
        errors.append("Please provide a valid project start date.")
    if not deadline_dt:
        errors.append("Please provide a valid project deadline.")
    if start_dt and deadline_dt and deadline_dt < start_dt:
        errors.append("Project deadline cannot be earlier than its start date.")

    clean_status = (status or "active").strip().lower()
    if clean_status not in VALID_PROJECT_STATUSES:
        errors.append(f"Unsupported project status: {clean_status}.")

    return errors, {
        "name": clean_name,
        "start_date": start_dt,
        "deadline": deadline_dt,
        "status": clean_status,
    }


def validate_task_input(
    title: str | None,
    start_date_raw: str | date | None,
    due_date_raw: str | date | None,
    duration_raw: str | int | None,
    status: str = "waiting",
    priority: str = "medium",
) -> tuple[list[str], dict]:
    """Validate task payload and return (errors, normalized_fields)."""
    errors: list[str] = []
    clean_title = (title or "").strip()
    if len(clean_title) < 2:
        errors.append("Task title must be at least 2 characters.")

    start_dt = parse_iso_date(start_date_raw)
    due_dt = parse_iso_date(due_date_raw)
    if not start_dt:
        errors.append("Please provide a valid task start date.")
    if not due_dt:
        errors.append("Please provide a valid task due date.")
    if start_dt and due_dt and due_dt < start_dt:
        errors.append("Task due date cannot precede its start date.")

    try:
        duration = int(duration_raw) if duration_raw not in (None, "") else 3
    except (TypeError, ValueError):
        duration = 0
        errors.append("Duration must be a whole number of days.")
    if duration < 1 or duration > 365:
        errors.append("Task duration must be between 1 and 365 days.")

    clean_status = (status or "waiting").strip().lower()
    if clean_status not in VALID_TASK_STATUSES:
        errors.append(f"Invalid task status: {clean_status}.")

    clean_priority = (priority or "medium").strip().lower()
    if clean_priority not in VALID_TASK_PRIORITIES:
        errors.append(f"Invalid task priority: {clean_priority}.")

    return errors, {
        "title": clean_title,
        "start_date": start_dt,
        "due_date": due_dt,
        "duration": duration,
        "status": clean_status,
        "priority": clean_priority,
    }


def validate_dependency_input(
    predecessor_id: int | None,
    successor_id: int | None,
    dependency_type: str = "FS",
    lag_days_raw: str | int | None = 0,
) -> tuple[list[str], dict]:
    """Validate basic structural rules for a task dependency."""
    errors: list[str] = []
    if not predecessor_id or not successor_id:
        errors.append("Select both a prerequisite task and a dependent task.")
    elif predecessor_id == successor_id:
        errors.append("A task cannot depend on itself.")

    clean_type = (dependency_type or "FS").strip().upper()
    if clean_type not in VALID_DEPENDENCY_TYPES:
        errors.append(f"Dependency type '{clean_type}' is not supported.")

    try:
        lag_days = int(lag_days_raw) if lag_days_raw not in (None, "") else 0
    except (TypeError, ValueError):
        lag_days = 0
        errors.append("Lag days must be an integer.")
    if lag_days < -30 or lag_days > 180:
        errors.append("Lag days must stay between -30 and 180.")

    return errors, {
        "predecessor_task_id": predecessor_id,
        "successor_task_id": successor_id,
        "dependency_type": clean_type,
        "lag_days": lag_days,
    }


def validate_milestone_input(
    title: str | None,
    target_date_raw: str | date | None,
    status: str = "pending",
) -> tuple[list[str], dict]:
    """Validate milestone creation/editing fields."""
    errors: list[str] = []
    clean_title = (title or "").strip()
    if len(clean_title) < 2:
        errors.append("Milestone title must be at least 2 characters.")

    target_dt = parse_iso_date(target_date_raw)
    if not target_dt:
        errors.append("Please provide a valid target date for the milestone.")

    clean_status = (status or "pending").strip().lower()
    if clean_status not in VALID_MILESTONE_STATUSES:
        errors.append(f"Unsupported milestone status: {clean_status}.")

    return errors, {
        "title": clean_title,
        "target_date": target_dt,
        "status": clean_status,
    }



def is_safe_redirect_url(target: str | None) -> bool:
    """Allow only single-slash relative in-app paths without scheme or backslash tricks."""
    if not target or not isinstance(target, str):
        return False
    stripped = target.strip()
    if not stripped.startswith("/") or stripped.startswith("//") or "\\" in stripped:
        return False
    parsed = urlparse(stripped)
    return parsed.scheme == "" and parsed.netloc == ""



def validate_lag_window(lag_days: int) -> bool:
    """Return True when lag_days sits within the supported [-30, 180] range."""
    try:
        num = int(lag_days)
    except (TypeError, ValueError):
        return False
    return -30 <= num <= 180



def is_valid_project_code(code: str | None) -> bool:
    """Verify project codes contain 2 to 12 uppercase alphanumeric characters."""
    clean = (code or "").strip()
    return bool(re.match(r"^[A-Z0-9]{2,12}$", clean))
