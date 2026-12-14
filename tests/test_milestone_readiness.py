"""Milestone readiness scoreboard, overdue task radar, and helper tests."""

from __future__ import annotations

from models import Milestone, Project, Task
from services.schedule_analysis import (
    build_milestone_readiness_scoreboard,
    list_overdue_tasks_priority,
)
from tests.conftest import login_as
from utils.helpers import format_duration_badge


def test_readiness_scoreboard_and_empty_inputs(seeded_app):
    assert build_milestone_readiness_scoreboard([]) == {
        "total": 0,
        "achieved": 0,
        "at_risk": 0,
        "missed": 0,
        "readiness_pct": 100,
    }
    with seeded_app.app_context():
        rows = Milestone.query.all()
        board = build_milestone_readiness_scoreboard(rows)
        assert board["total"] == len(rows)
        assert 0 <= board["readiness_pct"] <= 100



def test_overdue_tasks_priority_sorting(seeded_app):
    with seeded_app.app_context():
        ranked = list_overdue_tasks_priority(Task.query.all(), limit=5)
        delays = [item["effective_delay_days"] for item in ranked]
        assert delays == sorted(delays, reverse=True)
