"""Dependency list, creation with cycle pre-check, details, and interactive graph routes."""

from __future__ import annotations

from flask import Blueprint, flash, jsonify, redirect, render_template, request, url_for
from flask_login import login_required

from extensions import db
from models.dependency import DEPENDENCY_TYPE_LABELS, VALID_DEPENDENCY_TYPES, Dependency
from models.project import Project
from models.task import Task
from services.critical_path import compute_critical_path
from services.cycle_detection import detect_cycles, would_create_cycle
from services.dependency_engine import (
    build_dependency_graph,
    create_dependency,
    is_dependency_blocking,
    sync_project_block_statuses,
)
from services.risk_analysis import run_project_risk_analysis
from utils.helpers import safe_int
from utils.validators import validate_dependency_input

dependency_bp = Blueprint("dependencies", __name__)


def _render_add_dependency_form(projects, project, tasks, form_data, status_code: int = 200):
    rendered = render_template(
        "dependencies/add_dependency.html",
        projects=projects,
        selected_project=project,
        tasks=tasks,
        dependency_types=VALID_DEPENDENCY_TYPES,
        type_labels=DEPENDENCY_TYPE_LABELS,
        form_data=form_data,
    )
    return (rendered, status_code) if status_code != 200 else rendered


def _compute_project_graph_payload(project_id: int) -> tuple[dict, dict]:
    tasks = Task.query.filter_by(project_id=project_id).all()
    deps = Dependency.query.filter_by(project_id=project_id).all()
    analysis = run_project_risk_analysis(project_id, persist=False, sync_blocks=False)
    graph = build_dependency_graph(
        tasks=tasks,
        dependencies=deps,
        critical_ids=analysis["critical_path"].get("critical_task_ids", set()),
        cycle_info=analysis["cycles"],
        task_risk_map=analysis["task_risk_map"],
    )
    return analysis, graph


@dependency_bp.route("/dependencies")
@dependency_bp.route("/projects/<int:project_id>/dependencies")
@login_required
def list_dependencies(project_id: int | None = None):
    """Display dependency edges with blocking and cycle status."""
    projects = Project.query.order_by(Project.name).all()
    selected_project_id = project_id or safe_int(request.args.get("project_id"))

    query = Dependency.query
    if selected_project_id:
        query = query.filter_by(project_id=selected_project_id)
    deps = query.order_by(Dependency.project_id, Dependency.id).all()

    # Check cycle edges per project
    cycle_edge_ids: set[int] = set()
    cycle_alerts = []
    project_ids_seen = {d.project_id for d in deps}
    if selected_project_id:
        project_ids_seen.add(selected_project_id)

    for pid in project_ids_seen:
        p_tasks = Task.query.filter_by(project_id=pid).all()
        p_deps = Dependency.query.filter_by(project_id=pid).all()
        c_info = detect_cycles(p_tasks, p_deps)
        cycle_edge_ids.update(c_info["cycle_edge_ids"])
        if c_info["has_cycle"]:
            proj = db.session.get(Project, pid)
            for cyc in c_info["cycles"]:
                cycle_alerts.append({"project": proj, "cycle": cyc})

    enriched = []
    for dep in deps:
        enriched.append(
            {
                "dependency": dep,
                "is_blocking": is_dependency_blocking(dep.predecessor_task, dep.dependency_type),
                "in_cycle": dep.id in cycle_edge_ids,
            }
        )

    return render_template(
        "dependencies/dependency_list.html",
        dependency_items=enriched,
        projects=projects,
        selected_project_id=selected_project_id,
        cycle_alerts=cycle_alerts,
    )


