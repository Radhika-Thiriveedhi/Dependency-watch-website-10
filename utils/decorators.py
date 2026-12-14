"""Role-based access control and ownership guard decorators."""

from __future__ import annotations

from functools import wraps
from typing import Callable

from flask import abort, flash, redirect, url_for
from flask_login import current_user

from extensions import db
from models.project import Project


def role_required(*allowed_roles: str) -> Callable:
    """Restrict route access to authenticated users holding one of allowed_roles."""

    def decorator(view_fn: Callable) -> Callable:
        @wraps(view_fn)
        def wrapped(*args, **kwargs):
            if not current_user.is_authenticated:
                return redirect(url_for("auth.login"))
            if current_user.role not in allowed_roles:
                abort(403)
            return view_fn(*args, **kwargs)

        return wrapped

    return decorator


def admin_required(view_fn: Callable) -> Callable:
    """Restrict access strictly to platform administrator role."""
    return role_required("admin")(view_fn)


def manager_required(view_fn: Callable) -> Callable:
    """Allow project managers and administrators to modify project plans."""
    return role_required("admin", "manager")(view_fn)


def project_edit_required(view_fn: Callable) -> Callable:
    """Ensure current_user is either the project owner, a manager, or an admin."""

    @wraps(view_fn)
    def wrapped(*args, **kwargs):
        if not current_user.is_authenticated:
            return redirect(url_for("auth.login"))
        project_id = kwargs.get("project_id")
        if project_id is not None:
            project = db.session.get(Project, project_id)
            if project is None:
                abort(404)
            if (
                project.owner_id != current_user.id
                and current_user.role not in ("admin", "manager")
            ):
                flash("Only project owners or managers can alter project configuration.", "danger")
                abort(403)
        return view_fn(*args, **kwargs)

    return wrapped
