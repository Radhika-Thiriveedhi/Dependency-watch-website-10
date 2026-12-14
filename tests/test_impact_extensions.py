"""Unit tests for threatened milestone counter, slip filter, and health grade helpers."""

from __future__ import annotations

import pytest

from services.impact_analysis import count_threatened_milestones, extract_high_slip_tasks
from services.risk_analysis import classify_health_grade, summarize_bottleneck_exposure


@pytest.mark.parametrize("score,grade", [(95, "A"), (80, "B"), (65, "C"), (50, "D"), (20, "F")])
def test_classify_health_grade_scale(score, grade):
    assert classify_health_grade(score) == grade
