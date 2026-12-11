"""Shared declarative column mixins for DependencyWatch SQLAlchemy models."""

from __future__ import annotations

from datetime import datetime, timezone

from extensions import db


def utc_now() -> datetime:
    """Return timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


class TimestampMixin:
    """Adds immutable creation timestamp column."""

    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)


class MutableTimestampMixin(TimestampMixin):
    """Adds creation and auto-updating modification timestamps."""

    updated_at = db.Column(db.DateTime, nullable=False, default=utc_now, onupdate=utc_now)
