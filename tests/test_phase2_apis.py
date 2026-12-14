"""Integration tests for Phase 2 critical-path and bottlenecks JSON API endpoints."""

from __future__ import annotations

from tests.conftest import login_as


def test_critical_path_and_bottlenecks_endpoints(seeded_client, seeded_app):
    from models import Project

    login_as(seeded_client, "maya.lin@dependencywatch.local")
    with seeded_app.app_context():
        pid = Project.query.filter_by(code="WEB").first().id

    cp = seeded_client.get(f"/api/critical-path/{pid}")
    assert cp.status_code == 200
    assert cp.get_json()["project_id"] == pid

    bn = seeded_client.get(f"/api/bottlenecks?project_id={pid}")
    assert bn.status_code == 200
    assert "summary" in bn.get_json()



def test_phase2_apis_require_login(seeded_client):
    assert seeded_client.get("/api/critical-path/1").status_code == 302
    assert seeded_client.get("/api/bottlenecks").status_code == 302
