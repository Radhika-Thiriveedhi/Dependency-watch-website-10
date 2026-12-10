"""Unit tests for Risk Analysis Engine, Bottleneck detection, and Critical Path Method."""

from __future__ import annotations

from datetime import date, timedelta
from types import SimpleNamespace

from services.critical_path import compute_critical_path
from services.risk_analysis import analyze_project_risks


def _make_task(
    tid: int,
    title: str,
    start: date,
    due: date,
    duration: int,
    status: str = "waiting",
    priority: str = "medium",
    delay: int = 0,
):
    is_over = status != "completed" and due < date.today()
    days_over = (date.today() - due).days if is_over else 0
    return SimpleNamespace(
        id=tid,
        task_code=f"TST-{tid}",
        title=title,
        start_date=start,
        due_date=due,
        duration=duration,
        status=status,
        priority=priority,
        estimated_delay_days=delay,
        is_overdue=is_over,
        days_overdue=days_over,
        effective_delay_days=max(delay, days_over),
        assignee=None,
    )


def _make_dep(did: int, pred: int, succ: int, dtype: str = "FS", lag: int = 0):
    return SimpleNamespace(
        id=did,
        predecessor_task_id=pred,
        successor_task_id=succ,
        dependency_type=dtype,
        lag_days=lag,
    )


def test_critical_path_identifies_zero_slack_chain():
    today = date.today()
    # Branch 1: A(4d) -> B(6d) -> C(3d) = 13d (critical)
    # Branch 2: D(2d) -> C(3d) = 5d (D has 8d float)
    tasks = [
        _make_task(1, "A", today, today + timedelta(days=3), 4),
        _make_task(2, "B", today + timedelta(days=4), today + timedelta(days=9), 6),
        _make_task(3, "C", today + timedelta(days=10), today + timedelta(days=12), 3),
        _make_task(4, "D", today, today + timedelta(days=1), 2),
    ]
    deps = [_make_dep(1, 1, 2), _make_dep(2, 2, 3), _make_dep(3, 4, 3)]

    cpm = compute_critical_path(tasks, deps, project_start=today, project_deadline=today + timedelta(days=12))
    assert cpm["project_duration_days"] == 13
    assert cpm["critical_task_ids"] == {1, 2, 3}
    assert cpm["task_metrics"][4]["total_float"] == 8
    assert cpm["task_metrics"][4]["is_critical"] is False


def test_risk_engine_flags_overdue_bottleneck_and_blocked_tasks():
    today = date.today()
    project = SimpleNamespace(
        id=1,
        code="CLD",
        name="Cloud Migration",
        start_date=today - timedelta(days=6),
        deadline=today + timedelta(days=5),
    )
    # Hub task 1 is overdue by 2d and feeds 3 downstream tasks (2, 3, 4)
    tasks = [
        _make_task(1, "Schema Freeze", today - timedelta(days=6), today - timedelta(days=2), 5, status="in_progress", priority="critical"),
        _make_task(2, "Backfill", today, today + timedelta(days=3), 4, status="blocked", priority="high"),
        _make_task(3, "Webhooks", today, today + timedelta(days=3), 4, status="blocked", priority="high"),
        _make_task(4, "Docs", today, today + timedelta(days=2), 3, status="blocked", priority="low"),
    ]
    deps = [_make_dep(1, 1, 2), _make_dep(2, 1, 3), _make_dep(3, 1, 4)]

    analysis = analyze_project_risks(project, tasks, deps, milestones=[])
    risk_types = {r["risk_type"] for r in analysis["risks"]}
    assert "bottleneck" in risk_types
    assert "overdue" in risk_types
    assert "blocked_task" in risk_types
    assert len(analysis["bottlenecks"]) == 1
    assert analysis["bottlenecks"][0]["task"].id == 1
    assert analysis["overall_risk_level"] in ("high", "critical")
    assert analysis["health_score"] < 80
