"""Unit tests for date arithmetic and display/normalization helper utilities."""

from __future__ import annotations

from datetime import date, timedelta

from utils.date_helpers import add_days, days_between, format_date_human, format_relative_due, parse_iso_date
from utils.helpers import clamp_percentage, generate_project_code, priority_label, risk_level_rank, slugify_identifier, status_label, truncate_text


def test_numeric_and_string_helpers():
    assert clamp_percentage(145) == 100
    assert clamp_percentage(-5) == 0
    assert clamp_percentage("bad") == 0
    assert truncate_text("Short", 20) == "Short"
    assert truncate_text("Very long project title exceeding limit", 16).endswith("...")
    assert slugify_identifier("Core API v2.0!") == "core-api-v2-0"
    assert slugify_identifier("   ", fallback="none") == "none"
    assert generate_project_code("Alpha Beta Gamma") == "ABG"



def test_date_helpers_and_status_rank_utilities():
    today = date.today()
    assert parse_iso_date(today.isoformat()) == today
    assert parse_iso_date("not-a-date", default=today) == today
    assert add_days(today, 5) == today + timedelta(days=5)
    assert days_between(today, today + timedelta(days=4)) == 4
    assert format_date_human(None) == "—"
    assert format_relative_due(today, "completed") == "Completed"
    assert format_relative_due(today, "in_progress") == "Due today"
    assert risk_level_rank("critical") > risk_level_rank("low")
    assert status_label("in_progress") == "In Progress"
    assert priority_label(None) == "Medium"


def test_safe_int_edge_inputs():
    from utils.helpers import safe_int

    assert safe_int('42') == 42
    assert safe_int('abc', default=9) == 9
    assert safe_int('', default=None) is None
