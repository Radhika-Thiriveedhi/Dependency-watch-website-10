"""Project CRUD, workspace details, and schedule timeline routes."""

from __future__ import annotations

from datetime import date, timedelta

from flask import Blueprint, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from extensions import db
from models import Dependency, Milestone, Project, Task
from models.project import VALID_PROJECT_STATUSES
from services.risk_analysis import run_project_risk_analysis
from services.schedule_analysis import analyze_project_schedule
from utils.decorators import manager_required, project_edit_required
from utils.helpers import generate_project_code
from utils.validators import validate_project_input

project_bp = Blueprint("projects", __name__)


def _parse_project_post(fallback_status: str = "active"):
    name = request.form.get("name")
    code = (request.form.get("code") or "").strip().upper()
    description = (request.form.get("description") or "").strip()
    start_raw = request.form.get("start_date")
    deadline_raw = request.form.get("deadline")
    status = request.form.get("status") or fallback_status
    errors, parsed = validate_project_input(name, start_raw, deadline_raw, status)
    return errors, parsed, code, description


@project_bp.route("/projects")
@login_required
def list_projects():
    """List all projects with live health scores and filtering."""
    search = (request.args.get("q") or "").strip().lower()
    status_filter = (request.args.get("status") or "").strip().lower()

    projects = Project.query.order_by(Project.deadline.asc(), Project.id.asc()).all()
    items = []
    for proj in projects:
        if search and search not in proj.name.lower() and search not in proj.code.lower():
            continue
        if status_filter and proj.status != status_filter:
            continue
        analysis = run_project_risk_analysis(proj.id, persist=False, sync_blocks=False)
        items.append({"project": proj, "analysis": analysis})

    return render_template(
        "projects/projects.html",
        project_items=items,
        search=search,
        status_filter=status_filter,
        statuses=VALID_PROJECT_STATUSES,
    )


@project_bp.route("/projects/add", methods=["GET", "POST"])
@login_required
@manager_required
def add_project():
    """Create a new tracked project."""
    if request.method == "POST":
        errors, parsed, code, description = _parse_project_post("active")
        if errors:
            for err in errors:
                flash(err, "danger")
            return (
                render_template(
                    "projects/add_project.html",
                    form_data=request.form,
                    statuses=VALID_PROJECT_STATUSES,
                ),
                400,
            )

        project = Project(
            name=parsed["name"],
            code=code or generate_project_code(parsed["name"]),
            description=description,
            start_date=parsed["start_date"],
            deadline=parsed["deadline"],
            status=parsed["status"],
            owner_id=current_user.id,
        )
        db.session.add(project)
        db.session.commit()

        flash(f"Project '{project.name}' created. Add tasks and link dependencies next.", "success")
        return redirect(url_for("projects.project_details", project_id=project.id))

    default_start = date.today().isoformat()
    default_deadline = (date.today() + timedelta(days=21)).isoformat()
    return render_template(
        "projects/add_project.html",
        form_data={"start_date": default_start, "deadline": default_deadline, "status": "active"},
        statuses=VALID_PROJECT_STATUSES,
    )


@project_bp.route("/projects/<int:project_id>")
@login_required
def project_details(project_id: int):
    """Detailed project workspace displaying tasks, critical path, dependencies, and risks."""
    project = db.get_or_404(Project, project_id)
    analysis = run_project_risk_analysis(project_id, persist=True, sync_blocks=True)
    tasks = Task.query.filter_by(project_id=project_id).order_by(Task.start_date, Task.id).all()
    dependencies = Dependency.query.filter_by(project_id=project_id).all()
    milestones = Milestone.query.filter_by(project_id=project_id).order_by(Milestone.target_date).all()

    return render_template(
        "projects/project_details.html",
        project=project,
        tasks=tasks,
        dependencies=dependencies,
        milestones=milestones,
        analysis=analysis,
    )


@project_bp.route("/projects/<int:project_id>/edit", methods=["GET", "POST"])
@login_required
@project_edit_required
def edit_project(project_id: int):
    """Update project dates, owner metadata, or status."""
    project = db.get_or_404(Project, project_id)

    if request.method == "POST":
        errors, parsed, code, description = _parse_project_post(project.status)
        if errors:
            for err in errors:
                flash(err, "danger")
            return (
                render_template(
                    "projects/edit_project.html",
                    project=project,
                    statuses=VALID_PROJECT_STATUSES,
                ),
                400,
            )

        project.name = parsed["name"]
        project.code = code or project.code
        project.description = description
        project.start_date = parsed["start_date"]
        project.deadline = parsed["deadline"]
        project.status = parsed["status"]
        db.session.commit()

        run_project_risk_analysis(project.id, persist=True, sync_blocks=False)
        flash(f"Updated '{project.name}'.", "success")
        return redirect(url_for("projects.project_details", project_id=project.id))

    return render_template(
        "projects/edit_project.html",
        project=project,
        statuses=VALID_PROJECT_STATUSES,
    )


