"""Milestone lifecycle and notification inbox workflow tests."""

from __future__ import annotations

from datetime import date, timedelta

from tests.conftest import login_as


def test_create_milestone_and_update_status(seeded_client, seeded_app):
    from models import Milestone, Project

    login_as(seeded_client, "maya.lin@dependencywatch.local")
    with seeded_app.app_context():
        pid = Project.query.first().id

    resp = seeded_client.post(
        "/milestones/add",
        data={
            "project_id": pid,
            "title": "Beta Signoff Gate",
            "target_date": (date.today() + timedelta(days=10)).isoformat(),
            "status": "on_track",
        },
        follow_redirects=True,
    )
    assert resp.status_code == 200 and b"Beta Signoff Gate" in resp.data

    with seeded_app.app_context():
        ms = Milestone.query.filter_by(title="Beta Signoff Gate").first()
        assert ms is not None
        mid = ms.id

    up = seeded_client.post(f"/milestones/{mid}/status", data={"status": "achieved"}, follow_redirects=True)
    assert up.status_code == 200
    with seeded_app.app_context():
        assert Milestone.query.get(mid).status == "achieved"



def test_notifications_mark_read_and_mark_all_read(seeded_client, seeded_app):
    from models import Notification, User
    from services.notification_service import notify_user

    login_as(seeded_client, "maya.lin@dependencywatch.local")
    with seeded_app.app_context():
        uid = User.query.filter_by(email="maya.lin@dependencywatch.local").first().id
        note = notify_user(uid, "Synthetic test alert for verification", category="risk", deduplicate=False)
        from extensions import db
        db.session.commit()
        nid = note.id

    r_one = seeded_client.post(f"/notifications/{nid}/read", follow_redirects=True)
    assert r_one.status_code == 200

    r_all = seeded_client.post("/notifications/read-all", follow_redirects=True)
    assert r_all.status_code == 200
    with seeded_app.app_context():
        assert Notification.query.filter_by(user_id=uid, is_read=False).count() == 0



def test_milestone_detail_json_endpoint(seeded_client, seeded_app):
    from models import Milestone

    login_as(seeded_client, "maya.lin@dependencywatch.local")
    with seeded_app.app_context():
        mid = Milestone.query.first().id
    res = seeded_client.get(f"/api/milestones/{mid}")
    assert res.status_code == 200 and res.get_json()["id"] == mid
    assert seeded_client.get("/api/milestones/999999").status_code == 404


def test_summarize_user_notifications_zero_user_id():
    from services.notification_service import summarize_user_notifications

    assert summarize_user_notifications(0) == {'total': 0, 'unread': 0, 'categories': {}}
