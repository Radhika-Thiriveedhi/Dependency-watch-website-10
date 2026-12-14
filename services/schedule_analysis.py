"""Schedule comparison engine for detecting timeline conflicts and deadline slips."""

from __future__ import annotations

from datetime import date, timedelta

from models.dependency import Dependency
from models.project import Project
from models.task import Task
from services.critical_path import compute_critical_path
from services.dependency_engine import task_to_payload_base


def analyze_project_schedule(
    project: Project,
    tasks: list[Task],
    dependencies: list[Dependency],
) -> dict:
    """
    Compare planned task schedules against dependency sequence and project deadlines.

    Identifies sequence violations, overdue tasks, duration mismatches, and
    completion forecast slip.
    """
    cpm = compute_critical_path(
        tasks,
        dependencies,
        project_start=project.start_date,
        project_deadline=project.deadline,
    )
    tasks_by_id = {t.id: t for t in tasks}
    conflicts: list[dict] = []

    # 1. Dependency date alignment conflicts
    for dep in dependencies:
        pred = tasks_by_id.get(dep.predecessor_task_id)
        succ = tasks_by_id.get(dep.successor_task_id)
        if not pred or not succ or not pred.due_date or not succ.start_date:
            continue

        lag = int(dep.lag_days or 0)
        if dep.dependency_type == "FS":
            min_allowed_start = pred.due_date + timedelta(days=lag)
            if succ.start_date < min_allowed_start:
                overlap_days = (min_allowed_start - succ.start_date).days
                conflicts.append(
                    {
                        "type": "sequence_overlap",
                        "task_id": succ.id,
                        "task_title": succ.title,
                        "related_task_id": pred.id,
                        "related_task_title": pred.title,
                        "severity": "high" if overlap_days >= 3 else "medium",
                        "description": (
                            f"'{succ.title}' is scheduled to start {overlap_days}d before "
                            f"its prerequisite '{pred.title}' finishes."
                        ),
                    }
                )
        elif dep.dependency_type == "SS" and pred.start_date and succ.start_date < pred.start_date:
            diff = (pred.start_date - succ.start_date).days
            conflicts.append(
                {
                    "type": "start_order_conflict",
                    "task_id": succ.id,
                    "task_title": succ.title,
                    "related_task_id": pred.id,
                    "related_task_title": pred.title,
                    "severity": "medium",
                    "description": (
                        f"'{succ.title}' starts {diff}d before '{pred.title}' in a Start-to-Start link."
                    ),
                }
            )

    # 2. Task deadline & duration anomalies
    max_projected_due = project.start_date
    overdue_tasks: list[Task] = []

    for task in tasks:
        if task.is_overdue:
            overdue_tasks.append(task)

        if task.start_date and task.due_date:
            span = (task.due_date - task.start_date).days + 1
            if span < max(1, int(task.duration or 1)):
                conflicts.append(
                    {
                        "type": "compressed_window",
                        "task_id": task.id,
                        "task_title": task.title,
                        "related_task_id": None,
                        "related_task_title": None,
                        "severity": "medium",
                        "description": (
                            f"'{task.title}' requires {task.duration}d effort inside a {span}d calendar window."
                        ),
                    }
                )

            effective_due = task.due_date + timedelta(days=task.effective_delay_days)
            if max_projected_due is None or effective_due > max_projected_due:
                max_projected_due = effective_due

            if project.deadline and task.due_date > project.deadline and task.status != "completed":
                over_days = (task.due_date - project.deadline).days
                conflicts.append(
                    {
                        "type": "exceeds_project_deadline",
                        "task_id": task.id,
                        "task_title": task.title,
                        "related_task_id": None,
                        "related_task_title": None,
                        "severity": "high",
                        "description": (
                            f"'{task.title}' is due {over_days}d after the project deadline ({project.deadline.isoformat()})."
                        ),
                    }
                )

    cpm_end = (
        date.fromisoformat(cpm["projected_end_date"])
        if cpm.get("projected_end_date")
        else project.deadline
    )
    forecast_end = max(d for d in (cpm_end, max_projected_due) if d is not None)
    slip_days = (forecast_end - project.deadline).days if (forecast_end and project.deadline) else 0

    # 3. Timeline bars payload for JS Gantt chart
    timeline_items = []
    for task in sorted(tasks, key=lambda t: (t.start_date or date.today(), t.id)):
        metrics = cpm["task_metrics"].get(task.id, {})
        delay = task.effective_delay_days
        proj_end = (
            (task.due_date + timedelta(days=delay))
            if task.due_date
            else None
        )
        item = task_to_payload_base(task)
        item.update(
            {
                "projected_end": proj_end.isoformat() if proj_end else None,
                "delay_days": delay,
                "is_critical": metrics.get("is_critical", False),
                "total_float": metrics.get("total_float", 0),
            }
        )
        timeline_items.append(item)

    return {
        "planned_deadline": project.deadline.isoformat() if project.deadline else None,
        "forecast_completion_date": forecast_end.isoformat() if forecast_end else None,
        "deadline_slip_days": max(0, slip_days),
        "ahead_days": max(0, -slip_days),
        "conflicts": conflicts,
        "conflict_count": len(conflicts),
        "overdue_count": len(overdue_tasks),
        "overdue_tasks": overdue_tasks,
        "critical_path": cpm,
        "timeline_items": timeline_items,
    }



def summarize_project_float_buffers(cpm_result: dict) -> dict:
    """Partition tasks into zero-float critical items vs buffered tasks."""
    metrics = cpm_result.get("task_metrics", {})
    critical = sum(1 for m in metrics.values() if m.get("is_critical"))
    buffered = max(0, len(metrics) - critical)
    max_float = max((int(m.get("total_float", 0)) for m in metrics.values()), default=0)
    return {"critical_count": critical, "buffered_count": buffered, "max_float_days": max_float}



def build_milestone_readiness_scoreboard(milestones: list) -> dict:
    """Compute delivery readiness breakdown and completion percentage across milestones."""
    total = len(milestones)
    if total == 0:
        return {"total": 0, "achieved": 0, "at_risk": 0, "missed": 0, "readiness_pct": 100}
    achieved = sum(1 for m in milestones if m.status == "achieved")
    at_risk = sum(1 for m in milestones if m.status == "at_risk")
    missed = sum(1 for m in milestones if m.status == "missed")
    readiness = round((achieved / total) * 100)
    return {
        "total": total,
        "achieved": achieved,
        "at_risk": at_risk,
        "missed": missed,
        "readiness_pct": readiness,
    }



def list_overdue_tasks_priority(tasks: list[Task], limit: int = 10) -> list[dict]:
    """Return serialized overdue tasks ordered by effective delay severity."""
    capped = max(1, min(int(limit), 50))
    overdue = [t for t in tasks if t.is_overdue]
    overdue.sort(key=lambda t: t.effective_delay_days, reverse=True)
    return [
        {
            "task_id": t.id,
            "code": t.task_code,
            "title": t.title,
            "project_id": t.project_id,
            "days_overdue": t.days_overdue,
            "effective_delay_days": t.effective_delay_days,
            "priority": t.priority,
        }
        for t in overdue[:capped]
    ]