@project_bp.route("/projects/<int:project_id>/delete", methods=["POST"])
@login_required
@project_edit_required
def delete_project(project_id: int):
    """Delete a project and cascade clean its tasks, dependencies, and risks."""
    project = db.get_or_404(Project, project_id)
    name = project.name
    db.session.delete(project)
    db.session.commit()
    flash(f"Project '{name}' removed.", "info")
    return redirect(url_for("projects.list_projects"))


@project_bp.route("/projects/<int:project_id>/timeline")
@login_required
def project_timeline(project_id: int):
    """Interactive planned-vs-projected Gantt timeline view for a project."""
    project = db.get_or_404(Project, project_id)
    tasks = Task.query.filter_by(project_id=project_id).order_by(Task.start_date, Task.id).all()
    dependencies = Dependency.query.filter_by(project_id=project_id).all()
    milestones = Milestone.query.filter_by(project_id=project_id).order_by(Milestone.target_date).all()
    schedule = analyze_project_schedule(project, tasks, dependencies)

    return render_template(
        "projects/project_timeline.html",
        project=project,
        tasks=tasks,
        dependencies=dependencies,
        milestones=milestones,
        schedule=schedule,
    )


@project_bp.route("/api/projects/<int:project_id>/timeline")
@login_required
def api_project_timeline(project_id: int):
    """JSON schedule feed consumed by timeline.js."""
    project = db.get_or_404(Project, project_id)
    tasks = Task.query.filter_by(project_id=project_id).order_by(Task.start_date, Task.id).all()
    dependencies = Dependency.query.filter_by(project_id=project_id).all()
    milestones = Milestone.query.filter_by(project_id=project_id).order_by(Milestone.target_date).all()
    schedule = analyze_project_schedule(project, tasks, dependencies)

    return jsonify(
        {
            "project": project.to_dict(),
            "planned_deadline": schedule["planned_deadline"],
            "forecast_completion_date": schedule["forecast_completion_date"],
            "deadline_slip_days": schedule["deadline_slip_days"],
            "timeline_items": schedule["timeline_items"],
            "conflicts": schedule["conflicts"],
            "milestones": [m.to_dict() for m in milestones],
        }
    )



@project_bp.route("/api/projects/<int:project_id>/summary")
@login_required
def api_project_summary(project_id: int):
    """Return concise project metrics, completion rate, and risk summary as JSON."""
    project = db.get_or_404(Project, project_id)
    analysis = run_project_risk_analysis(project.id, persist=False, sync_blocks=False)
    return jsonify(
        {
            "project": project.to_dict(),
            "health_score": analysis["health_score"],
            "overall_risk_level": analysis["overall_risk_level"],
            "risk_count": analysis["risk_count"],
            "blocked_count": len(analysis["blocked_tasks"]),
            "forecast_completion_date": analysis["schedule"]["forecast_completion_date"],
            "deadline_slip_days": analysis["schedule"]["deadline_slip_days"],
        }
    )



@project_bp.route("/api/projects/<int:project_id>/timeline-summary")
@login_required
def api_project_timeline_summary(project_id: int):
    """Return project critical vs buffered task float distribution as JSON."""
    project = db.get_or_404(Project, project_id)
    tasks = Task.query.filter_by(project_id=project.id).all()
    deps = Dependency.query.filter_by(project_id=project.id).all()
    sched = analyze_project_schedule(project, tasks, deps)
    from services.schedule_analysis import summarize_project_float_buffers

    return jsonify(
        {
            "project_id": project.id,
            "forecast_completion_date": sched["forecast_completion_date"],
            "deadline_slip_days": sched["deadline_slip_days"],
            "float_buffers": summarize_project_float_buffers(sched["critical_path"]),
        }
    )



@project_bp.route("/api/critical-path/<int:project_id>")
@login_required
def api_project_critical_path(project_id: int):
    """Return computed critical path tasks and duration days for project_id."""
    project = db.get_or_404(Project, project_id)
    analysis = run_project_risk_analysis(project.id, persist=False, sync_blocks=False)
    cp = analysis["critical_path"]
    return jsonify(
        {
            "project_id": project.id,
            "project_code": project.code,
            "project_duration_days": cp.get("project_duration_days", 0),
            "critical_path": cp.get("critical_path", []),
        }
    )
