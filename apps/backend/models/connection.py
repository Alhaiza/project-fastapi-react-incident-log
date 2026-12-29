"""ORM model for the ``connections`` table.

Connections hold credentials/host info for external services (custom S3
buckets, databases). ``be-fastapi`` only *reads* them (in ``service.upload``
to resolve a custom S3 target); the collection itself is managed elsewhere.

The columns below are the subset ``be-fastapi`` actually touches.
"""
from typing import Optional

from sqlalchemy import Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from models.base import Base, TimestampMixin


class Connection(TimestampMixin, Base):
    __tablename__ = "connections"

    database_type: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    username: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    password: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    host: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    port: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    database: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
