"""Dependency Risk Analysis Engine combining cycles, blocks, bottlenecks, and schedule threats."""

from __future__ import annotations

from datetime import date

from extensions import db
from models.dependency import Dependency
from models.milestone import Milestone
from models.project import Project
from models.risk import Risk
from models.task import Task
from services.cycle_detection import detect_cycles
from services.dependency_engine import (
    evaluate_task_prerequisites,
    get_task_dependents,
    sync_project_block_statuses,
)
from services.notification_service import emit_project_risk_notifications
from services.schedule_analysis import analyze_project_schedule

PRIORITY_WEIGHT = {
    "low": 1.0,
    "medium": 1.25,
    "high": 1.5,
    "critical": 1.8,
}


def _score_to_level(score: float) -> str:
    if score >= 80:
        return "critical"
    if score >= 55:
        return "high"
    if score >= 30:
        return "medium"
    return "low"


def analyze_project_risks(
    project: Project,
    tasks: list[Task],
    dependencies: list[Dependency],
    milestones: list[Milestone] | None = None,
) -> dict:
    """
    Execute full DependencyWatch risk detection across a project's dependency network.

    Identifies:
    - Circular dependencies
    - Blocked tasks awaiting upstream predecessors
    - Bottleneck tasks with high downstream fan-out
    - Overdue deliverables multiplied by downstream exposure
    - Zero-slack critical path risks
    - Schedule conflicts and threatened milestones
    """
    milestones = milestones or []
    tasks_by_id = {t.id: t for t in tasks}
    cycle_info = detect_cycles(tasks, dependencies)
    schedule_info = analyze_project_schedule(project, tasks, dependencies)
    cpm = schedule_info["critical_path"]
    critical_ids = cpm.get("critical_task_ids", set())

    risks: list[dict] = []
    task_risk_map: dict[int, dict] = {
        t.id: {"score": 0.0, "level": "low", "reasons": []} for t in tasks
    }
    bottlenecks: list[dict] = []
    blocked_tasks: list[dict] = []
    overdue_tasks: list[dict] = []

    def add_risk(
        task_id: int | None,
        risk_type: str,
        impact_score: float,
        description: str,
        mitigation_hint: str,
        reason_tag: str | None = None,
    ) -> None:
        clamped = round(min(100.0, max(5.0, impact_score)), 1)
        level = _score_to_level(clamped)
        risks.append(
            {
                "task_id": task_id,
                "risk_type": risk_type,
                "risk_level": level,
                "description": description,
                "impact_score": clamped,
                "mitigation_hint": mitigation_hint,
            }
        )
        if task_id and task_id in task_risk_map:
            current_score = task_risk_map[task_id]["score"]
            # Combine scores without exceeding 100
            new_score = max(current_score, clamped)
            if current_score > 0:
                new_score = min(100.0, max(current_score, clamped) + min(current_score, clamped) * 0.2)
            task_risk_map[task_id]["score"] = round(new_score, 1)
            task_risk_map[task_id]["level"] = _score_to_level(new_score)
            if reason_tag:
                task_risk_map[task_id]["reasons"].append(reason_tag)

    # 1. Circular Dependencies
    if cycle_info["has_cycle"]:
        for cycle in cycle_info["cycles"]:
            first_tid = cycle["task_ids"][0] if cycle["task_ids"] else None
            add_risk(
                task_id=first_tid,
                risk_type="circular_dependency",
                impact_score=96.0,
                description=f"Impossible task loop detected: {cycle['description']}.",
                mitigation_hint="Break at least one edge in this loop or split shared deliverable into two phases.",
                reason_tag="Circular dependency loop",
            )
            for tid in set(cycle["task_ids"]):
                if tid != first_tid and tid in task_risk_map:
                    task_risk_map[tid]["score"] = max(task_risk_map[tid]["score"], 92.0)
                    task_risk_map[tid]["level"] = "critical"
                    task_risk_map[tid]["reasons"].append("Inside circular loop")

    # 2. Per-Task Inspection: Blocked, Bottleneck, Overdue, Critical Path
    for task in tasks:
        dep_eval = evaluate_task_prerequisites(task, tasks_by_id, dependencies)
        dependents_info = get_task_dependents(task.id, dependencies)
        direct_count = len(dependents_info["direct_ids"])
        transitive_count = len(dependents_info["transitive_ids"])
        p_weight = PRIORITY_WEIGHT.get(task.priority, 1.0)
        is_crit = task.id in critical_ids

        # Blocked check
        if task.status != "completed" and (task.status == "blocked" or dep_eval["is_blocked"]):
            blocker_names = [b["task"].title for b in dep_eval["blocking_prerequisites"]]
            blocked_tasks.append(
                {
                    "task": task,
                    "blocking_predecessors": dep_eval["blocking_prerequisites"],
                    "downstream_count": transitive_count,
                }
            )
            score = (48.0 + min(25.0, transitive_count * 8.0) + (14.0 if is_crit else 0.0)) * min(1.25, p_weight)
            blocker_text = (
                f"Blocked waiting on: {', '.join(blocker_names)}."
                if blocker_names
                else "Marked blocked and requires intervention."
            )
            add_risk(
                task_id=task.id,
                risk_type="blocked_task",
                impact_score=score,
                description=f"'{task.title}' cannot proceed. {blocker_text}",
                mitigation_hint="Prioritize completing upstream prerequisites or switch dependency to Start-to-Start if parallelizable.",
                reason_tag="Blocked by upstream tasks",
            )

        # Bottleneck check (active/incomplete task with high downstream fan-out)
        if task.status != "completed" and (direct_count >= 2 or transitive_count >= 3):
            bottlenecks.append(
                {
                    "task": task,
                    "direct_dependents": direct_count,
                    "transitive_dependents": transitive_count,
                    "is_critical": is_crit,
                }
            )
            score = (42.0 + direct_count * 10.0 + transitive_count * 5.0 + (12.0 if is_crit else 0.0))
            if task.is_overdue:
                score += 18.0
            add_risk(
                task_id=task.id,
                risk_type="bottleneck",
                impact_score=score,
                description=(
                    f"'{task.title}' is a bottleneck with {direct_count} direct and "
                    f"{transitive_count} total downstream tasks depending on it."
                ),
                mitigation_hint="Assign backup capacity or break into incremental handoff milestones to reduce fan-out.",
                reason_tag=f"Bottleneck ({transitive_count} downstream)",
            )

        # Overdue / Delay check
        if task.status != "completed" and (task.is_overdue or (task.estimated_delay_days or 0) > 0):
            delay_days = task.effective_delay_days
            overdue_tasks.append({"task": task, "delay_days": delay_days})
            score = min(98.0, (44.0 + delay_days * 7.0 + transitive_count * 7.0 + (15.0 if is_crit else 0.0)))
            add_risk(
                task_id=task.id,
                risk_type="overdue",
                impact_score=score,
                description=(
                    f"'{task.title}' is delayed by {delay_days}d, exposing "
                    f"{transitive_count} downstream task(s)."
                ),
                mitigation_hint="Rebalance workload, descope non-essential work, or adjust downstream start windows.",
                reason_tag=f"Delayed {delay_days}d",
            )

        # Critical Path exposure for incomplete high/critical tasks
        if task.status != "completed" and is_crit and (direct_count > 0 or task.priority in ("high", "critical")):
            add_risk(
                task_id=task.id,
                risk_type="critical_path",
                impact_score=46.0 if task.priority in ("high", "critical") else 34.0,
                description=(
                    f"'{task.title}' sits on the zero-slack Critical Path — any 1-day slip shifts project delivery."
                ),
                mitigation_hint="Monitor daily progress and protect assignee focus from unplanned interruptions.",
                reason_tag="Zero-float critical path",
            )

    # 3. Schedule Conflicts
    for conflict in schedule_info["conflicts"]:
        score = 64.0 if conflict["severity"] == "high" else 42.0
        add_risk(
            task_id=conflict.get("task_id"),
            risk_type="schedule_conflict",
            impact_score=score,
            description=conflict["description"],
            mitigation_hint="Align task start/due dates with dependency order and project deadline.",
            reason_tag="Schedule conflict",
        )

    # 4. Milestone Threats
    forecast_str = schedule_info.get("forecast_completion_date")
    forecast_dt = date.fromisoformat(forecast_str) if forecast_str else None

    for ms in milestones:
        if ms.status == "achieved":
            continue
        threatened = False
        reason = ""
        score = 62.0
        if ms.linked_task and ms.linked_task.status != "completed":
            lt = ms.linked_task
            eff_due = lt.due_date
            if eff_due and lt.effective_delay_days > 0:
                from datetime import timedelta

                eff_due = eff_due + timedelta(days=lt.effective_delay_days)
            if eff_due and ms.target_date and eff_due > ms.target_date:
                diff = (eff_due - ms.target_date).days
                threatened = True
                score = min(95.0, 65.0 + diff * 6.0)
                reason = f"Milestone '{ms.title}' is threatened by '{lt.title}' finishing {diff}d late."
            elif lt.status == "blocked":
                threatened = True
                score = 72.0
                reason = f"Milestone '{ms.title}' depends on blocked task '{lt.title}'."
        elif ms.target_date and ms.target_date < date.today():
            threatened = True
            score = 84.0
            reason = f"Milestone '{ms.title}' passed target date ({ms.target_date.isoformat()}) without completion."
        elif ms.target_date and forecast_dt and project.deadline and ms.target_date == project.deadline and forecast_dt > ms.target_date:
            diff = (forecast_dt - ms.target_date).days
            threatened = True
            score = min(92.0, 68.0 + diff * 5.0)
            reason = f"Milestone '{ms.title}' is forecast to slip by {diff}d."

        if threatened:
            add_risk(
                task_id=ms.linked_task_id,
                risk_type="milestone_threat",
                impact_score=score,
                description=reason,
                mitigation_hint="Expedite prerequisite deliverables or renegotiate milestone scope.",
                reason_tag="Milestone at risk",
            )

    # Sort risks highest impact first
    risks.sort(key=lambda r: r["impact_score"], reverse=True)
    bottlenecks.sort(key=lambda b: (b["transitive_dependents"], b["direct_dependents"]), reverse=True)

    # Project Health Index (100 = healthy, decreases with critical/high risks & deadline slip)
    penalty = 0.0
    if cycle_info["has_cycle"]:
        penalty += 32.0
    penalty += min(28.0, schedule_info["deadline_slip_days"] * 4.5)
    for r in risks:
        if r["risk_level"] == "critical":
            penalty += 11.0
        elif r["risk_level"] == "high":
            penalty += 6.5
        elif r["risk_level"] == "medium":
            penalty += 3.0
    health_score = round(max(5.0, min(100.0, 100.0 - penalty)))

    if cycle_info["has_cycle"] or any(r["risk_level"] == "critical" for r in risks):
        overall_level = "critical"
    elif any(r["risk_level"] == "high" for r in risks) or schedule_info["deadline_slip_days"] > 0:
        overall_level = "high"
    elif risks:
        overall_level = "medium"
    else:
        overall_level = "low"

    return {
        "project_id": project.id,
        "health_score": health_score,
        "overall_risk_level": overall_level,
        "risks": risks,
        "risk_count": len(risks),
        "critical_count": sum(1 for r in risks if r["risk_level"] == "critical"),
        "high_count": sum(1 for r in risks if r["risk_level"] == "high"),
        "medium_count": sum(1 for r in risks if r["risk_level"] == "medium"),
        "low_count": sum(1 for r in risks if r["risk_level"] == "low"),
        "task_risk_map": task_risk_map,
        "bottlenecks": bottlenecks,
        "blocked_tasks": blocked_tasks,
        "overdue_tasks": overdue_tasks,
        "cycles": cycle_info,
        "schedule": schedule_info,
        "critical_path": cpm,
    }


