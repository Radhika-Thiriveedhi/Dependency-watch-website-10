"""Model serialization, property, and relationship behavior tests."""

from __future__ import annotations

from models import Milestone, Project, Risk, Task, User


def test_user_and_project_properties(seeded_app):
    with seeded_app.app_context():
        user = User.query.filter_by(email="maya.lin@dependencywatch.local").first()
        assert user.initials == "ML"
        assert user.is_manager_or_admin is True and user.is_admin is False
        assert user.to_dict()["email"] == "maya.lin@dependencywatch.local"

        proj = Project.query.first()
        assert proj.planned_span_days >= 1
        assert 0 <= proj.completion_rate <= 100
        assert "task_count" in proj.to_dict()



def test_task_milestone_and_risk_properties(seeded_app):
    with seeded_app.app_context():
        task = Task.query.first()
        assert "-" in task.task_code
        assert task.to_dict()["project_id"] == task.project_id

        ms = Milestone.query.first()
        if ms:
            assert isinstance(ms.is_achieved, bool)
            assert "status" in ms.to_dict()

        rk = Risk.query.first()
        if rk:
            assert isinstance(rk.is_critical_severity, bool)
            assert "impact_score" in rk.to_dict()
