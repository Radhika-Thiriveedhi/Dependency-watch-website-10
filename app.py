"""Application factory and realistic demo workspace bootstrap for DependencyWatch."""

from __future__ import annotations

import os
from datetime import date, timedelta
from pathlib import Path

from flask import Flask

from config import CONFIG_MAP
from extensions import csrf, db, login_manager
from models import Dependency, Milestone, Notification, Project, Task, User
from routes import register_routes
from services.risk_analysis import run_project_risk_analysis


def create_app(config_name: str | None = None) -> Flask:
    """Create and configure a DependencyWatch Flask application instance."""
    resolved_env = config_name or os.environ.get("FLASK_ENV", "development")
    cfg_class = CONFIG_MAP.get(resolved_env, CONFIG_MAP["development"])

    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(cfg_class)

    for folder_key in ("INSTANCE_DIR", "EXPORT_REPORTS_DIR", "EXPORT_CHARTS_DIR"):
        Path(app.config[folder_key]).mkdir(parents=True, exist_ok=True)

    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)
    register_routes(app)

    @app.after_request
    def apply_security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("Permissions-Policy", "geolocation=(), microphone=(), camera=()")
        response.headers.setdefault("Cross-Origin-Opener-Policy", "same-origin")
        return response

    with app.app_context():
        db.create_all()
        if app.config.get("SEED_DEMO_DATA") and User.query.count() == 0:
            seed_demo_workspace()

    return app


