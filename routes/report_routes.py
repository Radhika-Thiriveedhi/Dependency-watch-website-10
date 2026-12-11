"""Project report views, risk audit reports, and file export downloads."""

from __future__ import annotations

from flask import Blueprint, abort, flash, redirect, render_template, request, send_file, url_for
from flask_login import login_required

from models.project import Project
from services.report_service import (
    build_project_report_data,
    export_project_csv,
    export_project_json,
    export_project_pdf,
    export_risk_chart_png,
)
from utils.helpers import safe_int

report_bp = Blueprint("reports", __name__)


def _render_report_view(template_name: str, project_id: int | None):
    projects = Project.query.order_by(Project.name).all()
    if not projects:
        flash("Create a project first to view or export reports.", "warning")
        return redirect(url_for("projects.add_project"))
    target_id = project_id or safe_int(request.args.get("project_id")) or projects[0].id
    report_data = build_project_report_data(target_id)
    if not report_data:
        abort(404)
    return render_template(template_name, projects=projects, **report_data)


def _resolve_target_project() -> tuple[list[Project], Project | None]:
    projects = Project.query.order_by(Project.name).all()
    if not projects:
        return [], None
    req_id = safe_int(request.args.get("project_id"))
    if req_id:
        for p in projects:
            if p.id == req_id:
                return projects, p
    return projects, projects[0]


@report_bp.route("/reports")
@report_bp.route("/reports/project/<int:project_id>")
@login_required
def project_report(project_id: int | None = None):
    """Printable project execution, schedule, and critical path report."""
    projects = Project.query.order_by(Project.name).all()
    if not projects:
        flash("Create a project first to view reports.", "warning")
        return redirect(url_for("projects.add_project"))

    target_id = project_id or safe_int(request.args.get("project_id")) or projects[0].id
    report_data = build_project_report_data(target_id)
    if not report_data:
        abort(404)

    return render_template(
        "reports/project_report.html",
        projects=projects,
        **report_data,
    )


@report_bp.route("/reports/risks")
@report_bp.route("/reports/risks/<int:project_id>")
@login_required
def risk_report(project_id: int | None = None):
    """Detailed dependency risk, bottleneck, and cycle audit report."""
    projects = Project.query.order_by(Project.name).all()
    if not projects:
        flash("Create a project first to view risk reports.", "warning")
        return redirect(url_for("projects.add_project"))

    target_id = project_id or safe_int(request.args.get("project_id")) or projects[0].id
    report_data = build_project_report_data(target_id)
    if not report_data:
        abort(404)

    return render_template(
        "reports/risk_report.html",
        projects=projects,
        **report_data,
    )


@report_bp.route("/reports/export")
@report_bp.route("/reports/export/<int:project_id>")
@login_required
def export_report(project_id: int | None = None):
    """Export center offering PDF, CSV, JSON, and PNG Risk Chart downloads."""
    projects = Project.query.order_by(Project.name).all()
    if not projects:
        flash("Create a project first before exporting reports.", "warning")
        return redirect(url_for("projects.add_project"))

    target_id = project_id or safe_int(request.args.get("project_id")) or projects[0].id
    report_data = build_project_report_data(target_id)
    if not report_data:
        abort(404)

    return render_template(
        "reports/export_report.html",
        projects=projects,
        **report_data,
    )


@report_bp.route("/reports/download/<int:project_id>/<string:fmt>")
@login_required
def download_report(project_id: int, fmt: str):
    """Generate and stream PDF, CSV, JSON, or Chart PNG artifacts."""
    fmt_clean = fmt.strip().lower()
    if fmt_clean == "pdf":
        file_path = export_project_pdf(project_id)
        mime = "application/pdf"
    elif fmt_clean == "csv":
        file_path = export_project_csv(project_id)
        mime = "text/csv"
    elif fmt_clean == "json":
        file_path = export_project_json(project_id)
        mime = "application/json"
    elif fmt_clean == "chart":
        file_path = export_risk_chart_png(project_id)
        mime = "image/png"
    else:
        abort(404)

    if not file_path or not file_path.exists():
        abort(404)

    return send_file(file_path, mimetype=mime, as_attachment=True, download_name=file_path.name)
