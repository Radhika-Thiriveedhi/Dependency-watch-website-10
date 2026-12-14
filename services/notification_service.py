"""Notification creation and management service."""

from __future__ import annotations

from extensions import db
from models.notification import Notification
from models.project import Project


def notify_user(
    user_id: int,
    message: str,
    category: str = "risk",
    link_url: str | None = None,
    deduplicate: bool = True,
) -> Notification | None:
    """Create an operational notification if an identical unread alert does not already exist."""
    if not user_id or not message:
        return None

    if deduplicate:
        existing = Notification.query.filter_by(
            user_id=user_id,
            message=message,
            is_read=False,
        ).first()
        if existing:
            return existing

    note = Notification(
        user_id=user_id,
        message=message,
        category=category,
        link_url=link_url,
        is_read=False,
    )
    db.session.add(note)
    return note


def emit_project_risk_notifications(project: Project, analysis: dict) -> int:
    """Send deduplicated alerts to project owner for critical cycles, bottlenecks, and blocked tasks."""
    created_count = 0
    recipient_ids = {project.owner_id}

    if analysis.get("cycles", {}).get("has_cycle"):
        for cycle in analysis["cycles"].get("cycles", []):
            msg = f"[{project.code}] Circular dependency detected: {cycle['description']}"
            for uid in recipient_ids:
                if notify_user(uid, msg, category="cycle", link_url=f"/projects/{project.id}/dependencies/graph"):
                    created_count += 1

    high_risks = [r for r in analysis.get("risks", []) if r["risk_level"] in ("critical", "high")]
    for risk in high_risks[:4]:
        msg = f"[{project.code}] {risk['risk_type'].replace('_', ' ').title()}: {risk['description']}"
        target_url = f"/risks/project/{project.id}"
        if notify_user(project.owner_id, msg, category="risk", link_url=target_url):
            created_count += 1

    db.session.commit()
    return created_count


def get_unread_count(user_id: int) -> int:
    """Return count of unread notifications for a user."""
    if not user_id:
        return 0
    return Notification.query.filter_by(user_id=user_id, is_read=False).count()


def mark_notification_read(notification_id: int, user_id: int) -> bool:
    """Mark one user-owned notification as read."""
    note = Notification.query.filter_by(id=notification_id, user_id=user_id).first()
    if not note:
        return False
    note.is_read = True
    db.session.commit()
    return True


def mark_all_read(user_id: int) -> int:
    """Mark all unread notifications for user_id as read."""
    updated = Notification.query.filter_by(user_id=user_id, is_read=False).update(
        {"is_read": True}
    )
    db.session.commit()
    return updated



def summarize_user_notifications(user_id: int) -> dict:
    """Return total, unread, and category counts for a user's inbox."""
    if not user_id:
        return {"total": 0, "unread": 0, "categories": {}}
    notes = Notification.query.filter_by(user_id=user_id).all()
    categories: dict[str, int] = {}
    unread = 0
    for n in notes:
        if not n.is_read:
            unread += 1
        cat = n.category or "general"
        categories[cat] = categories.get(cat, 0) + 1
    return {"total": len(notes), "unread": unread, "categories": categories}
