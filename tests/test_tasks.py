"""Task CRUD, prerequisite blocking enforcement, and automatic unblocking tests."""

from __future__ import annotations

from datetime import date, timedelta

import pytest

from app import create_app
from extensions import db
from models import Dependency, Project, Task, User


from tests.conftest import create_user_project_env


@pytest.fixture
def task_env():
    application, client, uid, pid = create_user_project_env("Rohan", "rohan@test.local", "Website Dev", "WEB")
    with application.app_context():
        yield client, application, pid, uid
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


def test_invalid_task_status_json_returns_400(seeded_client, seeded_app):
    from models import Task
    from tests.conftest import login_as

    login_as(seeded_client, 'maya.lin@dependencywatch.local')
    with seeded_app.app_context():
        tid = Task.query.first().id
    res = seeded_client.post(f'/tasks/{tid}/status', json={'status': 'invalid_state'})
    assert res.status_code == 400 and res.get_json()['ok'] is False