@dependency_bp.route("/dependencies/add", methods=["GET", "POST"])
@dependency_bp.route("/projects/<int:project_id>/dependencies/add", methods=["GET", "POST"])
@login_required
def add_dependency(project_id: int | None = None):
    """Create a directed dependency between two tasks inside a project."""
    projects = Project.query.order_by(Project.name).all()
    if not projects:
        flash("Create a project and at least two tasks before linking dependencies.", "warning")
        return redirect(url_for("projects.add_project"))

    selected_project_id = project_id or safe_int(request.values.get("project_id")) or projects[0].id
    project = db.get_or_404(Project, selected_project_id)
    tasks = Task.query.filter_by(project_id=project.id).order_by(Task.start_date, Task.id).all()

    if request.method == "POST":
        proj_id = safe_int(request.form.get("project_id")) or project.id
        project = db.get_or_404(Project, proj_id)
        tasks = Task.query.filter_by(project_id=project.id).order_by(Task.start_date, Task.id).all()

        pred_id = safe_int(request.form.get("predecessor_task_id"))
        succ_id = safe_int(request.form.get("successor_task_id"))
        dep_type = request.form.get("dependency_type") or "FS"
        lag_raw = request.form.get("lag_days") or 0
        notes = request.form.get("notes") or ""
        allow_cycle = bool(request.form.get("allow_cycle"))

        errors, parsed = validate_dependency_input(pred_id, succ_id, dep_type, lag_raw)
        if errors:
            for err in errors:
                flash(err, "danger")
            return _render_add_dependency_form(projects, project, tasks, request.form, 400)

        dep, err_msg = create_dependency(
            project_id=project.id,
            predecessor_id=parsed["predecessor_task_id"],
            successor_id=parsed["successor_task_id"],
            dependency_type=parsed["dependency_type"],
            lag_days=parsed["lag_days"],
            notes=notes,
            allow_cycle=allow_cycle,
        )
        if err_msg:
            flash(err_msg, "danger")
            return _render_add_dependency_form(projects, project, tasks, request.form, 400)

        run_project_risk_analysis(project.id, persist=True, sync_blocks=True, notify=True)
        flash(
            f"Linked '{dep.predecessor_task.title}' -> '{dep.successor_task.title}' ({dep.dependency_type}).",
            "success",
        )
        return redirect(url_for("dependencies.dependency_graph", project_id=project.id))

    return _render_add_dependency_form(projects, project, tasks, {"dependency_type": "FS", "lag_days": 0})


@dependency_bp.route("/dependencies/<int:dep_id>")
@login_required
def dependency_details(dep_id: int):
    """Inspect a specific dependency link and its blocking/cycle impact."""
    dep = db.get_or_404(Dependency, dep_id)
    p_tasks = Task.query.filter_by(project_id=dep.project_id).all()
    p_deps = Dependency.query.filter_by(project_id=dep.project_id).all()
    cycle_info = detect_cycles(p_tasks, p_deps)
    in_cycle = dep.id in cycle_info["cycle_edge_ids"]
    blocking = is_dependency_blocking(dep.predecessor_task, dep.dependency_type)

    return render_template(
        "dependencies/dependency_details.html",
        dependency=dep,
        in_cycle=in_cycle,
        is_blocking=blocking,
        cycle_info=cycle_info,
    )


@dependency_bp.route("/dependencies/<int:dep_id>/delete", methods=["POST"])
@login_required
def delete_dependency(dep_id: int):
    """Delete a dependency edge and re-evaluate downstream blocks and cycles."""
    dep = db.get_or_404(Dependency, dep_id)
    project_id = dep.project_id
    pred_title = dep.predecessor_task.title if dep.predecessor_task else "Task"
    succ_title = dep.successor_task.title if dep.successor_task else "Task"

    db.session.delete(dep)
    db.session.commit()

    sync_project_block_statuses(project_id, commit=True)
    run_project_risk_analysis(project_id, persist=True, sync_blocks=False)

    flash(f"Removed dependency '{pred_title}' -> '{succ_title}'.", "info")
    return redirect(request.referrer or url_for("dependencies.list_dependencies", project_id=project_id))


@dependency_bp.route("/dependencies/graph")
@dependency_bp.route("/projects/<int:project_id>/dependencies/graph")
@login_required
def dependency_graph(project_id: int | None = None):
    """Interactive dependency DAG visualization with cycle and critical path highlighting."""
    projects = Project.query.order_by(Project.name).all()
    if not projects:
        flash("Create a project first to view its dependency graph.", "warning")
        return redirect(url_for("projects.add_project"))

    selected_id = project_id or safe_int(request.args.get("project_id")) or projects[0].id
    project = db.get_or_404(Project, selected_id)
    analysis, graph_data = _compute_project_graph_payload(project.id)

    return render_template(
        "dependencies/dependency_graph.html",
        project=project,
        projects=projects,
        analysis=analysis,
        graph_data=graph_data,
    )


