"""Full route & HTML template rendering verification across authenticated pages."""

from __future__ import annotations

from tests.conftest import login_as


def test_core_workspace_pages_render_without_500(seeded_client, seeded_app):
    from models import Project, Task

    login_as(seeded_client, "maya.lin@dependencywatch.local")
    with seeded_app.app_context():
        pid = Project.query.first().id
        tid = Task.query.filter_by(project_id=pid).first().id

    urls = [
        "/dashboard",
        "/overview",
        "/projects",
        f"/projects/{pid}",
        f"/projects/{pid}/timeline",
        "/tasks",
        "/tasks/board",
        f"/tasks/{tid}",
        "/dependencies",
        f"/projects/{pid}/dependencies/graph",
        f"/risks/project/{pid}",
        "/risks/blocked",
        f"/risks/impact/{tid}",
        "/milestones",
        f"/reports/project/{pid}",
        f"/reports/risks/{pid}",
        f"/reports/export/{pid}",
        "/notifications",
    ]
    for url in urls:
        res = seeded_client.get(url)
        assert res.status_code == 200, f"Unexpected {res.status_code} on {url}"
