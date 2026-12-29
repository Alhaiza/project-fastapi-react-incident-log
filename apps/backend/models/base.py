"""SQLAlchemy declarative base and shared column mixin (PostgreSQL).

Every ORM model lives in ``models/`` and subclasses ``Base``. ``TimestampMixin``
provides the three columns shared by every table:

- ``id``         — UUID v7 primary key (time-ordered, unguessable)
- ``created_at`` — insert timestamp (timezone-aware)
- ``updated_at`` — update timestamp, refreshed on write

Column naming is ``snake_case`` (Postgres convention). The camelCase API
shape (``createdAt``, ``groupId``, …) is produced at the repository/service
layer during the Mongo→Postgres port — never inside the ORM.
"""
import uuid as _uuid
from collections.abc import Sequence
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import BigInteger, CheckConstraint, DateTime, Identity, String, Uuid
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from util.uuid import uuid7


def utcnow() -> datetime:
    """Timezone-aware "now" used as default/onupdate for timestamps."""
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class TimestampMixin:
    id: Mapped[_uuid.UUID] = mapped_column(
        Uuid, primary_key=True, default=uuid7
    )
    # Deterministic legacy key (formerly the Mongo ``_id`` = MD5 of the
    # business key). Kept for dedup + backfill of old Mongo data; the real
    # primary key is ``id`` (UUID v7) above.
    # unique + index → unique INDEX ix_<table>_legacy_id, persis seperti migration 0002
    # (unique=True saja = UNIQUE CONSTRAINT → autogenerate mengira skema berbeda).
    legacy_id: Mapped[Optional[str]] = mapped_column(
        String(255), unique=True, index=True, nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utcnow,
        onupdate=utcnow,
        nullable=False,
    )


class IdentityKeyMixin:
    """Surrogate ``bigint`` identity primary key for new relational tables."""

    id: Mapped[int] = mapped_column(
        BigInteger, Identity(), primary_key=True, sort_order=-1
    )


def one_of(
    column_name: str,
    allowed_values: Sequence[str],
    *,
    name: str | None = None,
) -> CheckConstraint:
    """Build a CHECK constraint restricting a column to a closed set of strings."""
    if not allowed_values:
        raise ValueError("allowed_values must not be empty")
    escaped_literals = ", ".join(
        "'" + value.replace("'", "''") + "'" for value in allowed_values
    )
    return CheckConstraint(
        f"{column_name} IN ({escaped_literals})",
        name=name or f"ck_{column_name}_allowed_values",
    )
