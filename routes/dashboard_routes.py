"""Main dashboard, cross-project overview, and notification inbox routes."""

from __future__ import annotations

from flask import Blueprint, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from models.dependency import Dependency
from models.milestone import Milestone
from models.notification import Notification
from models.project import Project
from models.task import Task
from services.notification_service import mark_all_read, mark_notification_read, summarize_user_notifications
from services.risk_analysis import analyze_project_risks, build_portfolio_risk_digest

dashboard_bp = Blueprint("dashboard", __name__)


def _collect_portfolio_analytics() -> dict:
    """Aggregate live dependency and risk analytics across all projects."""
    projects = Project.query.order_by(Project.deadline.asc(), Project.id.asc()).all()
    project_cards = []
    all_risks = []
    all_blocked = []
    all_bottlenecks = []
    all_cycles = []
    total_tasks = 0
    total_deps = 0

    for project in projects:
        tasks = Task.query.filter_by(project_id=project.id).all()
        deps = Dependency.query.filter_by(project_id=project.id).all()
        milestones = Milestone.query.filter_by(project_id=project.id).all()
        analysis = analyze_project_risks(project, tasks, deps, milestones)

        total_tasks += len(tasks)
        total_deps += len(deps)

        project_cards.append(
            {
                "project": project,
                "task_count": len(tasks),
                "dependency_count": len(deps),
                "milestone_count": len(milestones),
                "analysis": analysis,
            }
        )

        for r in analysis["risks"]:
            all_risks.append({**r, "project": project})
        for b in analysis["blocked_tasks"]:
            all_blocked.append({**b, "project": project})
        for bn in analysis["bottlenecks"]:
            all_bottlenecks.append({**bn, "project": project})
        if analysis["cycles"]["has_cycle"]:
            for cyc in analysis["cycles"]["cycles"]:
                all_cycles.append({**cyc, "project": project})

    all_risks.sort(key=lambda r: r["impact_score"], reverse=True)
    avg_health = (
        round(sum(c["analysis"]["health_score"] for c in project_cards) / len(project_cards))
        if project_cards
        else 100
    )

    return {
        "projects": projects,
        "project_cards": project_cards,
        "all_risks": all_risks,
        "all_blocked": all_blocked,
        "all_bottlenecks": all_bottlenecks,
        "all_cycles": all_cycles,
        "total_tasks": total_tasks,
        "total_deps": total_deps,
        "avg_health": avg_health,
    }


@dashboard_bp.route("/dashboard")
@login_required
def dashboard():
    """Primary operational risk radar and workspace summary."""
    portfolio = _collect_portfolio_analytics()
    recent_notifications = (
        Notification.query.filter_by(user_id=current_user.id)
        .order_by(Notification.created_at.desc())
        .limit(6)
        .all()
    )
    upcoming_milestones = (
        Milestone.query.filter(Milestone.status != "achieved")
        .order_by(Milestone.target_date.asc())
        .limit(6)
        .all()
    )

    return render_template(
        "dashboard/dashboard.html",
        **portfolio,
        recent_notifications=recent_notifications,
        upcoming_milestones=upcoming_milestones,
    )


@dashboard_bp.route("/overview")
@login_required
def overview():
    """Executive portfolio comparison across schedule slip, bottlenecks, and critical paths."""
    portfolio = _collect_portfolio_analytics()
    return render_template("dashboard/overview.html", **portfolio)


@dashboard_bp.route("/notifications")
@login_required
def notifications():
    """List user notifications with unread filtering."""
    filter_mode = request.args.get("filter", "all")
    query = Notification.query.filter_by(user_id=current_user.id)
    if filter_mode == "unread":
        query = query.filter_by(is_read=False)
    items = query.order_by(Notification.created_at.desc()).all()
    return render_template(
        "dashboard/notifications.html",
        notifications=items,
        filter_mode=filter_mode,
    )


@dashboard_bp.route("/notifications/<int:notification_id>/read", methods=["POST"])
@login_required
def read_notification(notification_id: int):
    """Mark a single notification as read."""
    ok = mark_notification_read(notification_id, current_user.id)
    if request.is_json:
        return jsonify({"ok": ok})
    if ok:
        flash("Notification marked as read.", "success")
    return redirect(url_for("dashboard.notifications"))


@dashboard_bp.route("/notifications/read-all", methods=["POST"])
@login_required
def read_all_notifications():
    """Clear all unread notifications for the signed-in user."""
    count = mark_all_read(current_user.id)
    flash(f"Marked {count} notification(s) as read.", "success")
    return redirect(url_for("dashboard.notifications"))



@dashboard_bp.route("/health")
def health_check():
    """Lightweight liveness probe returning DB connectivity check."""
    project_total = Project.query.count()
    return jsonify({"status": "ok", "app": "DependencyWatch", "projects": project_total})


@dashboard_bp.route("/api/portfolio/summary")
@login_required
def api_portfolio_summary():
    """Return authenticated JSON summary of portfolio health and top risk metrics."""
    portfolio = _collect_portfolio_analytics()
    digest = build_portfolio_risk_digest([c["analysis"] for c in portfolio["project_cards"]])
    digest.update(
        {
            "total_tasks": portfolio["total_tasks"],
            "total_dependencies": portfolio["total_deps"],
            "bottleneck_count": len(portfolio["all_bottlenecks"]),
            "cycle_count": len(portfolio["all_cycles"]),
        }
    )
    return jsonify(digest)



@dashboard_bp.route("/api/notifications/summary")
@login_required
def api_notifications_summary():
    """Expose authenticated unread and category breakdown for the current user."""
    return jsonify(summarize_user_notifications(current_user.id))
