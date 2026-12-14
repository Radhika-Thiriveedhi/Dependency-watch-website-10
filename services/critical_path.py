"""Critical Path Method (CPM) engine for identifying zero-slack project tasks."""

from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta

from models.dependency import Dependency
from models.task import Task
from services.cycle_detection import detect_cycles
from services.dependency_engine import topological_sort


def compute_critical_path(
    tasks: list[Task],
    dependencies: list[Dependency],
    project_start: date | None = None,
    project_deadline: date | None = None,
) -> dict:
    """
    Calculate Early Start, Early Finish, Late Start, Late Finish, and Total Float.

    Supports FS, SS, FF, and SF dependency constraints with lag days.
    Safely handles cyclic graphs by isolating the acyclic subgraph and warning clearly.
    """
    if not tasks:
        return {
            "cycle_detected": False,
            "warning": None,
            "project_duration_days": 0,
            "projected_end_date": project_start.isoformat() if project_start else None,
            "deadline_variance_days": 0,
            "critical_task_ids": set(),
            "critical_path": [],
            "task_metrics": {},
        }

    cycle_info = detect_cycles(tasks, dependencies)
    cycle_task_ids = cycle_info["cycle_task_ids"]

    # Exclude edges touching cyclic components so CPM forward/backward pass remains DAG-valid
    acyclic_tasks = [t for t in tasks if t.id not in cycle_task_ids]
    acyclic_ids = {t.id for t in acyclic_tasks}
    acyclic_deps = [
        d
        for d in dependencies
        if d.predecessor_task_id in acyclic_ids and d.successor_task_id in acyclic_ids
    ]

    if not acyclic_tasks:
        return {
            "cycle_detected": True,
            "warning": "All tasks are involved in circular dependencies; resolve loops to compute critical path.",
            "project_duration_days": 0,
            "projected_end_date": None,
            "deadline_variance_days": 0,
            "critical_task_ids": set(),
            "critical_path": [],
            "task_metrics": {},
        }

    ordered_ids, _ = topological_sort(acyclic_tasks, acyclic_deps)
    task_map = {t.id: t for t in acyclic_tasks}
    durations = {t.id: max(1, int(t.duration or 1)) for t in acyclic_tasks}

    incoming: dict[int, list[Dependency]] = defaultdict(list)
    outgoing: dict[int, list[Dependency]] = defaultdict(list)
    for dep in acyclic_deps:
        incoming[dep.successor_task_id].append(dep)
        outgoing[dep.predecessor_task_id].append(dep)

    # Forward Pass
    es: dict[int, int] = {}
    ef: dict[int, int] = {}

    for tid in ordered_ids:
        earliest = 0
        for dep in incoming.get(tid, []):
            p = dep.predecessor_task_id
            lag = int(dep.lag_days or 0)
            dtype = (dep.dependency_type or "FS").upper()
            if dtype == "FS":
                cand = ef[p] + lag
            elif dtype == "SS":
                cand = es[p] + lag
            elif dtype == "FF":
                cand = ef[p] + lag - durations[tid]
            elif dtype == "SF":
                cand = es[p] + lag - durations[tid]
            else:
                cand = ef[p] + lag
            earliest = max(earliest, cand)
        es[tid] = max(0, earliest)
        ef[tid] = es[tid] + durations[tid]

    project_duration = max(ef.values(), default=0)

    # Backward Pass
    ls: dict[int, int] = {}
    lf: dict[int, int] = {}

    for tid in reversed(ordered_ids):
        deps_out = outgoing.get(tid, [])
        if not deps_out:
            latest_finish = project_duration
        else:
            latest_finish = project_duration
            for dep in deps_out:
                s = dep.successor_task_id
                lag = int(dep.lag_days or 0)
                dtype = (dep.dependency_type or "FS").upper()
                if dtype == "FS":
                    cand_lf = ls[s] - lag
                elif dtype == "SS":
                    cand_lf = ls[s] - lag + durations[tid]
                elif dtype == "FF":
                    cand_lf = lf[s] - lag
                elif dtype == "SF":
                    cand_lf = lf[s] - lag + durations[tid]
                else:
                    cand_lf = ls[s] - lag
                latest_finish = min(latest_finish, cand_lf)

        lf[tid] = latest_finish
        ls[tid] = lf[tid] - durations[tid]

    task_metrics: dict[int, dict] = {}
    critical_ids: set[int] = set()

    for tid in ordered_ids:
        total_float = ls[tid] - es[tid]
        succ_starts = [es[d.successor_task_id] for d in outgoing.get(tid, []) if d.dependency_type == "FS"]
        free_float = (min(succ_starts) - ef[tid]) if succ_starts else (project_duration - ef[tid])
        is_crit = total_float == 0
        if is_crit:
            critical_ids.add(tid)

        start_cal = (project_start + timedelta(days=es[tid])) if project_start else None
        end_cal = (
            (project_start + timedelta(days=max(es[tid], ef[tid] - 1)))
            if project_start
            else None
        )
        task_metrics[tid] = {
            "task_id": tid,
            "title": task_map[tid].title,
            "duration": durations[tid],
            "early_start": es[tid],
            "early_finish": ef[tid],
            "late_start": ls[tid],
            "late_finish": lf[tid],
            "total_float": total_float,
            "free_float": max(0, free_float),
            "is_critical": is_crit,
            "projected_start": start_cal.isoformat() if start_cal else None,
            "projected_end": end_cal.isoformat() if end_cal else None,
        }

    # Preserve topological order for critical path chain
    critical_path = [
        task_metrics[tid]
        for tid in ordered_ids
        if tid in critical_ids
    ]

    projected_end_date = None
    deadline_variance = 0
    if project_start and project_duration > 0:
        projected_end_date = project_start + timedelta(days=project_duration - 1)
        if project_deadline:
            deadline_variance = (projected_end_date - project_deadline).days

    warning = None
    if cycle_info["has_cycle"]:
        warning = (
            "Circular dependencies detected; critical path excludes cyclic tasks until resolved."
        )

    return {
        "cycle_detected": cycle_info["has_cycle"],
        "warning": warning,
        "project_duration_days": project_duration,
        "projected_end_date": projected_end_date.isoformat() if projected_end_date else None,
        "deadline_variance_days": deadline_variance,
        "critical_task_ids": critical_ids,
        "critical_path": critical_path,
        "task_metrics": task_metrics,
    }



def extract_zero_float_titles(cpm_result: dict) -> list[str]:
    """Return ordered list of titles along the computed critical path."""
    return [item["title"] for item in cpm_result.get("critical_path", []) if item.get("title")]
