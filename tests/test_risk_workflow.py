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



def test_blocked_tasks_and_impact_simulator_routes(seeded_client, seeded_app):
    from models import Project, Task

    login_as(seeded_client, "maya.lin@dependencywatch.local")
    with seeded_app.app_context():
        pid = Project.query.first().id
        tid = Task.query.filter_by(project_id=pid).first().id

    res_blk = seeded_client.get(f"/risks/project/{pid}/blocked")
    assert res_blk.status_code == 200

    sim = seeded_client.get(f"/api/risks/impact/{tid}?delay_days=4")
    assert sim.status_code == 200
    assert sim.get_json()["delay_days"] == 4
