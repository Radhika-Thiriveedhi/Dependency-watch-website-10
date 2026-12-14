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



def test_owner_can_edit_own_project_even_without_manager_role(seeded_client, seeded_app):
    from datetime import date, timedelta
    from extensions import db
    from models import Project, User

    with seeded_app.app_context():
        elena = User.query.filter_by(email="elena.rossi@dependencywatch.local").first()
        owned = Project(
            name="Member Owned Sandbox",
            code="MOS",
            start_date=date.today(),
            deadline=date.today() + timedelta(days=7),
            owner_id=elena.id,
        )
        db.session.add(owned)
        db.session.commit()
        pid = owned.id

    login_as(seeded_client, "elena.rossi@dependencywatch.local")
    res = seeded_client.get(f"/projects/{pid}/edit")
    assert res.status_code == 200


def test_manager_can_access_add_project_form(seeded_client):
    login_as(seeded_client, 'maya.lin@dependencywatch.local')
    assert seeded_client.get('/projects/add').status_code == 200
