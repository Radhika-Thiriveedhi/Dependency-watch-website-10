"""Risk radar, blocked task explorer, and delay impact simulation routes."""

from __future__ import annotations

from flask import Blueprint, flash, jsonify, redirect, render_template, request, url_for
from flask_login import login_required

from extensions import db
from models.project import Project
from models.risk import Risk
from models.task import Task
from services.impact_analysis import analyze_task_impact_by_id
from services.risk_analysis import run_project_risk_analysis
from utils.helpers import safe_int

risk_bp = Blueprint("risks", __name__)


@risk_bp.route("/risks")
@risk_bp.route("/risks/project/<int:project_id>")
@login_required
def risk_dashboard(project_id: int | None = None):
    """Project-level or portfolio-level Dependency Risk Analysis dashboard."""
    projects = Project.query.order_by(Project.name).all()
    selected_project_id = project_id or safe_int(request.args.get("project_id"))

    if not projects:
        return render_template(
            "risks/risk_dashboard.html",
            projects=[],
            selected_project=None,
            analysis=None,
            risk_records=[],
        )

    target_project_id = selected_project_id or projects[0].id
    selected_project = db.get_or_404(Project, target_project_id)
    analysis = run_project_risk_analysis(selected_project.id, persist=True, sync_blocks=True)
    risk_records = (
        Risk.query.filter_by(project_id=selected_project.id)
        .order_by(Risk.is_resolved.asc(), Risk.impact_score.desc())
        .all()
    )

    return render_template(
        "risks/risk_dashboard.html",
        projects=projects,
        selected_project=selected_project,
        analysis=analysis,
        risk_records=risk_records,
    )


@risk_bp.route("/risks/scan/<int:project_id>", methods=["POST"])
@login_required
def scan_project_risks(project_id: int):
    """Trigger immediate dependency & risk re-scan with notification dispatch."""
    project = db.get_or_404(Project, project_id)
    analysis = run_project_risk_analysis(project.id, persist=True, sync_blocks=True, notify=True)
    flash(
        f"Risk scan complete for '{project.name}': Health {analysis['health_score']}/100, "
        f"{analysis['risk_count']} active finding(s).",
        "info",
    )
    return redirect(request.referrer or url_for("risks.risk_dashboard", project_id=project.id))


@risk_bp.route("/risks/<int:risk_id>")
@login_required
def risk_details(risk_id: int):
    """Inspect a specific detected risk and its downstream task impact."""
    risk = db.get_or_404(Risk, risk_id)
    impact = analyze_task_impact_by_id(risk.task_id) if risk.task_id else None
    return render_template("risks/risk_details.html", risk=risk, impact=impact)


@risk_bp.route("/risks/<int:risk_id>/resolve", methods=["POST"])
@login_required
def toggle_risk_resolved(risk_id: int):
    """Mark a risk finding resolved or reopen it."""
    risk = db.get_or_404(Risk, risk_id)
    risk.is_resolved = not risk.is_resolved
    db.session.commit()
    state = "resolved" if risk.is_resolved else "reopened"
    flash(f"Risk #{risk.id} marked as {state}.", "success")
    return redirect(request.referrer or url_for("risks.risk_details", risk_id=risk.id))


@risk_bp.route("/risks/blocked")
@risk_bp.route("/risks/project/<int:project_id>/blocked")
@login_required
def blocked_tasks(project_id: int | None = None):
    """Dedicated explorer listing all dependency-blocked tasks and their upstream blockers."""
    projects = Project.query.order_by(Project.name).all()
    selected_project_id = project_id or safe_int(request.args.get("project_id"))

    blocked_entries = []
    target_projects = (
        [db.get_or_404(Project, selected_project_id)] if selected_project_id else projects
    )
    for proj in target_projects:
        analysis = run_project_risk_analysis(proj.id, persist=False, sync_blocks=False)
        for item in analysis["blocked_tasks"]:
            blocked_entries.append({**item, "project": proj})

    return render_template(
        "risks/blocked_tasks.html",
        projects=projects,
        selected_project_id=selected_project_id,
        blocked_entries=blocked_entries,
    )


@risk_bp.route("/risks/impact")
@risk_bp.route("/risks/impact/<int:task_id>")
@login_required
def impact_analysis(task_id: int | None = None):
    """Interactive What-If Delay & Downstream Blast Radius Simulator."""
    projects = Project.query.order_by(Project.name).all()
    selected_project_id = safe_int(request.args.get("project_id"))
    delay_days = safe_int(request.args.get("delay_days"), 4)
    if delay_days is None or delay_days < 0:
        delay_days = 4

    target_task = None
    if task_id:
        target_task = db.get_or_404(Task, task_id)
        selected_project_id = target_task.project_id
    elif selected_project_id:
        target_task = Task.query.filter_by(project_id=selected_project_id).order_by(Task.start_date, Task.id).first()
    else:
        target_task = Task.query.order_by(Task.project_id, Task.start_date, Task.id).first()
        if target_task:
            selected_project_id = target_task.project_id

    project_tasks = (
        Task.query.filter_by(project_id=selected_project_id).order_by(Task.start_date, Task.id).all()
        if selected_project_id
        else []
    )
    impact = analyze_task_impact_by_id(target_task.id, delay_days=delay_days) if target_task else None

    return render_template(
        "risks/impact_analysis.html",
        projects=projects,
        selected_project_id=selected_project_id,
        project_tasks=project_tasks,
        target_task=target_task,
        delay_days=delay_days,
        impact=impact,
    )