def run_project_risk_analysis(
    project_id: int,
    persist: bool = True,
    sync_blocks: bool = True,
    notify: bool = False,
) -> dict | None:
    """
    Run full dependency & risk evaluation on a project and persist active Risk records.
    """
    project = db.session.get(Project, project_id)
    if not project:
        return None

    if sync_blocks:
        sync_project_block_statuses(project_id, commit=True)

    tasks = Task.query.filter_by(project_id=project_id).all()
    dependencies = Dependency.query.filter_by(project_id=project_id).all()
    milestones = Milestone.query.filter_by(project_id=project_id).all()

    result = analyze_project_risks(project, tasks, dependencies, milestones)

    if persist:
        # Reconcile Risk rows in place so IDs and user-resolved flags stay stable across scans
        existing_risks = Risk.query.filter_by(project_id=project_id).all()
        existing_by_key: dict[tuple[str, int | None], list[Risk]] = {}
        for er in existing_risks:
            existing_by_key.setdefault((er.risk_type, er.task_id), []).append(er)

        matched_ids: set[int] = set()
        for item in result["risks"]:
            key = (item["risk_type"], item["task_id"])
            candidates = existing_by_key.get(key, [])
            match = None
            for cand in candidates:
                if cand.id not in matched_ids:
                    match = cand
                    break

            if match:
                matched_ids.add(match.id)
                match.risk_level = item["risk_level"]
                match.description = item["description"]
                match.impact_score = item["impact_score"]
                match.mitigation_hint = item["mitigation_hint"]
            else:
                new_risk = Risk(
                    project_id=project_id,
                    task_id=item["task_id"],
                    risk_type=item["risk_type"],
                    risk_level=item["risk_level"],
                    description=item["description"],
                    impact_score=item["impact_score"],
                    mitigation_hint=item["mitigation_hint"],
                    is_resolved=False,
                )
                db.session.add(new_risk)

        for er in existing_risks:
            if er.id not in matched_ids and not er.is_resolved:
                db.session.delete(er)

        # Auto-sync milestone 'at_risk' / 'on_track' state where appropriate
        forecast_str = result["schedule"].get("forecast_completion_date")
        forecast_dt = date.fromisoformat(forecast_str) if forecast_str else None
        threatened_titles = {
            r["description"]
            for r in result["risks"]
            if r["risk_type"] == "milestone_threat"
        }
        for ms in milestones:
            if ms.status in ("achieved", "missed"):
                continue
            is_threatened = any(f"'{ms.title}'" in desc for desc in threatened_titles)
            if is_threatened:
                ms.status = "at_risk"
            elif forecast_dt and ms.target_date and ms.target_date >= date.today():
                ms.status = "on_track"

        # Update project operational status unless explicitly completed or on hold
        if project.status not in ("completed", "on_hold"):
            if tasks and all(t.status == "completed" for t in tasks):
                project.status = "completed"
            elif result["overall_risk_level"] in ("critical", "high"):
                project.status = "at_risk"
            else:
                project.status = "active"

        db.session.commit()

        if notify:
            emit_project_risk_notifications(project, result)

    return result



