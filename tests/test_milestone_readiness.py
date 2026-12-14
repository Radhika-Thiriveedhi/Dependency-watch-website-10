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



def test_readiness_and_overdue_radar_json_apis(seeded_client, seeded_app):
    login_as(seeded_client, "maya.lin@dependencywatch.local")
    with seeded_app.app_context():
        pid = Project.query.first().id

    r_board = seeded_client.get(f"/api/milestones/readiness?project_id={pid}")
    assert r_board.status_code == 200
    assert r_board.get_json()["project_id"] == pid

    r_ov = seeded_client.get("/api/tasks/overdue-radar?limit=4")
    assert r_ov.status_code == 200
    assert len(r_ov.get_json()["tasks"]) <= 4



def test_format_duration_badge_cases():
    assert format_duration_badge(1) == "1 day"
    assert format_duration_badge(0) == "0 days"
    assert format_duration_badge(-3) == "0 days"
    assert format_duration_badge(12) == "12 days"



def test_delivery_apis_redirect_unauthenticated(seeded_client):
    assert seeded_client.get("/api/milestones/readiness").status_code == 302
    assert seeded_client.get("/api/tasks/overdue-radar").status_code == 302



def test_member_can_read_delivery_radar_endpoints(seeded_client):
    login_as(seeded_client, "elena.rossi@dependencywatch.local")
    assert seeded_client.get("/api/milestones/readiness").status_code == 200
    assert seeded_client.get("/api/tasks/overdue-radar").status_code == 200



def test_overdue_radar_limit_clamping(seeded_client):
    login_as(seeded_client, "maya.lin@dependencywatch.local")
    res = seeded_client.get("/api/tasks/overdue-radar?limit=999")
    assert res.status_code == 200
    assert isinstance(res.get_json()["tasks"], list)
