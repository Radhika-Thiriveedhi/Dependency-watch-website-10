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
