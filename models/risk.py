"""Risk model storing detected bottlenecks, cycles, delays, and schedule threats."""

from __future__ import annotations

from datetime import datetime, timezone

from extensions import db

VALID_RISK_LEVELS = ("low", "medium", "high", "critical")
VALID_RISK_TYPES = (
    "circular_dependency",
    "blocked_task",
    "bottleneck",
    "overdue",
    "critical_path",
    "schedule_conflict",
    "milestone_threat",
)


class Risk(db.Model):
    """Detected project or task risk produced by the Dependency Risk Analysis Engine."""

    __tablename__ = "risks"

    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(
        db.Integer, db.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    task_id = db.Column(
        db.Integer, db.ForeignKey("tasks.id", ondelete="CASCADE"), nullable=True, index=True
    )
    risk_type = db.Column(db.String(64), nullable=False)
    risk_level = db.Column(db.String(32), nullable=False, default="medium")
    description = db.Column(db.Text, nullable=False)
    impact_score = db.Column(db.Float, nullable=False, default=0.0)
    mitigation_hint = db.Column(db.Text, nullable=False, default="")
    is_resolved = db.Column(db.Boolean, nullable=False, default=False)
    detected_at = db.Column(
        db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc)
    )

    project = db.relationship("Project", back_populates="risks")
    task = db.relationship("Task", back_populates="risks")

    @property
    def risk_type_label(self) -> str:
        return self.risk_type.replace("_", " ").title()

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "project_id": self.project_id,
            "task_id": self.task_id,
            "task_title": self.task.title if self.task else "Project-wide",
            "risk_type": self.risk_type,
            "risk_type_label": self.risk_type_label,
            "risk_level": self.risk_level,
            "description": self.description,
            "impact_score": round(self.impact_score, 1),
            "mitigation_hint": self.mitigation_hint,
            "is_resolved": self.is_resolved,
            "detected_at": self.detected_at.isoformat() if self.detected_at else None,
        }


    @property
    def is_critical_severity(self) -> bool:
        return self.risk_level == "critical"