@dependency_bp.route("/api/projects/<int:project_id>/graph")
@login_required
def api_project_graph(project_id: int):
    """Return JSON dependency graph payload for dependency_graph.js."""
    project = db.get_or_404(Project, project_id)
    analysis, graph = _compute_project_graph_payload(project.id)
    graph["critical_path"] = analysis["critical_path"]["critical_path"]
    return jsonify(graph)


@dependency_bp.route("/api/projects/<int:project_id>/tasks")
@login_required
def api_project_tasks(project_id: int):
    """Return tasks inside a project for dynamic selector updates."""
    tasks = Task.query.filter_by(project_id=project_id).order_by(Task.start_date, Task.id).all()
    return jsonify({"tasks": [t.to_dict() for t in tasks]})


@dependency_bp.route("/api/dependencies/check-cycle", methods=["POST"])
@login_required
def api_check_cycle():
    """Live validation endpoint checking if candidate edge creates a cycle."""
    data = request.get_json(silent=True) or {}
    project_id = safe_int(data.get("project_id"))
    pred_id = safe_int(data.get("predecessor_task_id"))
    succ_id = safe_int(data.get("successor_task_id"))

    if not project_id or not pred_id or not succ_id:
        return jsonify({"creates_cycle": False, "chain": ""})

    tasks = Task.query.filter_by(project_id=project_id).all()
    deps = Dependency.query.filter_by(project_id=project_id).all()
    creates_cycle, task_ids, chain = would_create_cycle(tasks, deps, pred_id, succ_id)
    return jsonify(
        {
            "creates_cycle": creates_cycle,
            "cycle_task_ids": task_ids,
            "chain": chain,
        }
    )



@dependency_bp.route("/api/projects/<int:project_id>/dependency-summary")
@login_required
def api_project_dependency_summary(project_id: int):
    """Return dependency link counts and cycle status for a project."""
    project = db.get_or_404(Project, project_id)
    deps = Dependency.query.filter_by(project_id=project.id).all()
    tasks = Task.query.filter_by(project_id=project.id).all()
    cycles = detect_cycles(tasks, deps)
    from services.dependency_engine import summarize_dependency_types

    return jsonify(
        {
            "project_id": project.id,
            "total_dependencies": len(deps),
            "by_type": summarize_dependency_types(deps),
            "has_cycle": cycles["has_cycle"],
        }
    )



@dependency_bp.route("/api/dependencies/<int:dep_id>")
@login_required
def api_dependency_detail(dep_id: int):
    """Return single dependency record with live blocking status."""
    dep = db.get_or_404(Dependency, dep_id)
    payload = dep.to_dict()
    payload["is_blocking"] = is_dependency_blocking(dep.predecessor_task, dep.dependency_type)
    return jsonify(payload)



@dependency_bp.route("/api/projects/<int:project_id>/graph-metrics")
@login_required
def api_project_graph_metrics(project_id: int):
    """Expose coupling density, isolated count, root count, and terminal sink count over JSON."""
    from services.dependency_engine import (
        compute_graph_coupling_metrics,
        find_root_entry_tasks,
        find_terminal_sink_tasks,
        is_highly_coupled_graph,
    )

    project = db.get_or_404(Project, project_id)
    tasks = Task.query.filter_by(project_id=project.id).all()
    deps = Dependency.query.filter_by(project_id=project.id).all()
    metrics = compute_graph_coupling_metrics(tasks, deps)
    metrics.update(
        {
            "project_id": project.id,
            "is_highly_coupled": is_highly_coupled_graph(metrics),
            "root_count": len(find_root_entry_tasks(tasks, deps)),
            "sink_count": len(find_terminal_sink_tasks(tasks, deps)),
        }
    )
    return jsonify(metrics)



@dependency_bp.route("/api/projects/<int:project_id>/critical-edges")
@login_required
def api_project_critical_edges(project_id: int):
    """Return active dependency edges connecting zero-float critical path tasks."""
    project = db.get_or_404(Project, project_id)
    _analysis, graph = _compute_project_graph_payload(project.id)
    crit_edges = [e for e in graph.get("edges", []) if e.get("is_critical")]
    return jsonify({"project_id": project.id, "count": len(crit_edges), "edges": crit_edges})
