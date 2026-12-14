"""Regression tests executing scripts/check_quality.py and scripts/verify_platform.py."""

from __future__ import annotations

from scripts.check_quality import check_macros_exist, run_quality_checks
from scripts.verify_platform import run_smoke_verification


def test_quality_auditor_passes_without_issues():
    assert check_macros_exist() is True
    assert run_quality_checks() == []
