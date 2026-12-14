"""Milestone tracking and creation routes."""

from __future__ import annotations

from datetime import date, timedelta

from flask import Blueprint, flash, jsonify, redirect, render_template, request, url_for
from flask_login import login_required

from extensions import db
from models.milestone import VALID_MILESTONE_STATUSES, Milestone
from models.project import Project
from models.task import Task
from services.risk_analysis import run_project_risk_analysis
from utils.helpers import safe_int
from utils.validators import validate_milestone_input

milestone_bp = Blueprint("milestones", __name__)


@milestone_bp.route("/milestones")
@milestone_bp.route("/projects/<int:project_id>/milestones")
@login_required
def list_milestones(project_id: int | None = None):
    """Display project milestones and risk alignment status."""
    projects = Project.query.order_by(Project.name).all()
    selected_project_id = project_id or safe_int(request.args.get("project_id"))

    query = Milestone.query
    if selected_project_id:
        query = query.filter_by(project_id=selected_project_id)
    milestones = query.order_by(Milestone.target_date.asc(), Milestone.id.asc()).all()

    return render_template(
        "milestones/milestones.html",
        milestones=milestones,
        projects=projects,
        selected_project_id=selected_project_id,
        statuses=VALID_MILESTONE_STATUSES,
    )


@milestone_bp.route("/milestones/add", methods=["GET", "POST"])
@milestone_bp.route("/projects/<int:project_id>/milestones/add", methods=["GET", "POST"])
@login_required
def add_milestone(project_id: int | None = None):
    """Create a project delivery milestone optionally linked to a key deliverable task."""
    projects = Project.query.order_by(Project.name).all()
    if not projects:
        flash("Create a project before adding milestones.", "warning")
        return redirect(url_for("projects.add_project"))

    selected_project_id = project_id or safe_int(request.values.get("project_id")) or projects[0].id
    tasks = Task.query.filter_by(project_id=selected_project_id).order_by(Task.due_date).all()

    if request.method == "POST":
        proj_id = safe_int(request.form.get("project_id")) or selected_project_id
        project = db.get_or_404(Project, proj_id)
        tasks = Task.query.filter_by(project_id=project.id).order_by(Task.due_date).all()

        title = request.form.get("title")
        description = (request.form.get("description") or "").strip()
        target_raw = request.form.get("target_date")
        status = request.form.get("status") or "pending"
        linked_task_id = safe_int(request.form.get("linked_task_id"))

        errors, parsed = validate_milestone_input(title, target_raw, status)
        if errors:
            for err in errors:
                flash(err, "danger")
            return (
                render_template(
                    "milestones/add_milestone.html",
                    projects=projects,
                    selected_project_id=project.id,
                    tasks=tasks,
                    statuses=VALID_MILESTONE_STATUSES,
                    form_data=request.form,
                ),
                400,
            )

        milestone = Milestone(
            project_id=project.id,
            title=parsed["title"],
            description=description,
            target_date=parsed["target_date"],
            status=parsed["status"],
            linked_task_id=linked_task_id,
        )
        db.session.add(milestone)
        db.session.commit()

        run_project_risk_analysis(project.id, persist=True, sync_blocks=False)
        flash(f"Milestone '{milestone.title}' added to {project.name}.", "success")
        return redirect(url_for("milestones.list_milestones", project_id=project.id))

    default_target = (date.today() + timedelta(days=14)).isoformat()
    return render_template(
        "milestones/add_milestone.html",
        projects=projects,
        selected_project_id=selected_project_id,
        tasks=tasks,
        statuses=VALID_MILESTONE_STATUSES,
        form_data={"target_date": default_target, "status": "pending"},
    )


@milestone_bp.route("/milestones/<int:milestone_id>/status", methods=["POST"])
@login_required
def update_milestone_status(milestone_id: int):
    """Update milestone status (e.g., achieved, on_track, at_risk)."""
    milestone = db.get_or_404(Milestone, milestone_id)
    new_status = (request.form.get("status") or "").strip().lower()
    if new_status not in VALID_MILESTONE_STATUSES:
        flash("Unsupported milestone status.", "danger")
        return redirect(url_for("milestones.list_milestones", project_id=milestone.project_id))

    milestone.status = new_status
    db.session.commit()
    run_project_risk_analysis(milestone.project_id, persist=True, sync_blocks=False)
    flash(f"Milestone '{milestone.title}' updated to {new_status.replace('_', ' ').title()}.", "success")
    return redirect(request.referrer or url_for("milestones.list_milestones", project_id=milestone.project_id))


@milestone_bp.route("/milestones/<int:milestone_id>/delete", methods=["POST"])
@login_required
def delete_milestone(milestone_id: int):
    """Delete a milestone."""
    milestone = db.get_or_404(Milestone, milestone_id)
    project_id = milestone.project_id
    title = milestone.title
    db.session.delete(milestone)
    db.session.commit()
    flash(f"Milestone '{title}' deleted.", "info")
    return redirect(url_for("milestones.list_milestones", project_id=project_id))



@milestone_bp.route("/api/milestones")
@login_required
def api_list_milestones():
    """Return serialized milestone list optionally filtered by project_id."""
    project_id = safe_int(request.args.get("project_id"))
    q = Milestone.query
    if project_id:
        q = q.filter_by(project_id=project_id)
    rows = q.order_by(Milestone.target_date.asc(), Milestone.id.asc()).all()
    return jsonify({"count": len(rows), "milestones": [m.to_dict() for m in rows]})



@milestone_bp.route("/api/milestones/<int:milestone_id>")
@login_required
def api_milestone_detail(milestone_id: int):
    """Return single milestone payload."""
    milestone = db.get_or_404(Milestone, milestone_id)
    return jsonify(milestone.to_dict())



@milestone_bp.route("/api/milestones/readiness")
@login_required
def api_milestone_readiness():
    """Return aggregate milestone readiness metrics filtered optionally by project_id."""
    from services.schedule_analysis import build_milestone_readiness_scoreboard

    project_id = safe_int(request.args.get("project_id"))
    query = Milestone.query
    if project_id:
        query = query.filter_by(project_id=project_id)
    rows = query.all()
    payload = build_milestone_readiness_scoreboard(rows)
    payload["project_id"] = project_id
    return jsonify(payload)
