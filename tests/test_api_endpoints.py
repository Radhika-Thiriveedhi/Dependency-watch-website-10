"""JSON telemetry, portfolio, project, risk, milestone, and filter API tests."""

from __future__ import annotations

from tests.conftest import login_as


def test_health_endpoint_unauthenticated(seeded_client):
    res = seeded_client.get("/health")
    assert res.status_code == 200
    payload = res.get_json()
    assert payload["status"] == "ok"
    assert payload["projects"] >= 1


def test_portfolio_and_notification_summary_apis(seeded_client):
    assert seeded_client.get("/api/portfolio/summary").status_code == 302
    login_as(seeded_client, "maya.lin@dependencywatch.local")
    port = seeded_client.get("/api/portfolio/summary")
    assert port.status_code == 200
    data = port.get_json()
    assert data["project_count"] >= 2
    assert 0 <= data["avg_health_score"] <= 100

    nsum = seeded_client.get("/api/notifications/summary")
    assert nsum.status_code == 200
    assert "unread" in nsum.get_json()



def test_project_risk_milestone_and_task_filter_apis(seeded_client, seeded_app):
    from models import Project

    login_as(seeded_client, "maya.lin@dependencywatch.local")
    with seeded_app.app_context():
        pid = Project.query.first().id

    ps = seeded_client.get(f"/api/projects/{pid}/summary")
    assert ps.status_code == 200 and ps.get_json()["project"]["id"] == pid

    pr = seeded_client.get(f"/api/risks/project/{pid}")
    assert pr.status_code == 200 and "risks" in pr.get_json()

    ms = seeded_client.get(f"/api/milestones?project_id={pid}")
    assert ms.status_code == 200 and "milestones" in ms.get_json()

    tf = seeded_client.get(f"/api/tasks/filter?project_id={pid}")
    assert tf.status_code == 200 and tf.get_json()["count"] >= 1



def test_dependency_summary_api_returns_link_type_counts(seeded_client, seeded_app):
    from models import Project

    login_as(seeded_client, "maya.lin@dependencywatch.local")
    with seeded_app.app_context():
        pid = Project.query.first().id
    res = seeded_client.get(f"/api/projects/{pid}/dependency-summary")
    assert res.status_code == 200
    body = res.get_json()
    assert "by_type" in body and "FS" in body["by_type"]



def test_api_task_detail_endpoint_and_404(seeded_client, seeded_app):
    from models import Task

    login_as(seeded_client, "maya.lin@dependencywatch.local")
    with seeded_app.app_context():
        tid = Task.query.first().id
    ok = seeded_client.get(f"/api/tasks/{tid}")
    assert ok.status_code == 200 and ok.get_json()["id"] == tid
    assert seeded_client.get("/api/tasks/999999").status_code == 404


def test_task_filter_ignores_unknown_priority_or_status(seeded_client):
    login_as(seeded_client, 'maya.lin@dependencywatch.local')
    res = seeded_client.get('/api/tasks/filter?status=bogus&priority=bogus')
    assert res.status_code == 200 and res.get_json()['count'] >= 1
