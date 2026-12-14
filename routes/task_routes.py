"""Task list, creation, editing, workflow board, and quick status transition routes."""

from __future__ import annotations

from datetime import date, timedelta

from flask import Blueprint, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from extensions import db
from models.dependency import Dependency
from models.project import Project
from models.task import VALID_TASK_PRIORITIES, VALID_TASK_STATUSES, Task
from models.user import User
from services.dependency_engine import evaluate_task_prerequisites, sync_project_block_statuses
from services.impact_analysis import analyze_task_impact_by_id
from services.notification_service import notify_user
from services.risk_analysis import run_project_risk_analysis
from utils.helpers import safe_int
from utils.validators import validate_task_input

task_bp = Blueprint("tasks", __name__)


def _parse_task_post(fallback_status: str, fallback_priority: str):
    title = request.form.get("title")
    description = (request.form.get("description") or "").strip()
    start_raw = request.form.get("start_date")
    due_raw = request.form.get("due_date")
    duration_raw = request.form.get("duration")
    status = request.form.get("status") or fallback_status
    priority = request.form.get("priority") or fallback_priority
    assignee_id = safe_int(request.form.get("assignee_id"))
    delay_days = max(0, safe_int(request.form.get("estimated_delay_days"), 0) or 0)
    errors, parsed = validate_task_input(title, start_raw, due_raw, duration_raw, status, priority)
    return errors, parsed, description, assignee_id, delay_days


def _render_edit_task_form(task, projects, users, status_code: int = 200):
    rendered = render_template(
        "tasks/edit_task.html",
        task=task,
        projects=projects,
        users=users,
        statuses=VALID_TASK_STATUSES,
        priorities=VALID_TASK_PRIORITIES,
    )
    return (rendered, status_code) if status_code != 200 else rendered


def _sync_and_notify_unblocked(project_id: int, prefix_msg: str = "Task") -> dict:
    sync_res = sync_project_block_statuses(project_id, commit=True)
    for unblocked in sync_res["newly_unblocked"]:
        if unblocked.assignee_id:
            notify_user(
                unblocked.assignee_id,
                f"{prefix_msg}: '{unblocked.title}' is now unblocked and ready to start.",
                category="dependency",
                link_url=url_for("tasks.task_details", task_id=unblocked.id),
            )
    db.session.commit()
    return sync_res


@task_bp.route("/tasks")
@login_required
def list_tasks():
    """Filterable task directory across projects."""
    project_id = safe_int(request.args.get("project_id"))
    status_filter = (request.args.get("status") or "").strip().lower()
    priority_filter = (request.args.get("priority") or "").strip().lower()
    search = (request.args.get("q") or "").strip().lower()

    query = Task.query
    if project_id:
        query = query.filter_by(project_id=project_id)
    if status_filter:
        query = query.filter_by(status=status_filter)
    if priority_filter:
        query = query.filter_by(priority=priority_filter)

    tasks = query.order_by(Task.due_date.asc(), Task.id.asc()).all()
    if search:
        tasks = [t for t in tasks if search in t.title.lower() or search in t.description.lower()]

    projects = Project.query.order_by(Project.name).all()
    return render_template(
        "tasks/tasks.html",
        tasks=tasks,
        projects=projects,
        selected_project_id=project_id,
        status_filter=status_filter,
        priority_filter=priority_filter,
        search=search,
        statuses=VALID_TASK_STATUSES,
        priorities=VALID_TASK_PRIORITIES,
    )


