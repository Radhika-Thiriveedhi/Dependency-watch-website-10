"""Dependency link creation, duplicate/cycle rejection, and graph API tests."""

from __future__ import annotations

from datetime import date, timedelta

import pytest

from app import create_app
from extensions import db
from models import Dependency, Project, Task, User


@pytest.fixture
def dep_env():
    application = create_app("testing")
    with application.app_context():
        db.create_all()
        user = User(name="Elena", email="elena@test.local", role="manager")
        user.set_password("Secret123!")
        db.session.add(user)
        db.session.flush()

        today = date.today()
        proj = Project(
            name="Core API",
            code="API",
            start_date=today,
            deadline=today + timedelta(days=12),
            owner_id=user.id,
        )
        db.session.add(proj)
        db.session.flush()

        t1 = Task(project_id=proj.id, title="Task A", start_date=today, due_date=today + timedelta(days=2), duration=3)
        t2 = Task(project_id=proj.id, title="Task B", start_date=today + timedelta(days=3), due_date=today + timedelta(days=5), duration=3)
        t3 = Task(project_id=proj.id, title="Task C", start_date=today + timedelta(days=6), due_date=today + timedelta(days=8), duration=3)
        db.session.add_all([t1, t2, t3])
        db.session.commit()

        client = application.test_client()
        client.post("/login", data={"email": "elena@test.local", "password": "Secret123!"})
        yield client, application, proj.id, (t1.id, t2.id, t3.id)
        db.session.remove()
        db.drop_all()


def test_dependency_creation_and_cycle_prevention(dep_env):
    client, app, pid, (t1, t2, t3) = dep_env

    # A -> B
    r1 = client.post(
        "/dependencies/add",
        data={"project_id": pid, "predecessor_task_id": t1, "successor_task_id": t2, "dependency_type": "FS"},
        follow_redirects=True,
    )
    assert r1.status_code == 200

    # B -> C
    r2 = client.post(
        "/dependencies/add",
        data={"project_id": pid, "predecessor_task_id": t2, "successor_task_id": t3, "dependency_type": "FS"},
        follow_redirects=True,
    )
    assert r2.status_code == 200

    # Pre-check API flags C -> A as circular
    pre = client.post(
        "/api/dependencies/check-cycle",
        json={"project_id": pid, "predecessor_task_id": t3, "successor_task_id": t1},
    )
    assert pre.status_code == 200
    assert pre.get_json()["creates_cycle"] is True

    # C -> A rejected by default
    r_cycle = client.post(
        "/dependencies/add",
        data={"project_id": pid, "predecessor_task_id": t3, "successor_task_id": t1, "dependency_type": "FS"},
    )
    assert r_cycle.status_code == 400
    assert b"Circular dependency blocked" in r_cycle.data

    # Graph JSON contains 3 nodes and 2 edges
    graph_resp = client.get(f"/api/projects/{pid}/graph")
    assert graph_resp.status_code == 200
    g = graph_resp.get_json()
    assert len(g["nodes"]) == 3
    assert len(g["edges"]) == 2
    assert g["has_cycle"] is False

    # Self-dependency rejected
    self_resp = client.post(
        "/dependencies/add",
        data={"project_id": pid, "predecessor_task_id": t1, "successor_task_id": t1, "dependency_type": "FS"},
    )
    assert self_resp.status_code == 400
    with app.app_context():
        assert Dependency.query.filter_by(project_id=pid).count() == 2
