"""Automated verification for CSV, JSON, Chart PNG, and PDF report exports."""

from __future__ import annotations

from tests.conftest import login_as


def test_download_report_csv_json_and_pdf(seeded_client, seeded_app):
    from models import Project

    login_as(seeded_client, "maya.lin@dependencywatch.local")
    with seeded_app.app_context():
        pid = Project.query.first().id

    csv_res = seeded_client.get(f"/reports/download/{pid}/csv")
    assert csv_res.status_code == 200
    assert b"Task Title,Status,Priority" in csv_res.data

    json_res = seeded_client.get(f"/reports/download/{pid}/json")
    assert json_res.status_code == 200
    assert b'"health_score"' in json_res.data

    pdf_res = seeded_client.get(f"/reports/download/{pid}/pdf")
    assert pdf_res.status_code == 200
    assert pdf_res.data.startswith(b"%PDF")



def test_download_chart_and_invalid_format_404(seeded_client, seeded_app):
    from models import Project

    login_as(seeded_client, "maya.lin@dependencywatch.local")
    with seeded_app.app_context():
        pid = Project.query.first().id

    png_res = seeded_client.get(f"/reports/download/{pid}/chart")
    assert png_res.status_code == 200
    assert png_res.data.startswith(b"\x89PNG")

    bad_res = seeded_client.get(f"/reports/download/{pid}/xml")
    assert bad_res.status_code == 404



def test_anonymous_report_download_redirects_to_login(seeded_client):
    resp = seeded_client.get("/reports/download/1/csv", follow_redirects=False)
    assert resp.status_code == 302
    assert "/login" in resp.headers["Location"]


def test_build_export_filename_slugifies_code():
    from services.report_service import build_export_filename

    assert build_export_filename('My Project!', 7, 'audit.pdf') == 'dependencywatch_my-project_7_audit.pdf'