@task_bp.route("/tasks/add", methods=["GET", "POST"])
@task_bp.route("/projects/<int:project_id>/tasks/add", methods=["GET", "POST"])
@login_required
def add_task(project_id: int | None = None):
    """Create a new task inside a project."""
    projects = Project.query.order_by(Project.name).all()
    users = User.query.order_by(User.name).all()

    if not projects:
        flash("Create a project first before adding tasks.", "warning")
        return redirect(url_for("projects.add_project"))

    selected_project_id = project_id or safe_int(request.values.get("project_id")) or projects[0].id

    if request.method == "POST":
        proj_id = safe_int(request.form.get("project_id")) or selected_project_id
        project = db.get_or_404(Project, proj_id)

        errors, parsed, description, assignee_id, delay_days = _parse_task_post("waiting", "medium")
        if errors:
            for err in errors:
                flash(err, "danger")
            return (
                render_template(
                    "tasks/add_task.html",
                    projects=projects,
                    users=users,
                    selected_project_id=proj_id,
                    statuses=VALID_TASK_STATUSES,
                    priorities=VALID_TASK_PRIORITIES,
                    form_data=request.form,
                ),
                400,
            )

        progress = 100 if parsed["status"] == "completed" else (45 if parsed["status"] == "in_progress" else 0)
        task = Task(
            project_id=project.id,
            title=parsed["title"],
            description=description,
            start_date=parsed["start_date"],
            due_date=parsed["due_date"],
            duration=parsed["duration"],
            status=parsed["status"],
            priority=parsed["priority"],
            progress=progress,
            estimated_delay_days=delay_days,
            assignee_id=assignee_id,
        )
        db.session.add(task)
        db.session.commit()

        run_project_risk_analysis(project.id, persist=True, sync_blocks=True)
        flash(f"Task '{task.title}' added to {project.name}.", "success")
        return redirect(url_for("tasks.task_details", task_id=task.id))

    default_start = date.today().isoformat()
    default_due = (date.today() + timedelta(days=4)).isoformat()
    return render_template(
        "tasks/add_task.html",
        projects=projects,
        users=users,
        selected_project_id=selected_project_id,
        statuses=VALID_TASK_STATUSES,
        priorities=VALID_TASK_PRIORITIES,
        form_data={
            "start_date": default_start,
            "due_date": default_due,
            "duration": 4,
            "status": "waiting",
            "priority": "medium",
            "estimated_delay_days": 0,
            "assignee_id": current_user.id,
        },
    )


@task_bp.route("/tasks/<int:task_id>")
@login_required
def task_details(task_id: int):
    """Display task profile, upstream prerequisites, downstream dependents, and impact simulator."""
    task = db.get_or_404(Task, task_id)
    project_tasks = Task.query.filter_by(project_id=task.project_id).all()
    project_deps = Dependency.query.filter_by(project_id=task.project_id).all()
    tasks_by_id = {t.id: t for t in project_tasks}

    prereq_info = evaluate_task_prerequisites(task, tasks_by_id, project_deps)
    sim_delay = safe_int(request.args.get("sim_delay"))
    impact = analyze_task_impact_by_id(task.id, delay_days=sim_delay)
    analysis = run_project_risk_analysis(task.project_id, persist=False, sync_blocks=False)
    task_risk = analysis["task_risk_map"].get(task.id, {"score": 0, "level": "low", "reasons": []})

    return render_template(
        "tasks/task_details.html",
        task=task,
        prereq_info=prereq_info,
        impact=impact,
        task_risk=task_risk,
        statuses=VALID_TASK_STATUSES,
    )


@task_bp.route("/tasks/<int:task_id>/edit", methods=["GET", "POST"])
@login_required
def edit_task(task_id: int):
    """Edit task schedule, status, delay forecast, or assignee."""
    task = db.get_or_404(Task, task_id)
    projects = Project.query.order_by(Project.name).all()
    users = User.query.order_by(User.name).all()

    if request.method == "POST":
        progress = max(0, min(100, safe_int(request.form.get("progress"), task.progress) or 0))
        errors, parsed, description, assignee_id, delay_days = _parse_task_post(task.status, task.priority)
        if errors:
            for err in errors:
                flash(err, "danger")
            return _render_edit_task_form(task, projects, users, 400)

        task.title = parsed["title"]
        task.description = description
        task.start_date = parsed["start_date"]
        task.due_date = parsed["due_date"]
        task.duration = parsed["duration"]
        task.status = parsed["status"]
        task.priority = parsed["priority"]
        task.assignee_id = assignee_id
        task.estimated_delay_days = delay_days
        task.progress = 100 if parsed["status"] == "completed" else progress
        if parsed["status"] == "completed" and not task.actual_end_date:
            task.actual_end_date = date.today()
        elif parsed["status"] == "in_progress" and not task.actual_start_date:
            task.actual_start_date = date.today()

        db.session.commit()

        _sync_and_notify_unblocked(task.project_id, "Dependency update")

        run_project_risk_analysis(task.project_id, persist=True, sync_blocks=False, notify=True)
        flash(f"Saved updates to '{task.title}'.", "success")
        return redirect(url_for("tasks.task_details", task_id=task.id))

    return _render_edit_task_form(task, projects, users)


