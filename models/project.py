"""Project model representing tracked engineering or business initiatives."""

from __future__ import annotations

from datetime import date, datetime, timezone

from extensions import db

VALID_PROJECT_STATUSES = ("active", "at_risk", "completed", "on_hold")


class Project(db.Model):
    """Top-level project container owning tasks, dependencies, and milestones."""

    __tablename__ = "projects"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(160), nullable=False)
    code = db.Column(db.String(16), nullable=False, default="PRJ")
    description = db.Column(db.Text, nullable=False, default="")
    start_date = db.Column(db.Date, nullable=False, default=date.today)
    deadline = db.Column(db.Date, nullable=False)
    status = db.Column(db.String(32), nullable=False, default="active")
    owner_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    created_at = db.Column(
        db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc)
    )
    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    owner = db.relationship("User", back_populates="owned_projects", foreign_keys=[owner_id])
    tasks = db.relationship(
        "Task",
        back_populates="project",
        cascade="all, delete-orphan",
        order_by="Task.start_date, Task.id",
    )
    dependencies = db.relationship(
        "Dependency",
        back_populates="project",
        cascade="all, delete-orphan",
    )
    milestones = db.relationship(
        "Milestone",
        back_populates="project",
        cascade="all, delete-orphan",
        order_by="Milestone.target_date, Milestone.id",
    )
    risks = db.relationship(
        "Risk",
        back_populates="project",
        cascade="all, delete-orphan",
    )

    @property
    def planned_span_days(self) -> int:
        if self.start_date and self.deadline:
            return max(1, (self.deadline - self.start_date).days + 1)
        return 1

    @property
    def completion_rate(self) -> int:
        if not self.tasks:
            return 0
        done = sum(1 for t in self.tasks if t.status == "completed")
        return round((done / len(self.tasks)) * 100)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "code": self.code,
            "description": self.description,
            "start_date": self.start_date.isoformat() if self.start_date else None,
            "deadline": self.deadline.isoformat() if self.deadline else None,
            "status": self.status,
            "owner_id": self.owner_id,
            "owner_name": self.owner.name if self.owner else None,
            "completion_rate": self.completion_rate,
            "task_count": len(self.tasks),
        }
