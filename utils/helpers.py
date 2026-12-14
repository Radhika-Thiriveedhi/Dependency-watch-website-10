"""General formatting, conversion, and display helpers."""

from __future__ import annotations

import re

RISK_RANK_MAP = {
    "low": 1,
    "medium": 2,
    "high": 3,
    "critical": 4,
}


def safe_int(value, default: int | None = None) -> int | None:
    """Safely convert a form or query value to int without raising."""
    if value in (None, ""):
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def risk_level_rank(level: str | None) -> int:
    """Return numeric severity weight for sorting risk levels descending."""
    return RISK_RANK_MAP.get((level or "").lower(), 0)


def status_label(status: str | None) -> str:
    """Format snake_case status strings for UI display."""
    if not status:
        return "Unknown"
    return status.replace("_", " ").title()


def priority_label(priority: str | None) -> str:
    """Format priority value for UI badges."""
    if not priority:
        return "Medium"
    return priority.strip().title()


def generate_project_code(name: str, fallback: str = "PRJ") -> str:
    """Derive a concise 3-4 letter uppercase project code from its name."""
    words = [re.sub(r"[^A-Za-z0-9]", "", w) for w in (name or "").split()]
    words = [w for w in words if w]
    if not words:
        return fallback
    if len(words) == 1:
        return words[0][:4].upper()
    letters = "".join(w[0] for w in words[:4])
    return letters.upper()



def sanitize_csv_cell(value) -> str:
    """Neutralize spreadsheet formula triggers on CSV text cells."""
    if value is None:
        return ""
    text = str(value)
    if text and text[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + text
    return text



def clamp_percentage(value: float | int) -> int:
    """Clamp numeric ratio or percentage strictly into integer [0, 100]."""
    try:
        num = float(value)
    except (TypeError, ValueError):
        return 0
    return max(0, min(100, int(round(num))))


def truncate_text(text: str | None, max_len: int = 80) -> str:
    """Truncate descriptive text cleanly with an ellipsis when exceeding max_len."""
    clean = (text or "").strip()
    if max_len < 4 or len(clean) <= max_len:
        return clean
    return clean[: max_len - 3].rstrip() + "..."



def slugify_identifier(value: str | None, fallback: str = "item") -> str:
    """Normalize text into URL/filename-safe lowercase kebab-case identifiers."""
    cleaned = re.sub(r"[^a-z0-9]+", "-", (value or "").strip().lower()).strip("-")
    return cleaned or fallback



def format_duration_badge(days: int | None) -> str:
    """Format integer durations consistently for badges (e.g. '1 day', '4 days')."""
    try:
        num = max(0, int(days or 0))
    except (TypeError, ValueError):
        num = 0
    return "1 day" if num == 1 else f"{num} days"
