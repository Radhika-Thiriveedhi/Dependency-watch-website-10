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
