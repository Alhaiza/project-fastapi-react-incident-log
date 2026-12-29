"""Repositories for the ``users`` and ``user_status`` tables.

``UserRepository`` adds the unique-field lookups that ``service.user`` and
``service.auth`` rely on (email / username / phone / uniqueness check).
Auth-specific mutations (password reset, two-factor secret, account lock)
are thin wrappers over the generic :meth:`upsert` and are added when the
auth service is ported (Phase 6).
"""
from typing import Any, Literal, Optional

from sqlalchemy import or_, select

from models.user import User as UserModel
from models.user import UserStatus as UserStatusModel
from repositories.base import BaseSQLRepository
from util.case import to_uuid


class UserRepository(BaseSQLRepository):
    model = UserModel

    def get_by_email(self, email: str) -> dict:
        return self.find_one(email=email)

    def get_by_username(self, username: str) -> dict:
        return self.find_one(username=username)

    def get_by_phone(self, phone: str) -> dict:
        return self.find_one(phone=phone)

    def check_unique(
        self, field: Literal["email", "username", "phone"], value: Any
    ) -> bool:
        """Return ``True`` if a user already owns ``value`` for ``field``."""
        return bool(self.find_one(**{field: value}))

    def find_by_identity(self, identity: str) -> dict:
        """Find a user by email OR username OR phone (login identifier)."""
        stmt = select(self.model).where(
            or_(
                self.model.email == identity,
                self.model.username == identity,
                self.model.phone == identity,
            )
        )
        row = self.session.execute(stmt).scalar_one_or_none()
        return self._row_to_dict(row)

    def find_conflicting(
        self, email: Any, username: Any, phone: Any, exclude_id: Any
    ) -> dict:
        """Find another user (``id != exclude_id``) matching email/username/phone.

        Mirrors the Mongo ``$and: [{$or: [...]}, {_id: {$ne: id}}]`` uniqueness
        check in ``add_or_update_process``. Non-None fields only, so a missing
        username does not match every other username-less account.
        """
        conditions = []
        if email:
            conditions.append(self.model.email == email)
        if username:
            conditions.append(self.model.username == username)
        if phone:
            conditions.append(self.model.phone == phone)
        if not conditions:
            return {}
        stmt = select(self.model).where(
            or_(*conditions),
            self.model.id != to_uuid(exclude_id),
        )
        row = self.session.execute(stmt).scalar_one_or_none()
        return self._row_to_dict(row)

    def active_filter(self, since_dt):
        """Where-expression: ``users.id IN (SELECT id FROM user_status WHERE
        last_active >= since_dt)`` — the ``online`` filter on ``get_all``."""
        ids = select(UserStatusModel.id).where(
            UserStatusModel.last_active >= since_dt
        )
        return self.model.id.in_(ids)


class UserStatusRepository(BaseSQLRepository):
    model = UserStatusModel

    def get_active_ids(self, since_dt) -> list:
        """Return user ids (``user_status.id`` == ``users.id``) active since
        ``since_dt``."""
        stmt = select(self.model.id).where(self.model.last_active >= since_dt)
        rows = self.session.execute(stmt).scalars().all()
        return [str(r) for r in rows]
