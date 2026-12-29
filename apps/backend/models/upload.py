"""ORM model for the ``uploads`` table."""
from typing import Optional

from sqlalchemy import BigInteger, Boolean, Float, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from models.base import Base, TimestampMixin


class Upload(TimestampMixin, Base):
    __tablename__ = "uploads"

    folder: Mapped[Optional[str]] = mapped_column(
        String(255), nullable=True, default="agent"
    )
    tags: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    widget_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    extract_file: Mapped[Optional[bool]] = mapped_column(
        Boolean, nullable=True, default=False
    )
    rescale_file: Mapped[Optional[bool]] = mapped_column(
        Boolean, nullable=True, default=False
    )
    scale_factor: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    workspace_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    dashboard_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    connection_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    filename: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_by: Mapped[str] = mapped_column(String(255), nullable=False)

    # Set by the service after the object is stored in S3 (not part of the DTO).
    path: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    mime_type: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    filesize: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
