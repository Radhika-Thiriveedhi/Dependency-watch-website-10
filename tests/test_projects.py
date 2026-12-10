"""Project creation, editing, deletion, timeline, and export tests."""

from __future__ import annotations

from datetime import date, timedelta

import pytest

from app import create_app
from extensions import db
from models import Project, Task, User


@pytest.fixture
def auth_client():
    application = create_app("testing")
    with application.app_context():
        db.create_all()
        user = User(name="Maya", email="maya@test.local", role="manager")
        user.set_password("Secret123!")
        db.session.add(user)
        db.session.commit()

        client = application.test_client()
        client.post("/login", data={"email": "maya@test.local", "password": "Secret123!"})
        yield client, application, user.id
        db.session.remove()
        db.drop_all()


def test_create_edit_and_delete_project(auth_client):
    client, app, _ = auth_client
    today = date.today()

    resp = client.post(
        "/projects/add",
        data={
            "name": "Billing Rewrite",
            "code": "BILL",
            "description": "Rewrite ledger pipeline",
            "start_date": today.isoformat(),
            "deadline": (today + timedelta(days=15)).isoformat(),
            "status": "active",
        },
        follow_redirects=True,
    )
    assert resp.status_code == 200
    assert b"Billing Rewrite" in resp.data

    with app.app_context():
        proj = Project.query.filter_by(code="BILL").first()
        assert proj is not None
        pid = proj.id

    edit_resp = client.post(
        f"/projects/{pid}/edit",
        data={
            "name": "Billing Engine v2",
            "code": "BILL2",
            "description": "Updated scope",
            "start_date": today.isoformat(),
            "deadline": (today + timedelta(days=20)).isoformat(),
            "status": "active",
        },
        follow_redirects=True,
    )
    assert edit_resp.status_code == 200
    assert b"Billing Engine v2" in edit_resp.data

    del_resp = client.post(f"/projects/{pid}/delete", follow_redirects=True)
    assert del_resp.status_code == 200
    with app.app_context():
        assert db.session.get(Project, pid) is None


def test_invalid_project_dates_rejected(auth_client):
    client, _, _ = auth_client
    today = date.today()
    resp = client.post(
        "/projects/add",
        data={
            "name": "Invalid Span",
            "start_date": (today + timedelta(days=10)).isoformat(),
            "deadline": today.isoformat(),
            "status": "active",
        },
    )
    assert resp.status_code == 400
    assert b"deadline cannot be earlier" in resp.data


def test_project_timeline_and_reports_endpoints(auth_client):
    client, app, uid = auth_client
    today = date.today()
    with app.app_context():
        proj = Project(
            name="Portal Launch",
            code="PRT",
            start_date=today,
            deadline=today + timedelta(days=10),
            owner_id=uid,
        )
        db.session.add(proj)
        db.session.flush()
        db.session.add(
            Task(
                project_id=proj.id,
                title="API Spec",
                start_date=today,
                due_date=today + timedelta(days=3),
                duration=4,
                status="in_progress",
                priority="high",
            )
        )
        db.session.commit()
        pid = proj.id

    timeline_json = client.get(f"/api/projects/{pid}/timeline")
    assert timeline_json.status_code == 200
    assert len(timeline_json.get_json()["timeline_items"]) == 1

    for fmt in ("csv", "json", "pdf", "chart"):
        dl = client.get(f"/reports/download/{pid}/{fmt}")
        assert dl.status_code == 200
        assert len(dl.data) > 50
