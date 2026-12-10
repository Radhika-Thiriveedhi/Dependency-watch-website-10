"""Unit tests for Delay Impact Analysis & Milestone threat calculation."""

from __future__ import annotations

from datetime import date, timedelta
from types import SimpleNamespace

from services.impact_analysis import analyze_task_delay_impact


def _t(tid: int, title: str, start: date, due: date, status: str = "waiting"):
    return SimpleNamespace(
        id=tid,
        task_code=f"WEB-{tid}",
        title=title,
        start_date=start,
        due_date=due,
        duration=max(1, (due - start).days + 1),
        status=status,
        priority="high",
        estimated_delay_days=0,
        effective_delay_days=0,
    )


def _d(did: int, pred: int, succ: int):
    return SimpleNamespace(id=did, predecessor_task_id=pred, successor_task_id=succ, dependency_type="FS", lag_days=0)


def test_delay_ripple_and_milestone_threat():
    today = date.today()
    project = SimpleNamespace(id=1, deadline=today + timedelta(days=11))

    # Tight chain: T1 (0..3) -> T2 (4..7) -> T3 (8..10); buffered branch: T1 -> T4 (6..9, 2d buffer!)
    t1 = _t(1, "Backend API", today, today + timedelta(days=3), status="in_progress")
    t2 = _t(2, "Frontend Integration", today + timedelta(days=4), today + timedelta(days=7), status="blocked")
    t3 = _t(3, "Testing", today + timedelta(days=8), today + timedelta(days=10), status="waiting")
    t4 = _t(4, "User Guide", today + timedelta(days=6), today + timedelta(days=9), status="waiting")

    deps = [_d(1, 1, 2), _d(2, 2, 3), _d(3, 1, 4)]
    ms_release = SimpleNamespace(
        id=10,
        title="Beta Sign-off",
        target_date=today + timedelta(days=10),
        status="pending",
        linked_task_id=3,
    )

    impact = analyze_task_delay_impact(
        source_task=t1,
        tasks=[t1, t2, t3, t4],
        dependencies=deps,
        milestones=[ms_release],
        delay_days=3,
        project=project,
    )

    by_id = {item["task_id"]: item for item in impact["downstream_tasks"]}
    assert by_id[2]["slip_days"] == 3
    assert by_id[3]["slip_days"] == 3
    # T4 starts day 6 after T1 finishes day 3 -> 2 days of buffer -> 3 - 2 = 1d propagated slip
    assert by_id[4]["slip_days"] == 1
    assert impact["downstream_affected_count"] == 3
    assert impact["affected_milestones_count"] == 1
    assert impact["affected_milestones"][0]["breach_days"] == 3
    assert impact["project_deadline_impact_days"] == 2
