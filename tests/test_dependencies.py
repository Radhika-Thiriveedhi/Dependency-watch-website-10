"""Dependency link creation, duplicate/cycle rejection, and graph API tests."""

from datetime import date, timedelta
import pytest

from extensions import db
from models import Dependency, Task


from tests.conftest import create_user_project_env


@pytest.fixture
def dep_env():
    application, client, _uid, pid = create_user_project_env("Elena", "elena@test.local", "Core API", "API")
    with application.app_context():
        today = date.today()
        tasks = [
            Task(project_id=pid, title=f"Task {ch}", start_date=today + timedelta(days=i * 3), due_date=today + timedelta(days=i * 3 + 2), duration=3)
            for i, ch in enumerate(("A", "B", "C"))
        ]
        db.session.add_all(tasks)
        db.session.commit()
        yield client, application, pid, tuple(t.id for t in tasks)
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


def test_cycle_precheck_missing_params_returns_false(seeded_client):
    from tests.conftest import login_as

    login_as(seeded_client, 'maya.lin@dependencywatch.local')
    res = seeded_client.post('/api/dependencies/check-cycle', json={})
    assert res.status_code == 200 and res.get_json()['creates_cycle'] is False