@task_bp.route("/tasks/<int:task_id>/status", methods=["POST"])
@login_required
def update_task_status(task_id: int):
    """Transition a task status and propagate dependency unblock/block checks."""
    task = db.get_or_404(Task, task_id)
    payload = request.get_json(silent=True) or request.form
    new_status = (payload.get("status") or "").strip().lower()

    if new_status not in VALID_TASK_STATUSES:
        if request.is_json:
            return jsonify({"ok": False, "error": "Invalid task status."}), 400
        flash("Invalid task status selected.", "danger")
        return redirect(url_for("tasks.task_details", task_id=task.id))

    # Prevent marking in_progress if hard FS blockers remain incomplete
    project_tasks = Task.query.filter_by(project_id=task.project_id).all()
    project_deps = Dependency.query.filter_by(project_id=task.project_id).all()
    prereq = evaluate_task_prerequisites(task, {t.id: t for t in project_tasks}, project_deps)

    if new_status == "in_progress" and prereq["is_blocked"]:
        blocker_names = ", ".join(b["task"].title for b in prereq["blocking_prerequisites"])
        msg = f"Cannot start '{task.title}': blocked by {blocker_names}."
        if request.is_json:
            return jsonify({"ok": False, "error": msg}), 409
        flash(msg, "warning")
        return redirect(request.referrer or url_for("tasks.task_details", task_id=task.id))

    task.status = new_status
    if new_status == "completed":
        task.progress = 100
        task.actual_end_date = date.today()
    elif new_status == "in_progress":
        task.progress = max(task.progress, 35)
        if not task.actual_start_date:
            task.actual_start_date = date.today()
    db.session.commit()

    sync_res = _sync_and_notify_unblocked(task.project_id, "Prerequisite completed")

    run_project_risk_analysis(task.project_id, persist=True, sync_blocks=False)

    if request.is_json:
        return jsonify(
            {
                "ok": True,
                "task": task.to_dict(),
                "newly_unblocked": [t.title for t in sync_res["newly_unblocked"]],
            }
        )

    flash(f"'{task.title}' moved to {new_status.replace('_', ' ').title()}.", "success")
    return redirect(request.referrer or url_for("tasks.task_details", task_id=task.id))


@task_bp.route("/tasks/<int:task_id>/delete", methods=["POST"])
@login_required
def delete_task(task_id: int):
    """Delete a task and refresh project dependency graph."""
    task = db.get_or_404(Task, task_id)
    project_id = task.project_id
    title = task.title
    db.session.delete(task)
    db.session.commit()

    run_project_risk_analysis(project_id, persist=True, sync_blocks=True)
    flash(f"Task '{title}' deleted.", "info")
    return redirect(url_for("projects.project_details", project_id=project_id))


@task_bp.route("/tasks/board")
@task_bp.route("/projects/<int:project_id>/board")
@login_required
def task_board(project_id: int | None = None):
    """4-column Kanban workflow board highlighting dependency-blocked cards."""
    projects = Project.query.order_by(Project.name).all()
    selected_project_id = project_id or safe_int(request.args.get("project_id"))

    query = Task.query
    if selected_project_id:
        query = query.filter_by(project_id=selected_project_id)
    tasks = query.order_by(Task.priority.desc(), Task.due_date.asc()).all()

    columns = {
        "waiting": [],
        "in_progress": [],
        "blocked": [],
        "completed": [],
    }
    for task in tasks:
        columns.setdefault(task.status, columns["waiting"]).append(task)

    return render_template(
        "tasks/task_board.html",
        columns=columns,
        projects=projects,
        selected_project_id=selected_project_id,
    )



@task_bp.route("/api/tasks/filter")
@login_required
def api_filter_tasks():
    """Return tasks filtered by optional project_id, status, and priority."""
    project_id = safe_int(request.args.get("project_id"))
    status_q = (request.args.get("status") or "").strip().lower()
    priority_q = (request.args.get("priority") or "").strip().lower()
    q = Task.query
    if project_id:
        q = q.filter_by(project_id=project_id)
    if status_q and status_q in VALID_TASK_STATUSES:
        q = q.filter_by(status=status_q)
    if priority_q and priority_q in VALID_TASK_PRIORITIES:
        q = q.filter_by(priority=priority_q)
    rows = q.order_by(Task.due_date.asc(), Task.id.asc()).all()
    return jsonify({"count": len(rows), "tasks": [t.to_dict() for t in rows]})



@task_bp.route("/api/tasks/<int:task_id>")
@login_required
def api_task_detail(task_id: int):
    """Return task metadata JSON payload."""
    task = db.get_or_404(Task, task_id)
    return jsonify(task.to_dict())



@task_bp.route("/api/tasks/overdue-radar")
@login_required
def api_overdue_radar():
    """Return overdue unfinished deliverables ranked descending by schedule slip."""
    from services.schedule_analysis import list_overdue_tasks_priority

    project_id = safe_int(request.args.get("project_id"))
    limit = safe_int(request.args.get("limit"), 10) or 10
    query = Task.query
    if project_id:
        query = query.filter_by(project_id=project_id)
    ranked = list_overdue_tasks_priority(query.all(), limit=limit)
    return jsonify({"count": len(ranked), "tasks": ranked})