def seed_demo_workspace() -> None:
    """Populate realistic sample projects, tasks, dependencies, and risk scenarios."""
    if User.query.filter_by(email="maya.lin@dependencywatch.local").first():
        return
    today = date.today()

    maya = User(
        name="Maya Lin",
        email="maya.lin@dependencywatch.local",
        role="manager",
        job_title="Program Manager",
    )
    maya.set_password("DemoPass123!")

    rohan = User(
        name="Rohan Kapoor",
        email="rohan.kapoor@dependencywatch.local",
        role="manager",
        job_title="Staff Engineering Lead",
    )
    rohan.set_password("DemoPass123!")

    elena = User(
        name="Elena Rossi",
        email="elena.rossi@dependencywatch.local",
        role="member",
        job_title="Senior Backend Engineer",
    )
    elena.set_password("DemoPass123!")

    db.session.add_all([maya, rohan, elena])
    db.session.flush()

    # ------------------------------------------------------------------
    # Project 1: Website Development Launch (Classic Blocked & Delay Chain)
    # ------------------------------------------------------------------
    web_proj = Project(
        name="Website Development Launch",
        code="WEB",
        description=(
            "Customer-facing web platform rebuild covering schema setup, REST APIs, "
            "frontend integration, checkout verification, and production rollout."
        ),
        start_date=today - timedelta(days=6),
        deadline=today + timedelta(days=12),
        status="active",
        owner_id=maya.id,
    )
    db.session.add(web_proj)
    db.session.flush()

    t_db = Task(
        project_id=web_proj.id,
        title="Database design",
        description="Normalize customer, session, and order tables with index tuning.",
        start_date=today - timedelta(days=6),
        due_date=today - timedelta(days=2),
        duration=4,
        status="completed",
        priority="high",
        progress=100,
        actual_start_date=today - timedelta(days=6),
        actual_end_date=today - timedelta(days=2),
        assignee_id=elena.id,
    )
    t_be = Task(
        project_id=web_proj.id,
        title="Backend development",
        description="Implement authentication, catalog endpoints, and webhook handlers.",
        start_date=today - timedelta(days=1),
        due_date=today + timedelta(days=3),
        duration=5,
        status="in_progress",
        priority="critical",
        progress=60,
        estimated_delay_days=2,
        actual_start_date=today - timedelta(days=1),
        assignee_id=elena.id,
    )
    t_pay = Task(
        project_id=web_proj.id,
        title="Checkout & invoice adapter",
        description="Connect tax rules and invoice generation hooks.",
        start_date=today,
        due_date=today + timedelta(days=4),
        duration=4,
        status="in_progress",
        priority="medium",
        progress=50,
        assignee_id=rohan.id,
    )
    t_fe = Task(
        project_id=web_proj.id,
        title="Frontend integration",
        description="Wire dashboard views, form validation, and live session state to API.",
        start_date=today + timedelta(days=4),
        due_date=today + timedelta(days=7),
        duration=4,
        status="blocked",
        priority="high",
        progress=15,
        assignee_id=rohan.id,
    )
    t_docs = Task(
        project_id=web_proj.id,
        title="API contract & QA fixtures",
        description="Publish OpenAPI specs and smoke test fixtures from backend routes.",
        start_date=today + timedelta(days=4),
        due_date=today + timedelta(days=6),
        duration=3,
        status="blocked",
        priority="medium",
        progress=0,
        assignee_id=maya.id,
    )
    t_qa = Task(
        project_id=web_proj.id,
        title="Testing",
        description="Full end-to-end regression suite across auth, checkout, and UI.",
        start_date=today + timedelta(days=8),
        due_date=today + timedelta(days=10),
        duration=3,
        status="waiting",
        priority="critical",
        progress=0,
        assignee_id=maya.id,
    )
    t_release = Task(
        project_id=web_proj.id,
        title="Production cutover",
        description="DNS switch, database migration verification, and smoke monitoring.",
        start_date=today + timedelta(days=11),
        due_date=today + timedelta(days=12),
        duration=2,
        status="waiting",
        priority="critical",
        progress=0,
        assignee_id=rohan.id,
    )
    db.session.add_all([t_db, t_be, t_pay, t_fe, t_docs, t_qa, t_release])
    db.session.flush()

    db.session.add_all(
        [
            Dependency(
                project_id=web_proj.id,
                predecessor_task_id=t_db.id,
                successor_task_id=t_be.id,
                dependency_type="FS",
                notes="API handlers require finalized schema.",
            ),
            Dependency(
                project_id=web_proj.id,
                predecessor_task_id=t_be.id,
                successor_task_id=t_fe.id,
                dependency_type="FS",
                notes="UI integration waits for backend endpoints.",
            ),
            Dependency(
                project_id=web_proj.id,
                predecessor_task_id=t_be.id,
                successor_task_id=t_docs.id,
                dependency_type="FS",
                notes="Docs finalize once backend payloads settle.",
            ),
            Dependency(
                project_id=web_proj.id,
                predecessor_task_id=t_fe.id,
                successor_task_id=t_qa.id,
                dependency_type="FS",
                notes="Regression suite runs after frontend integration.",
            ),
            Dependency(
                project_id=web_proj.id,
                predecessor_task_id=t_pay.id,
                successor_task_id=t_qa.id,
                dependency_type="FS",
                notes="Checkout adapter included in QA sign-off.",
            ),
            Dependency(
                project_id=web_proj.id,
                predecessor_task_id=t_qa.id,
                successor_task_id=t_release.id,
                dependency_type="FS",
                notes="Cannot cut over without QA approval.",
            ),
        ]
    )

    db.session.add_all(
        [
            Milestone(
                project_id=web_proj.id,
                title="Staging Integration Freeze",
                description="Frontend and checkout workflows unified on staging.",
                target_date=today + timedelta(days=8),
                status="pending",
                linked_task_id=t_fe.id,
            ),
            Milestone(
                project_id=web_proj.id,
                title="Public Release Sign-off",
                description="All QA checks clear for production launch.",
                target_date=today + timedelta(days=12),
                status="pending",
                linked_task_id=t_release.id,
            ),
        ]
    )

    # ------------------------------------------------------------------
    # Project 2: Core Billing Cloud Migration (Overdue Bottleneck)
    # ------------------------------------------------------------------
    cld_proj = Project(
        name="Core Billing Cloud Migration",
        code="CLD",
        description=(
            "Zero-downtime migration of recurring billing ledgers, audit trails, "
            "and reporting workers into isolated cloud clusters."
        ),
        start_date=today - timedelta(days=10),
        deadline=today + timedelta(days=9),
        status="active",
        owner_id=rohan.id,
    )
    db.session.add(cld_proj)
    db.session.flush()

    c_audit = Task(
        project_id=cld_proj.id,
        title="Ledger schema freeze & audit",
        description="Lock double-entry ledger schema and reconcile historical balances.",
        start_date=today - timedelta(days=8),
        due_date=today - timedelta(days=2),
        duration=6,
        status="in_progress",
        priority="critical",
        progress=75,
        estimated_delay_days=3,
        assignee_id=elena.id,
    )
    c_backfill = Task(
        project_id=cld_proj.id,
        title="Historical invoice backfill",
        description="Replay 24 months of invoice events into new partition keys.",
        start_date=today - timedelta(days=1),
        due_date=today + timedelta(days=3),
        duration=4,
        status="blocked",
        priority="high",
        progress=0,
        assignee_id=elena.id,
    )
    c_webhooks = Task(
        project_id=cld_proj.id,
        title="Webhook worker cutover",
        description="Migrate outbound dunning webhooks to new queue workers.",
        start_date=today,
        due_date=today + timedelta(days=4),
        duration=4,
        status="blocked",
        priority="high",
        progress=0,
        assignee_id=rohan.id,
    )
    c_recon = Task(
        project_id=cld_proj.id,
        title="Shadow ledger reconciliation",
        description="Verify parity between legacy and migrated billing totals.",
        start_date=today + timedelta(days=4),
        due_date=today + timedelta(days=8),
        duration=4,
        status="waiting",
        priority="critical",
        progress=0,
        assignee_id=maya.id,
    )
    c_signoff = Task(
        project_id=cld_proj.id,
        title="Finance & SOC2 sign-off",
        description="Audit sign-off on reconciliation report before switchover.",
        start_date=today + timedelta(days=8),
        due_date=today + timedelta(days=10),
        duration=2,
        status="waiting",
        priority="high",
        progress=0,
        assignee_id=maya.id,
    )
    db.session.add_all([c_audit, c_backfill, c_webhooks, c_recon, c_signoff])
    db.session.flush()

    db.session.add_all(
        [
            Dependency(
                project_id=cld_proj.id,
                predecessor_task_id=c_audit.id,
                successor_task_id=c_backfill.id,
                dependency_type="FS",
            ),
            Dependency(
                project_id=cld_proj.id,
                predecessor_task_id=c_audit.id,
                successor_task_id=c_webhooks.id,
                dependency_type="FS",
            ),
            Dependency(
                project_id=cld_proj.id,
                predecessor_task_id=c_backfill.id,
                successor_task_id=c_recon.id,
                dependency_type="FS",
            ),
            Dependency(
                project_id=cld_proj.id,
                predecessor_task_id=c_webhooks.id,
                successor_task_id=c_recon.id,
                dependency_type="FS",
            ),
            Dependency(
                project_id=cld_proj.id,
                predecessor_task_id=c_recon.id,
                successor_task_id=c_signoff.id,
                dependency_type="FS",
            ),
        ]
    )
    db.session.add(
        Milestone(
            project_id=cld_proj.id,
            title="Finance Parity Audit",
            description="Zero discrepancy confirmed across shadow billing runs.",
            target_date=today + timedelta(days=8),
            status="pending",
            linked_task_id=c_recon.id,
        )
    )

    # ------------------------------------------------------------------
    # Project 3: Partner Portal Integration (Circular Dependency Example)
    # ------------------------------------------------------------------
    ppi_proj = Project(
        name="Partner Portal Integration",
        code="PPI",
        description=(
            "Multi-tenant partner onboarding workflow containing a detected circular "
            "dependency chain requiring architectural decoupling."
        ),
        start_date=today - timedelta(days=2),
        deadline=today + timedelta(days=14),
        status="active",
        owner_id=maya.id,
    )
    db.session.add(ppi_proj)
    db.session.flush()

    p_sso = Task(
        project_id=ppi_proj.id,
        title="SSO token handshake",
        description="Exchange partner SAML assertion for workspace session claims.",
        start_date=today,
        due_date=today + timedelta(days=3),
        duration=4,
        status="blocked",
        priority="high",
        assignee_id=rohan.id,
    )
    p_sync = Task(
        project_id=ppi_proj.id,
        title="Tenant directory sync",
        description="Provision partner organization seats and role mappings.",
        start_date=today + timedelta(days=4),
        due_date=today + timedelta(days=7),
        duration=4,
        status="blocked",
        priority="high",
        assignee_id=elena.id,
    )
    p_hook = Task(
        project_id=ppi_proj.id,
        title="Billing seat webhook",
        description="Emit active seat counts back to SSO claims metadata.",
        start_date=today + timedelta(days=8),
        due_date=today + timedelta(days=10),
        duration=3,
        status="blocked",
        priority="medium",
        assignee_id=maya.id,
    )
    p_portal = Task(
        project_id=ppi_proj.id,
        title="Partner sandbox rollout",
        description="Invite pilot partners into staging portal.",
        start_date=today + timedelta(days=11),
        due_date=today + timedelta(days=13),
        duration=3,
        status="waiting",
        priority="medium",
        assignee_id=maya.id,
    )
    db.session.add_all([p_sso, p_sync, p_hook, p_portal])
    db.session.flush()

    db.session.add_all(
        [
            Dependency(
                project_id=ppi_proj.id,
                predecessor_task_id=p_sso.id,
                successor_task_id=p_sync.id,
                dependency_type="FS",
            ),
            Dependency(
                project_id=ppi_proj.id,
                predecessor_task_id=p_sync.id,
                successor_task_id=p_hook.id,
                dependency_type="FS",
            ),
            Dependency(
                project_id=ppi_proj.id,
                predecessor_task_id=p_hook.id,
                successor_task_id=p_sso.id,
                dependency_type="FS",
                notes="Intentional sample loop: claims wait on webhook metadata.",
            ),
            Dependency(
                project_id=ppi_proj.id,
                predecessor_task_id=p_hook.id,
                successor_task_id=p_portal.id,
                dependency_type="FS",
            ),
        ]
    )
    db.session.add(
        Milestone(
            project_id=ppi_proj.id,
            title="Pilot Partner Sandbox",
            description="First 3 partner teams onboarded.",
            target_date=today + timedelta(days=13),
            status="pending",
            linked_task_id=p_portal.id,
        )
    )
    db.session.commit()

    # Run initial risk engine across all 3 seeded projects and populate notifications
    for proj in (web_proj, cld_proj, ppi_proj):
        run_project_risk_analysis(proj.id, persist=True, sync_blocks=True, notify=True)

    # Ensure Maya has a welcoming operational notification
    if Notification.query.filter_by(user_id=maya.id).count() == 0:
        db.session.add(
            Notification(
                user_id=maya.id,
                message="[WEB] Backend development forecast slip (+2d) exposes Frontend integration and Testing.",
                category="delay",
                link_url=f"/risks/impact/{t_be.id}",
            )
        )
        db.session.commit()


app = create_app()

def summarize_workspace_counts() -> dict[str, int]:
    """Return row counts across core DependencyWatch database tables."""
    return {
        "users": User.query.count(),
        "projects": Project.query.count(),
        "tasks": Task.query.count(),
        "dependencies": Dependency.query.count(),
        "milestones": Milestone.query.count(),
    }


if __name__ == "__main__":
    app.run(debug=True, host="127.0.0.1", port=5000)
