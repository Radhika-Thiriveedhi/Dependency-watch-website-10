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
