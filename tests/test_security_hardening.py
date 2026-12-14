"""Security regression tests for redirects, headers, CSV sanitization, and PDF XML escaping."""

from __future__ import annotations

import pytest

from utils.helpers import sanitize_csv_cell
from utils.validators import is_safe_redirect_url


@pytest.mark.parametrize(
    "candidate,expected",
    [
        ("/dashboard", True),
        ("/projects/1?tab=tasks", True),
        ("//evil.example/phish", False),
        ("/\\evil.example", False),
        ("https://evil.example", False),
        ("", False),
        (None, False),
    ],
)
def test_redirect_url_validation(candidate, expected):
    assert is_safe_redirect_url(candidate) is expected


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("=SUM(A1:A5)", "'=SUM(A1:A5)"),
        ("+cmd|' /C calc'!A0", "'+cmd|' /C calc'!A0"),
        ("-1+1", "'-1+1"),
        ("@ADMIN", "'@ADMIN"),
        ("Normal Title", "Normal Title"),
        (None, ""),
    ],
)
def test_csv_formula_neutralization(raw, expected):
    assert sanitize_csv_cell(raw) == expected



def test_login_blocks_scheme_relative_next_redirect(seeded_client):
    resp = seeded_client.post(
        "/login?next=//evil.example/steal",
        data={"email": "maya.lin@dependencywatch.local", "password": "DemoPass123!"},
        follow_redirects=False,
    )
    assert resp.status_code == 302
    assert "evil.example" not in resp.headers["Location"]
    assert "/dashboard" in resp.headers["Location"]


def test_pdf_export_escapes_xml_special_characters(seeded_client, seeded_app):
    from datetime import date, timedelta
    from extensions import db
    from models import Project, User
    from services.report_service import export_project_pdf

    with seeded_app.app_context():
        owner = User.query.first()
        proj = Project(
            name="R&D <Platform> Upgrade",
            code="RDX",
            start_date=date.today(),
            deadline=date.today() + timedelta(days=10),
            owner_id=owner.id,
        )
        db.session.add(proj)
        db.session.commit()
        pdf_path = export_project_pdf(proj.id)
        assert pdf_path is not None and pdf_path.exists()
        assert pdf_path.read_bytes().startswith(b"%PDF")



def test_csv_download_neutralizes_injected_task_formula_prefix(seeded_client, seeded_app):
    from datetime import date, timedelta
    from extensions import db
    from models import Project, Task

    with seeded_app.app_context():
        proj = Project.query.first()
        evil = Task(
            project_id=proj.id,
            title="=cmd|' /C calc'!A0",
            start_date=date.today(),
            due_date=date.today() + timedelta(days=2),
            duration=2,
        )
        db.session.add(evil)
        db.session.commit()
        pid = proj.id

    from tests.conftest import login_as

    login_as(seeded_client, "maya.lin@dependencywatch.local")
    csv_resp = seeded_client.get(f"/reports/download/{pid}/csv")
    assert csv_resp.status_code == 200
    assert b"'=cmd|" in csv_resp.data


def test_security_headers_on_authenticated_dashboard(seeded_client):
    from tests.conftest import login_as

    login_as(seeded_client, 'maya.lin@dependencywatch.local')
    dash = seeded_client.get('/dashboard')
    assert dash.status_code == 200
    assert dash.headers.get('X-Frame-Options') == 'SAMEORIGIN'
