"""Dependency engine payload serialization and type aggregation tests."""

from __future__ import annotations

from models import Dependency, Project, Task
from services.dependency_engine import summarize_dependency_types, task_to_payload_base


def test_task_payload_base_and_type_counts(seeded_app):
    with seeded_app.app_context():
        proj = Project.query.first()
        task = Task.query.filter_by(project_id=proj.id).first()
        base = task_to_payload_base(task)
        assert base["id"] == task.id and base["code"] == task.task_code
        deps = Dependency.query.filter_by(project_id=proj.id).all()
        counts = summarize_dependency_types(deps)
        assert sum(counts.values()) == len(deps)



def test_api_dependency_detail_endpoint(seeded_client, seeded_app):
    from tests.conftest import login_as

    login_as(seeded_client, "maya.lin@dependencywatch.local")
    with seeded_app.app_context():
        did = Dependency.query.first().id
    res = seeded_client.get(f"/api/dependencies/{did}")
    assert res.status_code == 200
    assert "is_blocking" in res.get_json()


def test_summarize_dependency_types_empty():
    from services.dependency_engine import summarize_dependency_types

    assert summarize_dependency_types([]) == {'FS': 0, 'SS': 0, 'FF': 0, 'SF': 0}
