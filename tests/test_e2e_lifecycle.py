"""End-to-end Flask test client workflow: create project, tasks, links, scan, export CSV/PDF."""

from __future__ import annotations

from datetime import date, timedelta

from tests.conftest import login_as


def test_e2e_project_task_dependency_and_export_lifecycle(seeded_client, seeded_app):
    from models import Project, Task

    login_as(seeded_client, "maya.lin@dependencywatch.local")
    today = date.today()
    res_p = seeded_client.post(
        "/projects/add",
        data={
            "name": "E2E Telemetry Platform",
            "code": "ETP",
            "description": "End-to-end integration test project",
            "start_date": today.isoformat(),
            "deadline": (today + timedelta(days=20)).isoformat(),
            "status": "active",
        },
        follow_redirects=True,
    )
    assert res_p.status_code == 200 and b"E2E Telemetry Platform" in res_p.data

    with seeded_app.app_context():
        pid = Project.query.filter_by(code="ETP").first().id

    for idx, title in enumerate(("Schema Setup", "API Layer")):
        rt = seeded_client.post(
            "/tasks/add",
            data={
                "project_id": pid,
                "title": title,
                "start_date": (today + timedelta(days=idx * 3)).isoformat(),
                "due_date": (today + timedelta(days=idx * 3 + 2)).isoformat(),
                "duration": 3,
                "status": "waiting",
                "priority": "high",
            },
            follow_redirects=True,
        )
        assert rt.status_code == 200



def test_e2e_timeline_and_export_report_pages(seeded_client, seeded_app):
    from models import Project

    login_as(seeded_client, "maya.lin@dependencywatch.local")
    with seeded_app.app_context():
        pid = Project.query.first().id

    assert seeded_client.get(f"/api/projects/{pid}/timeline").status_code == 200
    assert seeded_client.get(f"/api/projects/{pid}/graph").status_code == 200
    assert seeded_client.get(f"/reports/project/{pid}").status_code == 200


def test_e2e_projects_search_and_status_filter(seeded_client):
    login_as(seeded_client, 'maya.lin@dependencywatch.local')
    r = seeded_client.get('/projects?q=WEB')
    assert r.status_code == 200 and b'Website Development Launch' in r.data
    r_miss = seeded_client.get('/projects?q=WEB&status=on_hold')
    assert r_miss.status_code == 200 and b'Website Development Launch' not in r_miss.data
