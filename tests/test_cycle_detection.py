"""Unit tests for circular dependency detection and cycle pre-checking."""

from __future__ import annotations

from types import SimpleNamespace

from services.cycle_detection import detect_cycles, would_create_cycle


def _task(tid: int, title: str):
    return SimpleNamespace(id=tid, title=title)


def _dep(did: int, pred: int, succ: int):
    return SimpleNamespace(id=did, predecessor_task_id=pred, successor_task_id=succ)


def test_acyclic_chain_has_no_cycles():
    tasks = [_task(1, "DB"), _task(2, "API"), _task(3, "UI"), _task(4, "QA")]
    deps = [_dep(1, 1, 2), _dep(2, 2, 3), _dep(3, 3, 4)]

    result = detect_cycles(tasks, deps)
    assert result["has_cycle"] is False
    assert result["cycles"] == []
    assert result["cycle_task_ids"] == set()


def test_three_node_cycle_detected():
    tasks = [_task(1, "Task A"), _task(2, "Task B"), _task(3, "Task C"), _task(4, "Task D")]
    deps = [_dep(10, 1, 2), _dep(11, 2, 3), _dep(12, 3, 1), _dep(13, 3, 4)]

    result = detect_cycles(tasks, deps)
    assert result["has_cycle"] is True
    assert {1, 2, 3}.issubset(result["cycle_task_ids"])
    assert 4 not in result["cycle_task_ids"]
    assert result["cycle_edge_ids"] == {10, 11, 12}
    assert len(result["cycles"]) == 1
    assert "Task A" in result["cycles"][0]["description"]


def test_would_create_cycle_catches_indirect_loop_and_self_loop():
    tasks = [_task(1, "Design"), _task(2, "Build"), _task(3, "Test")]
    deps = [_dep(1, 1, 2), _dep(2, 2, 3)]

    creates, path, chain = would_create_cycle(tasks, deps, 3, 1)
    assert creates is True
    assert path[0] == 3 and path[-1] == 3
    assert "Test -> Design -> Build -> Test" == chain

    creates_self, _, _ = would_create_cycle(tasks, deps, 2, 2)
    assert creates_self is True

    creates_valid, _, _ = would_create_cycle(tasks, deps, 1, 3)
    assert creates_valid is False
