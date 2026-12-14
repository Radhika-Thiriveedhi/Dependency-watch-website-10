"""Milestone model representing key delivery checkpoints in a project."""

from __future__ import annotations

from datetime import datetime, timezone

from extensions import db

VALID_MILESTONE_STATUSES = ("pending", "on_track", "at_risk", "achieved", "missed")


class Milestone(db.Model):
    """Project delivery checkpoint tracked against dependency schedule dates."""

    __tablename__ = "milestones"

    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(
        db.Integer, db.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title = db.Column(db.String(160), nullable=False)
    description = db.Column(db.Text, nullable=False, default="")
    target_date = db.Column(db.Date, nullable=False)
    status = db.Column(db.String(32), nullable=False, default="pending")
    linked_task_id = db.Column(
        db.Integer, db.ForeignKey("tasks.id", ondelete="SET NULL"), nullable=True
    )
    created_at = db.Column(
        db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc)
    )

    project = db.relationship("Project", back_populates="milestones")
    linked_task = db.relationship("Task", foreign_keys=[linked_task_id])

    @property
    def is_achieved(self) -> bool:
        return self.status == "achieved"

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "project_id": self.project_id,
            "title": self.title,
            "description": self.description,
            "target_date": self.target_date.isoformat() if self.target_date else None,
            "status": self.status,
            "linked_task_id": self.linked_task_id,
            "linked_task_title": self.linked_task.title if self.linked_task else None,
        }
