"""Blueprint registration, error pages, and Jinja helper context."""

from __future__ import annotations

from datetime import datetime, timezone

from flask import Flask, render_template
from flask_login import current_user

from routes.auth_routes import auth_bp
from routes.dashboard_routes import dashboard_bp
from routes.dependency_routes import dependency_bp
from routes.milestone_routes import milestone_bp
from routes.project_routes import project_bp
from routes.report_routes import report_bp
from routes.risk_routes import risk_bp
from routes.task_routes import task_bp
from services.notification_service import get_unread_count
from utils.date_helpers import format_date_human, format_relative_due
from utils.helpers import priority_label, status_label


def register_routes(app: Flask) -> None:
    """Attach all DependencyWatch blueprints, context helpers, and error handlers."""
    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(project_bp)
    app.register_blueprint(task_bp)
    app.register_blueprint(dependency_bp)
    app.register_blueprint(risk_bp)
    app.register_blueprint(milestone_bp)
    app.register_blueprint(report_bp)

    @app.context_processor
    def inject_globals():
        unread = get_unread_count(current_user.id) if current_user.is_authenticated else 0
        return {
            "unread_notifications_count": unread,
            "current_year": datetime.now(timezone.utc).year,
            "format_date_human": format_date_human,
            "format_relative_due": format_relative_due,
            "status_label": status_label,
            "priority_label": priority_label,
        }

    @app.errorhandler(403)
    def forbidden(_err):
        return render_template("errors/403.html"), 403

    @app.errorhandler(404)
    def not_found(_err):
        return render_template("errors/404.html"), 404

    @app.errorhandler(500)
    def server_error(_err):
        return render_template("errors/500.html"), 500
