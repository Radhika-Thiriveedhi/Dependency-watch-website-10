"""Unit tests for threatened milestone counter, slip filter, and health grade helpers."""

from __future__ import annotations

import pytest

from services.impact_analysis import count_threatened_milestones, extract_high_slip_tasks
from services.risk_analysis import classify_health_grade, summarize_bottleneck_exposure


@pytest.mark.parametrize("score,grade", [(95, "A"), (80, "B"), (65, "C"), (50, "D"), (20, "F")])
def test_classify_health_grade_scale(score, grade):
    assert classify_health_grade(score) == grade



def test_extract_high_slip_tasks_and_bottleneck_exposure():
    rep = {
        "affected_milestones_count": 2,
        "downstream_tasks": [
            {"title": "T1", "buffer_absorbed": False, "slip_days": 4},
            {"title": "T2", "buffer_absorbed": True, "slip_days": 0},
            {"title": "T3", "buffer_absorbed": False, "slip_days": 1},
        ],
    }
    assert count_threatened_milestones(rep) == 2
    assert [x["title"] for x in extract_high_slip_tasks(rep, min_slip_days=2)] == ["T1"]
    assert summarize_bottleneck_exposure([])["bottleneck_count"] == 0
    assert summarize_bottleneck_exposure([{"downstream_count": 5, "is_critical": True}])["max_downstream"] == 5


def test_extract_high_slip_tasks_clamps_threshold():
    from services.impact_analysis import extract_high_slip_tasks

    rep = {'downstream_tasks': [{'title': 'A', 'buffer_absorbed': False, 'slip_days': 1}]}
    assert len(extract_high_slip_tasks(rep, min_slip_days=0)) == 1