@risk_bp.route("/api/risks/impact/<int:task_id>")
@login_required
def api_impact_analysis(task_id: int):
    """JSON delay impact simulation endpoint for risk_analysis.js."""
    delay_days = safe_int(request.args.get("delay_days"))
    impact = analyze_task_impact_by_id(task_id, delay_days=delay_days)
    if not impact:
        return jsonify({"error": "Task not found"}), 404

    return jsonify(
        {
            "source_task_id": impact["source_task_id"],
            "source_task_title": impact["source_task_title"],
            "delay_days": impact["delay_days"],
            "direct_dependents_count": impact["direct_dependents_count"],
            "downstream_reachable_count": impact["downstream_reachable_count"],
            "downstream_affected_count": impact["downstream_affected_count"],
            "affected_milestones_count": impact["affected_milestones_count"],
            "project_deadline_impact_days": impact["project_deadline_impact_days"],
            "max_projected_end_date": impact["max_projected_end_date"],
            "severity": impact["severity"],
            "downstream_tasks": [
                {
                    "task_id": d["task_id"],
                    "code": d["code"],
                    "title": d["title"],
                    "status": d["status"],
                    "hop_distance": d["hop_distance"],
                    "is_direct": d["is_direct"],
                    "original_due_date": d["original_due_date"],
                    "projected_due_date": d["projected_due_date"],
                    "slip_days": d["slip_days"],
                    "buffer_absorbed": d["buffer_absorbed"],
                }
                for d in impact["downstream_tasks"]
            ],
            "affected_milestones": [
                {
                    "milestone_id": m["milestone_id"],
                    "title": m["title"],
                    "target_date": m["target_date"],
                    "breach_days": m["breach_days"],
                    "reason": m["reason"],
                }
                for m in impact["affected_milestones"]
            ],
        }
    )



@risk_bp.route("/api/risks/project/<int:project_id>")
@login_required
def api_project_risks(project_id: int):
    """Return full risk analysis summary, bottlenecks, and cycles for project_id."""
    project = db.get_or_404(Project, project_id)
    analysis = run_project_risk_analysis(project.id, persist=False, sync_blocks=False)
    return jsonify(
        {
            "project_id": project.id,
            "project_code": project.code,
            "health_score": analysis["health_score"],
            "overall_risk_level": analysis["overall_risk_level"],
            "risk_count": analysis["risk_count"],
            "critical_count": analysis["critical_count"],
            "high_count": analysis["high_count"],
            "has_cycle": analysis["cycles"]["has_cycle"],
            "risks": analysis["risks"],
        }
    )



@risk_bp.route("/api/risks/portfolio-ranking")
@login_required
def api_portfolio_ranking():
    """Return projects ordered by urgency (lowest health score first)."""
    from services.risk_analysis import rank_top_risk_projects

    limit = safe_int(request.args.get("limit"), 5) or 5
    summaries = []
    for proj in Project.query.all():
        a = run_project_risk_analysis(proj.id, persist=False, sync_blocks=False)
        summaries.append(
            {
                "project_id": proj.id,
                "code": proj.code,
                "name": proj.name,
                "health_score": a["health_score"],
                "risk_count": a["risk_count"],
                "overall_risk_level": a["overall_risk_level"],
            }
        )
    return jsonify({"projects": rank_top_risk_projects(summaries, limit=limit)})



@risk_bp.route("/api/bottlenecks")
@login_required
def api_portfolio_bottlenecks():
    """Return high fan-out bottleneck tasks detected across projects."""
    from services.risk_analysis import summarize_bottleneck_exposure

    project_id = safe_int(request.args.get("project_id"))
    projs = [db.get_or_404(Project, project_id)] if project_id else Project.query.all()
    items = []
    for p in projs:
        a = run_project_risk_analysis(p.id, persist=False, sync_blocks=False)
        for bn in a.get("bottlenecks", []):
            task_obj = bn.get("task")
            items.append(
                {
                    "project_id": p.id,
                    "project_code": p.code,
                    "task_id": task_obj.id if task_obj else None,
                    "task_title": task_obj.title if task_obj else None,
                    "downstream_count": bn.get("downstream_count", bn.get("fan_out", 0)),
                }
            )
    summary = summarize_bottleneck_exposure(items)
    return jsonify({"summary": summary, "bottlenecks": items})
