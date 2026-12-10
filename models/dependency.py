"""Dependency model linking predecessor tasks to successor tasks."""

from __future__ import annotations

from datetime import datetime, timezone

from extensions import db

VALID_DEPENDENCY_TYPES = ("FS", "SS", "FF", "SF")

DEPENDENCY_TYPE_LABELS = {
    "FS": "Finish-to-Start (FS)",
    "SS": "Start-to-Start (SS)",
    "FF": "Finish-to-Finish (FF)",
    "SF": "Start-to-Finish (SF)",
}


class Dependency(db.Model):
    """Directed dependency edge: predecessor_task must satisfy condition before successor_task."""

    __tablename__ = "dependencies"
    __table_args__ = (
        db.UniqueConstraint(
            "predecessor_task_id",
            "successor_task_id",
            name="uq_predecessor_successor",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(
        db.Integer, db.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    predecessor_task_id = db.Column(
        db.Integer, db.ForeignKey("tasks.id", ondelete="CASCADE"), nullable=False, index=True
    )
    successor_task_id = db.Column(
        db.Integer, db.ForeignKey("tasks.id", ondelete="CASCADE"), nullable=False, index=True
    )
    dependency_type = db.Column(db.String(8), nullable=False, default="FS")
    lag_days = db.Column(db.Integer, nullable=False, default=0)
    notes = db.Column(db.String(255), nullable=False, default="")
    created_at = db.Column(
        db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc)
    )

    project = db.relationship("Project", back_populates="dependencies")
    predecessor_task = db.relationship(
        "Task",
        foreign_keys=[predecessor_task_id],
        back_populates="outgoing_dependencies",
    )
    successor_task = db.relationship(
        "Task",
        foreign_keys=[successor_task_id],
        back_populates="incoming_dependencies",
    )

    @property
    def type_label(self) -> str:
        return DEPENDENCY_TYPE_LABELS.get(self.dependency_type, self.dependency_type)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "project_id": self.project_id,
            "predecessor_task_id": self.predecessor_task_id,
            "predecessor_title": self.predecessor_task.title if self.predecessor_task else None,
            "successor_task_id": self.successor_task_id,
            "successor_title": self.successor_task.title if self.successor_task else None,
            "dependency_type": self.dependency_type,
            "type_label": self.type_label,
            "lag_days": self.lag_days,
            "notes": self.notes,
        }
