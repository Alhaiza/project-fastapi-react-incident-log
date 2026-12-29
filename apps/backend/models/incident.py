"""ORM model for the ``incidents`` table."""
from datetime import datetime

from sqlalchemy import DateTime, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from models.base import Base, IdentityKeyMixin, one_of, utcnow

INCIDENT_SEVERITIES: tuple[str, ...] = ("LOW", "MEDIUM", "HIGH", "CRITICAL")
INCIDENT_STATUSES: tuple[str, ...] = ("OPEN", "INVESTIGATING", "RESOLVED", "CLOSED")
INCIDENT_ENVIRONMENTS: tuple[str, ...] = ("PRODUCTION", "STAGING", "DEVELOPMENT")


class Incident(IdentityKeyMixin, Base):
    __tablename__ = "incidents"
    __table_args__ = (
        one_of("severity", INCIDENT_SEVERITIES, name="ck_incidents_severity"),
        one_of("status", INCIDENT_STATUSES, name="ck_incidents_status"),
        one_of("environment", INCIDENT_ENVIRONMENTS, name="ck_incidents_environment"),
    )

    code: Mapped[str] = mapped_column(
        String(32), unique=True, index=True, nullable=False
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    severity: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="MEDIUM",
        server_default="MEDIUM",
        index=True,
    )
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="OPEN",
        server_default="OPEN",
        index=True,
    )
    assignee_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    due_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    source_system: Mapped[str | None] = mapped_column(String(100), nullable=True)
    affected_service: Mapped[str | None] = mapped_column(
        String(100), nullable=True, index=True
    )
    environment: Mapped[str | None] = mapped_column(
        String(20), nullable=True, index=True
    )
    external_reference: Mapped[str | None] = mapped_column(String(128), nullable=True)
    resolution_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utcnow,
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utcnow,
        onupdate=utcnow,
        server_default=func.now(),
        nullable=False,
    )
