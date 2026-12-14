"""Downstream delay propagation and milestone impact analysis engine."""

from __future__ import annotations

from collections import defaultdict, deque
from datetime import timedelta

from extensions import db
from models.dependency import Dependency
from models.milestone import Milestone
from models.project import Project
from models.task import Task


def analyze_task_delay_impact(
    source_task: Task,
    tasks: list[Task],
    dependencies: list[Dependency],
    milestones: list[Milestone] | None = None,
    delay_days: int | None = None,
    project: Project | None = None,
) -> dict:
    """
    Simulate or measure how delaying `source_task` ripples across downstream tasks & milestones.

    Uses dependency edges and date gaps (buffer) to determine how many days of slip
    propagate to each reachable downstream task, which milestones are threatened, and
    whether the overall project deadline shifts.
    """
    milestones = milestones or []
    tasks_by_id = {t.id: t for t in tasks}
    adj: dict[int, list[Dependency]] = defaultdict(list)
    for dep in dependencies:
        if dep.predecessor_task_id in tasks_by_id and dep.successor_task_id in tasks_by_id:
            adj[dep.predecessor_task_id].append(dep)

    if delay_days is None:
        observed_delay = source_task.effective_delay_days
        applied_delay = observed_delay if observed_delay > 0 else 3
        is_simulated = observed_delay == 0
    else:
        applied_delay = max(0, int(delay_days))
        is_simulated = True

    # Propagate maximum slip downstream (cycle-safe bounded relaxation)
    slip_map: dict[int, int] = {source_task.id: applied_delay}
    hop_depth: dict[int, int] = {source_task.id: 0}
    queue = deque([source_task.id])
    visit_counts: dict[int, int] = defaultdict(int)
    max_visits = max(10, len(tasks) * 2)

    while queue:
        curr_id = queue.popleft()
        curr_task = tasks_by_id.get(curr_id)
        curr_slip = slip_map.get(curr_id, 0)
        if not curr_task or curr_slip <= 0:
            continue

        for dep in adj.get(curr_id, []):
            succ_id = dep.successor_task_id
            if succ_id == source_task.id:
                continue
            succ_task = tasks_by_id.get(succ_id)
            if not succ_task:
                continue

            # Calculate available calendar gap between predecessor and successor
            gap = 0
            dtype = (dep.dependency_type or "FS").upper()
            lag = int(dep.lag_days or 0)
            if dtype == "FS" and curr_task.due_date and succ_task.start_date:
                gap = max(0, (succ_task.start_date - curr_task.due_date).days - 1 - lag)
            elif dtype == "SS" and curr_task.start_date and succ_task.start_date:
                gap = max(0, (succ_task.start_date - curr_task.start_date).days - lag)
            elif dtype == "FF" and curr_task.due_date and succ_task.due_date:
                gap = max(0, (succ_task.due_date - curr_task.due_date).days - lag)

            propagated = max(0, curr_slip - gap)
            # Even if buffer absorbs all calendar slip, record task as downstream-reachable
            prev_best = slip_map.get(succ_id, -1)
            if propagated > prev_best or succ_id not in hop_depth:
                slip_map[succ_id] = max(prev_best, propagated)
                hop_depth[succ_id] = hop_depth.get(curr_id, 0) + 1
                visit_counts[succ_id] += 1
                if visit_counts[succ_id] <= max_visits and propagated > 0:
                    queue.append(succ_id)

    direct_ids = {d.successor_task_id for d in adj.get(source_task.id, []) if d.successor_task_id != source_task.id}

    downstream_tasks = []
    delayed_count = 0
    max_new_due = (
        source_task.due_date + timedelta(days=applied_delay)
        if source_task.due_date
        else None
    )

    for tid, depth in sorted(hop_depth.items(), key=lambda kv: (kv[1], kv[0])):
        if tid == source_task.id:
            continue
        t = tasks_by_id[tid]
        slip = max(0, slip_map.get(tid, 0))
        if slip > 0:
            delayed_count += 1
        new_start = (t.start_date + timedelta(days=slip)) if t.start_date else None
        new_due = (t.due_date + timedelta(days=slip)) if t.due_date else None
        if new_due and (max_new_due is None or new_due > max_new_due):
            max_new_due = new_due

        downstream_tasks.append(
            {
                "task": t,
                "task_id": t.id,
                "code": t.task_code,
                "title": t.title,
                "status": t.status,
                "priority": t.priority,
                "hop_distance": depth,
                "is_direct": t.id in direct_ids,
                "original_due_date": t.due_date.isoformat() if t.due_date else None,
                "projected_start_date": new_start.isoformat() if new_start else None,
                "projected_due_date": new_due.isoformat() if new_due else None,
                "slip_days": slip,
                "buffer_absorbed": slip == 0,
            }
        )

    impacted_task_ids = {source_task.id} | {
        item["task_id"] for item in downstream_tasks if item["slip_days"] > 0
    }
    task_new_due_map = {
        source_task.id: (source_task.due_date + timedelta(days=applied_delay))
        if source_task.due_date
        else None
    }
    for item in downstream_tasks:
        if item["projected_due_date"]:
            task_new_due_map[item["task_id"]] = (
                tasks_by_id[item["task_id"]].due_date + timedelta(days=item["slip_days"])
            )

    # Identify threatened milestones
    affected_milestones = []
    for ms in milestones:
        if ms.status == "achieved":
            continue
        is_hit = False
        reason = ""
        breach_days = 0

        if ms.linked_task_id and ms.linked_task_id in impacted_task_ids:
            linked_new_due = task_new_due_map.get(ms.linked_task_id)
            if linked_new_due and ms.target_date and linked_new_due > ms.target_date:
                breach_days = (linked_new_due - ms.target_date).days
                is_hit = True
                reason = f"Linked task finishes {breach_days}d after milestone target date."
            elif ms.linked_task_id == source_task.id or slip_map.get(ms.linked_task_id, 0) > 0:
                breach_days = max(0, slip_map.get(ms.linked_task_id, applied_delay))
                is_hit = True
                reason = f"Linked deliverable slips by {breach_days}d."
        elif ms.target_date and max_new_due and max_new_due > ms.target_date:
            # Check if any affected task previously finished <= target_date and now finishes > target_date
            for tid in impacted_task_ids:
                orig_due = tasks_by_id[tid].due_date
                new_due = task_new_due_map.get(tid)
                if orig_due and new_due and orig_due <= ms.target_date < new_due:
                    breach_days = max(breach_days, (new_due - ms.target_date).days)
                    is_hit = True
                    reason = (
                        f"Downstream task '{tasks_by_id[tid].title}' slips past milestone "
                        f"({ms.target_date.isoformat()}) by {breach_days}d."
                    )

        if is_hit:
            affected_milestones.append(
                {
                    "milestone": ms,
                    "milestone_id": ms.id,
                    "title": ms.title,
                    "target_date": ms.target_date.isoformat() if ms.target_date else None,
                    "breach_days": breach_days,
                    "reason": reason,
                }
            )

    deadline_impact_days = 0
    if project and project.deadline and max_new_due:
        deadline_impact_days = max(0, (max_new_due - project.deadline).days)

    if deadline_impact_days > 0 or affected_milestones or delayed_count >= 3:
        severity = "critical"
    elif delayed_count >= 1:
        severity = "high" if applied_delay >= 3 else "medium"
    else:
        severity = "low"

    return {
        "source_task": source_task,
        "source_task_id": source_task.id,
        "source_task_title": source_task.title,
        "delay_days": applied_delay,
        "is_simulated": is_simulated,
        "direct_dependents_count": len(direct_ids),
        "downstream_reachable_count": len(downstream_tasks),
        "downstream_affected_count": delayed_count,
        "downstream_tasks": downstream_tasks,
        "affected_milestones": affected_milestones,
        "affected_milestones_count": len(affected_milestones),
        "project_deadline_impact_days": deadline_impact_days,
        "max_projected_end_date": max_new_due.isoformat() if max_new_due else None,
        "severity": severity,
    }


