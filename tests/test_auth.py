"""Authentication, registration, demo login, and route protection tests."""

from __future__ import annotations

import pytest

from app import create_app
from extensions import db
from models import User


@pytest.fixture
def app():
    application = create_app("testing")
    with application.app_context():
        db.create_all()
        yield application
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


def test_landing_page_loads(client):
    resp = client.get("/")
    assert resp.status_code == 200
    assert b"DependencyWatch" in resp.data


def test_dashboard_requires_login(client):
    resp = client.get("/dashboard", follow_redirects=False)
    assert resp.status_code == 302
    assert "/login" in resp.headers["Location"]


def test_register_login_and_logout(client, app):
    reg_resp = client.post(
        "/register",
        data={
            "name": "Alex Mercer",
            "email": "alex@example.com",
            "job_title": "Delivery Lead",
            "role": "manager",
            "password": "Password123!",
            "confirm_password": "Password123!",
        },
        follow_redirects=True,
    )
    assert reg_resp.status_code == 200
    assert b"Dependency Command Radar" in reg_resp.data

    with app.app_context():
        user = User.query.filter_by(email="alex@example.com").first()
        assert user is not None
        assert user.check_password("Password123!")

    logout_resp = client.post("/logout", follow_redirects=True)
    assert logout_resp.status_code == 200
    assert b"Sign in to DependencyWatch" in logout_resp.data

    bad_login = client.post(
        "/login",
        data={"email": "alex@example.com", "password": "wrong"},
    )
    assert bad_login.status_code == 401

    good_login = client.post(
        "/login",
        data={"email": "alex@example.com", "password": "Password123!"},
        follow_redirects=True,
    )
    assert good_login.status_code == 200
    assert b"Dependency Command Radar" in good_login.data


def test_duplicate_email_rejected(client):
    payload = {
        "name": "Sam",
        "email": "sam@example.com",
        "password": "Password123!",
        "confirm_password": "Password123!",
    }
    client.post("/register", data=payload)
    client.post("/logout")
    dup = client.post("/register", data=payload)
    assert dup.status_code == 400
    assert b"already exists" in dup.data



def test_security_response_headers_present(client):
    resp = client.get("/")
    assert resp.status_code == 200
    assert resp.headers.get("X-Content-Type-Options") == "nosniff"
    assert resp.headers.get("X-Frame-Options") == "SAMEORIGIN"
    assert resp.headers.get("Cross-Origin-Opener-Policy") == "same-origin"
    assert "geolocation=()" in (resp.headers.get("Permissions-Policy") or "")
