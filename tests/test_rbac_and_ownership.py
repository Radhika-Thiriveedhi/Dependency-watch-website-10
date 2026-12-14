"""Role-based access control and ownership guard tests."""

from __future__ import annotations

from tests.conftest import login_as


def test_member_role_cannot_create_or_edit_projects(seeded_client, seeded_app):
    from models import Project

    login_as(seeded_client, "elena.rossi@dependencywatch.local")
    with seeded_app.app_context():
        pid = Project.query.first().id

    res_add = seeded_client.get("/projects/add")
    assert res_add.status_code == 403

    res_edit = seeded_client.get(f"/projects/{pid}/edit")
    assert res_edit.status_code == 403



def test_demo_login_and_role_switch(seeded_client):
    res = seeded_client.post("/demo-login", data={"account": "lead"}, follow_redirects=True)
    assert res.status_code == 200
    assert b"Rohan Kapoor" in res.data

    res_member = seeded_client.post("/demo-login", data={"account": "member"}, follow_redirects=True)
    assert res_member.status_code == 200
    assert b"Elena Rossi" in res_member.data
