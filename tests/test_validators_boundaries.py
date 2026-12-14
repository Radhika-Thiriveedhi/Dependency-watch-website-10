"""Validation boundary tests for projects, tasks, dependencies, and milestones."""

from __future__ import annotations

from datetime import date, timedelta

from utils.validators import validate_dependency_input, validate_milestone_input, validate_project_input, validate_task_input


def test_project_and_task_input_validation_bounds():
    today = date.today()
    errs, _ = validate_project_input("A", today.isoformat(), (today - timedelta(days=1)).isoformat(), "unknown")
    assert len(errs) >= 3

    t_errs, t_parsed = validate_task_input("Valid Title", today.isoformat(), (today + timedelta(days=2)).isoformat(), "400", "waiting", "high")
    assert any("365" in e for e in t_errs)
    assert t_parsed["priority"] == "high"



def test_dependency_and_milestone_validation_bounds():
    d_errs, _ = validate_dependency_input(4, 4, "XX", "250")
    assert len(d_errs) >= 3

    m_errs, m_parsed = validate_milestone_input("Release v1", date.today().isoformat(), "on_track")
    assert m_errs == []
    assert m_parsed["status"] == "on_track"

    bad_m, _ = validate_milestone_input("X", "bad-date", "fake")
    assert len(bad_m) == 3


def test_validate_email_edge_cases():
    from utils.validators import validate_email

    assert validate_email('lead@dependencywatch.local') is True
    assert validate_email('missing-at.local') is False
    assert validate_email('') is False
