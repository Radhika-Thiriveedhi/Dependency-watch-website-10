"""Authentication, landing page, and session routes."""

from __future__ import annotations

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user

from extensions import db
from models.user import VALID_ROLES, User
from utils.validators import is_safe_redirect_url, validate_email

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/")
def index():
    """Public landing page explaining DependencyWatch capabilities."""
    return render_template("index.html")


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    """Authenticate an existing user into the workspace."""
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.dashboard"))

    if request.method == "POST":
        email = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""
        remember = bool(request.form.get("remember"))

        user = User.query.filter_by(email=email).first()
        if not user or not user.check_password(password):
            flash("Invalid email or password. Check your credentials and try again.", "danger")
            return render_template("auth/login.html", email=email), 401

        login_user(user, remember=remember)
        flash(f"Welcome back, {user.name}.", "success")
        next_page = request.args.get("next")
        if is_safe_redirect_url(next_page):
            return redirect(next_page)
        return redirect(url_for("dashboard.dashboard"))

    return render_template("auth/login.html", email="")


@auth_bp.route("/demo-login", methods=["POST"])
def demo_login():
    """Sign directly into the seeded demo workspace account."""
    role_key = (request.form.get("account") or "manager").strip().lower()
    demo_emails = {
        "manager": "maya.lin@dependencywatch.local",
        "lead": "rohan.kapoor@dependencywatch.local",
        "member": "elena.rossi@dependencywatch.local",
    }
    target_email = demo_emails.get(role_key, demo_emails["manager"])
    user = User.query.filter_by(email=target_email).first() or User.query.first()
    if not user:
        flash("No demo workspace account is seeded yet. Please register an account.", "warning")
        return redirect(url_for("auth.register"))

    login_user(user)
    flash(f"Signed in to demo workspace as {user.name} ({user.job_title}).", "success")
    return redirect(url_for("dashboard.dashboard"))


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    """Create a new DependencyWatch user account."""
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.dashboard"))

    if request.method == "POST":
        name = (request.form.get("name") or "").strip()
        email = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""
        confirm_password = request.form.get("confirm_password") or ""
        job_title = (request.form.get("job_title") or "Project Manager").strip() or "Project Manager"
        role = (request.form.get("role") or "manager").strip().lower()
        if role not in VALID_ROLES or role == "admin":
            role = "manager"

        errors: list[str] = []
        if len(name) < 2:
            errors.append("Full name must be at least 2 characters.")
        if not validate_email(email):
            errors.append("Please enter a valid email address.")
        if len(password) < 6:
            errors.append("Password must be at least 6 characters long.")
        if password != confirm_password:
            errors.append("Passwords do not match.")
        if email and User.query.filter_by(email=email).first():
            errors.append("An account with that email already exists.")

        if errors:
            for err in errors:
                flash(err, "danger")
            return (
                render_template(
                    "auth/register.html",
                    name=name,
                    email=email,
                    job_title=job_title,
                    role=role,
                ),
                400,
            )

        user = User(name=name, email=email, role=role, job_title=job_title)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()

        login_user(user)
        flash("Your DependencyWatch workspace account is ready.", "success")
        return redirect(url_for("dashboard.dashboard"))

    return render_template("auth/register.html", name="", email="", job_title="Project Manager", role="manager")


@auth_bp.route("/logout", methods=["GET", "POST"])
@login_required
def logout():
    """Terminate the authenticated user session."""
    logout_user()
    flash("You have been signed out.", "info")
    return redirect(url_for("auth.login"))
