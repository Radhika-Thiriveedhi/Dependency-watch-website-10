"""Task model representing schedulable work items inside a project."""

from __future__ import annotations

from datetime import date, datetime, timezone

from extensions import db

VALID_TASK_STATUSES = ("waiting", "in_progress", "blocked", "completed")
VALID_TASK_PRIORITIES = ("low", "medium", "high", "critical")


class Task(db.Model):
    """Individual deliverable task linked via dependencies within a project."""

    __tablename__ = "tasks"

    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(
        db.Integer, db.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title = db.Column(db.String(180), nullable=False)
    description = db.Column(db.Text, nullable=False, default="")
    start_date = db.Column(db.Date, nullable=False, default=date.today)
    due_date = db.Column(db.Date, nullable=False)
    duration = db.Column(db.Integer, nullable=False, default=3)
    status = db.Column(db.String(32), nullable=False, default="waiting", index=True)
    priority = db.Column(db.String(32), nullable=False, default="medium")
    progress = db.Column(db.Integer, nullable=False, default=0)
    estimated_delay_days = db.Column(db.Integer, nullable=False, default=0)
    actual_start_date = db.Column(db.Date, nullable=True)
    actual_end_date = db.Column(db.Date, nullable=True)
    assignee_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True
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

    project = db.relationship("Project", back_populates="tasks")
    assignee = db.relationship(
        "User", back_populates="assigned_tasks", foreign_keys=[assignee_id]
    )

    # Dependencies where this task is the predecessor (A -> B means B waits on A)
    outgoing_dependencies = db.relationship(
        "Dependency",
        foreign_keys="Dependency.predecessor_task_id",
        back_populates="predecessor_task",
        cascade="all, delete-orphan",
    )
    # Dependencies where this task is the successor (this task waits on predecessors)
    incoming_dependencies = db.relationship(
        "Dependency",
        foreign_keys="Dependency.successor_task_id",
        back_populates="successor_task",
        cascade="all, delete-orphan",
    )
    risks = db.relationship(
        "Risk",
        back_populates="task",
        cascade="all, delete-orphan",
    )

    @property
    def task_code(self) -> str:
        prefix = self.project.code if self.project and self.project.code else "DW"
        return f"{prefix}-{self.id}"

    @property
    def is_overdue(self) -> bool:
        if self.status == "completed" or not self.due_date:
            return False
        return self.due_date < date.today()

    @property
    def days_overdue(self) -> int:
        if not self.is_overdue:
            return 0
        return (date.today() - self.due_date).days

    @property
    def effective_delay_days(self) -> int:
        return max(self.estimated_delay_days or 0, self.days_overdue)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "code": self.task_code,
            "project_id": self.project_id,
            "title": self.title,
            "description": self.description,
            "start_date": self.start_date.isoformat() if self.start_date else None,
            "due_date": self.due_date.isoformat() if self.due_date else None,
            "duration": self.duration,
            "status": self.status,
            "priority": self.priority,
            "progress": self.progress,
            "estimated_delay_days": self.estimated_delay_days,
            "is_overdue": self.is_overdue,
            "days_overdue": self.days_overdue,
            "assignee_id": self.assignee_id,
            "assignee_name": self.assignee.name if self.assignee else "Unassigned",
        }
