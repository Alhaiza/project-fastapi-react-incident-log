"""ORM model for the ``permissions`` table."""
from typing import Optional

from sqlalchemy import String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from models.base import Base, TimestampMixin


class Permission(TimestampMixin, Base):
    __tablename__ = "permissions"

    created_by: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    # ``privileges`` is a list of dicts in practice (see update_partial in the
    # Mongo service) but is typed loosely because callers can pass a single
    # dict too — JSONB accepts either shape.
    privileges: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    type: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    alias: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    parent_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    image: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