def analyze_task_impact_by_id(task_id: int, delay_days: int | None = None) -> dict | None:
    """Load task and its project graph from DB and compute delay ripple impact."""
    task = db.session.get(Task, task_id)
    if not task:
        return None
    project = db.session.get(Project, task.project_id)
    tasks = Task.query.filter_by(project_id=task.project_id).all()
    dependencies = Dependency.query.filter_by(project_id=task.project_id).all()
    milestones = Milestone.query.filter_by(project_id=task.project_id).all()

    return analyze_task_delay_impact(
        source_task=task,
        tasks=tasks,
        dependencies=dependencies,
        milestones=milestones,
        delay_days=delay_days,
        project=project,
    )



def count_threatened_milestones(impact_report: dict) -> int:
    """Return count of project milestones whose target date is breached by simulated delay."""
    return int(impact_report.get("affected_milestones_count", len(impact_report.get("affected_milestones", []))))


def extract_high_slip_tasks(impact_report: dict, min_slip_days: int = 2) -> list[dict]:
    """Filter downstream affected tasks experiencing at least min_slip_days unabsorbed slip."""
    threshold = max(1, int(min_slip_days))
    return [
        item
        for item in impact_report.get("downstream_tasks", [])
        if not item.get("buffer_absorbed") and int(item.get("slip_days", 0)) >= threshold
    ]
