"""Task CRUD, prerequisite blocking enforcement, and automatic unblocking tests."""

from __future__ import annotations

from datetime import date, timedelta

import pytest

from app import create_app
from extensions import db
from models import Dependency, Project, Task, User


@pytest.fixture
def task_env():
    application = create_app("testing")
    with application.app_context():
        db.create_all()
        user = User(name="Rohan", email="rohan@test.local", role="manager")
        user.set_password("Secret123!")
        db.session.add(user)
        db.session.flush()

        today = date.today()
        proj = Project(
            name="Website Dev",
            code="WEB",
            start_date=today,
            deadline=today + timedelta(days=14),
            owner_id=user.id,
        )
        db.session.add(proj)
        db.session.commit()

        client = application.test_client()
        client.post("/login", data={"email": "rohan@test.local", "password": "Secret123!"})
        yield client, application, proj.id, user.id
        db.session.remove()
        db.drop_all()


def test_add_edit_task_and_auto_unblock_on_predecessor_complete(task_env):
    client, app, pid, uid = task_env
    today = date.today()

    r1 = client.post(
        "/tasks/add",
        data={
            "project_id": pid,
            "title": "Database design",
            "start_date": today.isoformat(),
            "due_date": (today + timedelta(days=2)).isoformat(),
            "duration": 3,
            "status": "in_progress",
            "priority": "high",
            "assignee_id": uid,
        },
        follow_redirects=True,
    )
    assert r1.status_code == 200

    r2 = client.post(
        "/tasks/add",
        data={
            "project_id": pid,
            "title": "Backend development",
            "start_date": (today + timedelta(days=3)).isoformat(),
            "due_date": (today + timedelta(days=6)).isoformat(),
            "duration": 4,
            "status": "waiting",
            "priority": "critical",
            "assignee_id": uid,
        },
        follow_redirects=True,
    )
    assert r2.status_code == 200

    with app.app_context():
        t_db = Task.query.filter_by(title="Database design").first()
        t_be = Task.query.filter_by(title="Backend development").first()
        db_id, be_id = t_db.id, t_be.id

    # Linking DB -> Backend should auto-block Backend since DB is in_progress
    client.post(
        "/dependencies/add",
        data={
            "project_id": pid,
            "predecessor_task_id": db_id,
            "successor_task_id": be_id,
            "dependency_type": "FS",
        },
    )

    with app.app_context():
        assert db.session.get(Task, be_id).status == "blocked"

    # Attempting to move blocked Backend directly to in_progress should return 409
    blocked_try = client.post(f"/tasks/{be_id}/status", json={"status": "in_progress"})
    assert blocked_try.status_code == 409

    # Completing Database design automatically unblocks Backend development
    complete_resp = client.post(f"/tasks/{db_id}/status", json={"status": "completed"})
    assert complete_resp.status_code == 200
    payload = complete_resp.get_json()
    assert payload["ok"] is True
    assert "Backend development" in payload["newly_unblocked"]

    with app.app_context():
        assert db.session.get(Task, be_id).status == "waiting"
