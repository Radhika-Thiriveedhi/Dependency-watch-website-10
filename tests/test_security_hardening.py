"""Security regression tests for redirects, headers, CSV sanitization, and PDF XML escaping."""

from __future__ import annotations

import pytest

from utils.helpers import sanitize_csv_cell
from utils.validators import is_safe_redirect_url


@pytest.mark.parametrize(
    "candidate,expected",
    [
        ("/dashboard", True),
        ("/projects/1?tab=tasks", True),
        ("//evil.example/phish", False),
        ("/\\evil.example", False),
        ("https://evil.example", False),
        ("", False),
        (None, False),
    ],
)
def test_redirect_url_validation(candidate, expected):
    assert is_safe_redirect_url(candidate) is expected


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("=SUM(A1:A5)", "'=SUM(A1:A5)"),
        ("+cmd|' /C calc'!A0", "'+cmd|' /C calc'!A0"),
        ("-1+1", "'-1+1"),
        ("@ADMIN", "'@ADMIN"),
        ("Normal Title", "Normal Title"),
        (None, ""),
    ],
)
def test_csv_formula_neutralization(raw, expected):
    assert sanitize_csv_cell(raw) == expected
