"""Risk resolution toggle, manual risk scan, and digest count tests."""

from __future__ import annotations

from tests.conftest import login_as


def test_manual_risk_scan_and_toggle_resolved(seeded_client, seeded_app):
    from models import Project, Risk

    login_as(seeded_client, "maya.lin@dependencywatch.local")
    with seeded_app.app_context():
        pid = Project.query.first().id

    scan_res = seeded_client.post(f"/risks/scan/{pid}", follow_redirects=True)
    assert scan_res.status_code == 200
    assert b"Risk scan complete" in scan_res.data

    with seeded_app.app_context():
        rk = Risk.query.filter_by(project_id=pid).first()
        assert rk is not None
        rid = rk.id
        orig_state = rk.is_resolved

    tog = seeded_client.post(f"/risks/{rid}/resolve", follow_redirects=True)
    assert tog.status_code == 200
    with seeded_app.app_context():
        assert Risk.query.get(rid).is_resolved is (not orig_state)
