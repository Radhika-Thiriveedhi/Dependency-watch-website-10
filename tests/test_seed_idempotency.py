"""Tests verifying demo workspace bootstrap idempotency and entity integrity."""

from __future__ import annotations

from app import seed_demo_workspace, summarize_workspace_counts


def test_seed_demo_workspace_is_idempotent(seeded_app):
    with seeded_app.app_context():
        before = summarize_workspace_counts()
        seed_demo_workspace()
        after = summarize_workspace_counts()
        assert before == after
        assert before["users"] >= 3
        assert before["projects"] >= 2



def test_demo_workspace_contains_dependencies_and_milestones(seeded_app):
    with seeded_app.app_context():
        counts = summarize_workspace_counts()
        assert counts["tasks"] >= 6
        assert counts["dependencies"] >= 4
        assert counts["milestones"] >= 2
