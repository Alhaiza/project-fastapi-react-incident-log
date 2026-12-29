"""ORM models for the ``users`` and ``user_status`` tables."""
import uuid as _uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import BigInteger, Boolean, DateTime, String, Text, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from models.base import Base, TimestampMixin


class User(TimestampMixin, Base):
    __tablename__ = "users"

    created_by: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    username: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    fullname: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    password: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    permission_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    about: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    date_of_birth: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    gender: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    last_active: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    expired_date: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    phone: Mapped[str] = mapped_column(String(50), nullable=False)
    group_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    status: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    image: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    multi_login: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    email_verified: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    # Written by service/auth.py during login / 2FA setup (were present in the
    # Mongo ``users`` collection but missed in the initial Phase 2 model).
    last_login: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    login: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    two_factor_secret: Mapped[Optional[str]] = mapped_column(
        String(255), nullable=True
    )
    address: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    tags: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    additional: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)


class UserStatus(TimestampMixin, Base):
    """Online/last-active status, keyed by the user's ``id``.

    Note: in the Mongo code this collection was referenced by
    ``service.user.User`` but never initialised (no
    ``MONGO_COLLECTION_USER_STATUS`` in config). That latent bug is fixed
    when the user service is ported (Phase 6).
    """

    __tablename__ = "user_status"

    last_active: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
