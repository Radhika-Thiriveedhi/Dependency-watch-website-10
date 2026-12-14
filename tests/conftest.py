"""Shared pytest fixtures for DependencyWatch test suites."""

from __future__ import annotations

from datetime import date, timedelta

import pytest

from app import create_app
from extensions import db
from models import Dependency, Milestone, Project, Task, User


def login_as(client, email: str, password: str = "DemoPass123!"):
    """Sign in a user into the Flask test client."""
    return client.post(
        "/login",
        data={"email": email, "password": password},
        follow_redirects=False,
    )


def create_user_project_env(name: str, email: str, proj_name: str, code: str):
    """Build a fresh testing app, manager user, and single starter project."""
    application = create_app("testing")
    with application.app_context():
        db.create_all()
        user = User(name=name, email=email, role="manager")
        user.set_password("Secret123!")
        db.session.add(user)
        db.session.flush()
        today = date.today()
        proj = Project(
            name=proj_name,
            code=code,
            start_date=today,
            deadline=today + timedelta(days=14),
            owner_id=user.id,
        )
        db.session.add(proj)
        db.session.commit()
        client = application.test_client()
        login_as(client, email, "Secret123!")
        return application, client, user.id, proj.id


@pytest.fixture
def seeded_app():
    """Testing application populated with realistic demo workspace entities."""
    application = create_app("testing")
    with application.app_context():
        db.create_all()
        from app import seed_demo_workspace

        seed_demo_workspace()
        yield application
        db.session.remove()
        db.drop_all()


@pytest.fixture
def seeded_client(seeded_app):
    return seeded_app.test_client()