def build_portfolio_risk_digest(project_analyses: list[dict]) -> dict:
    """Summarize total risks, critical counts, and average health across project analyses."""
    if not project_analyses:
        return {
            "project_count": 0,
            "avg_health_score": 100,
            "total_risks": 0,
            "critical_risks": 0,
            "blocked_total": 0,
        }
    total_health = sum(int(item.get("health_score", 100)) for item in project_analyses)
    return {
        "project_count": len(project_analyses),
        "avg_health_score": round(total_health / len(project_analyses)),
        "total_risks": sum(int(item.get("risk_count", 0)) for item in project_analyses),
        "critical_risks": sum(int(item.get("critical_count", 0)) for item in project_analyses),
        "blocked_total": sum(len(item.get("blocked_tasks", [])) for item in project_analyses),
    }



def rank_top_risk_projects(project_summaries: list[dict], limit: int = 5) -> list[dict]:
    """Sort project summaries ascending by health score (highest exposure first)."""
    capped = max(1, min(int(limit), 25))
    return sorted(project_summaries, key=lambda x: int(x.get("health_score", 100)))[:capped]



def classify_health_grade(health_score: int | float) -> str:
    """Map numeric health score (0-100) into an executive letter grade (A-F)."""
    score = float(health_score)
    if score >= 90:
        return "A"
    if score >= 75:
        return "B"
    if score >= 60:
        return "C"
    if score >= 45:
        return "D"
    return "F"



def summarize_bottleneck_exposure(bottlenecks: list[dict]) -> dict:
    """Summarize total bottleneck tasks and max downstream dependents reached."""
    if not bottlenecks:
        return {"bottleneck_count": 0, "max_downstream": 0, "critical_bottlenecks": 0}
    max_ds = max(int(b.get("downstream_count", b.get("fan_out", 0))) for b in bottlenecks)
    crit = sum(1 for b in bottlenecks if b.get("priority") == "critical" or b.get("is_critical"))
    return {"bottleneck_count": len(bottlenecks), "max_downstream": max_ds, "critical_bottlenecks": crit}
