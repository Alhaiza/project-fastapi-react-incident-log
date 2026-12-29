"""Base repository: session management + generic CRUD over SQLAlchemy ORM.

Layering rule (see the migration plan): the repository is the **only** layer
that touches ORM models. Services import repositories and talk in camelCase
dicts; repositories translate to the snake_case columns of the ORM.

The generic methods cover every Mongo idiom the services actually use:

=====================  ==========================================
Mongo idiom            SQLAlchemy equivalent
=====================  ==========================================
``find_one(query)``    :meth:`find_one` / :meth:`get_by_id`
``find().skip().limit``:meth:`find`
``count_documents()``  :meth:`count`
``update_one(upsert)`` :meth:`upsert` (``INSERT .. ON CONFLICT``)
``delete_one()``       :meth:`delete`
=====================  ==========================================

Complex filter operators (``$regex``, ``$in``, ``$gte`` …) are built by the
query-builder in Phase 5 and passed here through the ``where`` parameter as
SQLAlchemy expressions.
"""
from __future__ import annotations

import uuid as _uuid
from contextlib import contextmanager
from typing import Any, Optional, Type, TypeVar

from sqlalchemy import delete as sa_delete
from sqlalchemy import func, select, update as sa_update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from models.base import Base, utcnow
from util.case import camel_to_snake, snake_to_camel, to_uuid
from util.database import SessionLocal

ModelType = TypeVar("ModelType", bound=Base)


class BaseSQLRepository:
    """Generic repository bound to ``self.model``.

    Accepts an optional session so callers can share one transaction across
    several repositories::

        with session_scope() as session:
            repo = UserRepository(session)
            repo.upsert(user_id, data)
            # commit/rollback handled by session_scope
    """

    model: Type[ModelType] = None  # type: ignore[assignment]

    def __init__(self, session: Optional[Session] = None):
        self._session = session
        self._owns_session = session is None

    # ------------------------------------------------------------------
    # session management
    # ------------------------------------------------------------------
    @property
    def session(self) -> Session:
        if self._session is None:
            if SessionLocal is None:
                raise RuntimeError(
                    "DATABASE_URL is not set — repositories need the "
                    "SQLAlchemy engine. Set BE_DATABASE_URL in .env."
                )
            self._session = SessionLocal()
            self._owns_session = True
        return self._session

    def commit(self) -> None:
        self.session.commit()

    def rollback(self) -> None:
        self.session.rollback()

    def close(self) -> None:
        if self._session is not None and self._owns_session:
            self._session.close()
            self._session = None

    @contextmanager
    def transaction(self):
        """Commit on success, rollback on error, always close."""
        try:
            yield self.session
            self.session.commit()
        except Exception:
            self.session.rollback()
            raise
        finally:
            self.close()

    # ------------------------------------------------------------------
    # mapping helpers
    # ------------------------------------------------------------------
    @classmethod
    def _col(cls, field: str):
        """Resolve a camelCase field name to its ORM column attribute."""
        return getattr(cls.model, camel_to_snake(field))

    def _coerce_value(self, field: str, value: Any) -> Any:
        if field == "id":
            return to_uuid(value)
        return value

    def _snake_dict(self, data: dict) -> dict:
        """Convert a camelCase dict to snake_case columns (drops ``id``)."""
        return {
            camel_to_snake(k): v for k, v in data.items() if k != "id"
        }

    def _row_to_dict(self, row: Optional[ModelType]) -> dict:
        """ORM row -> camelCase dict (``{}`` for ``None``, matching Mongo)."""
        if row is None:
            return {}
        result = {}
        for col in row.__table__.columns:
            value = getattr(row, col.name)
            if isinstance(value, _uuid.UUID):
                value = str(value)
            result[snake_to_camel(col.name)] = value
        return result

    # ------------------------------------------------------------------
    # queries
    # ------------------------------------------------------------------
    def get_by_id(self, id_value: Any) -> dict:
        row = self.session.get(self.model, to_uuid(id_value))
        return self._row_to_dict(row)

    def get_by_legacy_id(self, legacy_id: str) -> dict:
        """Find a record by its deterministic ``legacy_id`` (old Mongo MD5)."""
        stmt = select(self.model).where(self.model.legacy_id == legacy_id)
        row = self.session.execute(stmt).scalar_one_or_none()
        return self._row_to_dict(row)

    def find_one(self, **filters: Any) -> dict:
        """Single record by equality filters. ``find_one(email=...)``."""
        stmt = select(self.model)
        for field, value in filters.items():
            stmt = stmt.where(
                self._col(field) == self._coerce_value(field, value)
            )
        row = self.session.execute(stmt).scalar_one_or_none()
        return self._row_to_dict(row)

    def build_filter(self, dto, **kwargs) -> list:
        """Build SQLAlchemy WHERE expressions from a request DTO.

        Thin bridge to the Phase 5 query-builder. Services pass the raw DTO
        (and any ``text_type``/``additional_ignore``/… they used with the old
        ``mongo_query_builder``); this method binds ``self.model`` so the
        service never has to touch the ORM. Returns a list of expressions
        suitable for :meth:`find` / :meth:`count` (``where=...``).
        """
        from util.sql_query_builder import build_query

        return build_query(self.model, dto, **kwargs)

    def find(
        self,
        filters: Optional[dict] = None,
        where: Any = None,
        skip: int = 0,
        limit: Optional[int] = None,
        order_by: Optional[str] = None,
        order: str = "asc",
    ) -> list:
        """List records with pagination + optional sort.

        ``filters`` is a simple ``{camelCaseField: value}`` equality dict.
        ``where`` accepts SQLAlchemy expression(s) from the Phase 5
        query-builder for complex operators.
        """
        stmt = select(self.model)

        if where is not None:
            if isinstance(where, (list, tuple)):
                stmt = stmt.where(*where)
            else:
                stmt = stmt.where(where)

        if filters:
            for field, value in filters.items():
                stmt = stmt.where(
                    self._col(field) == self._coerce_value(field, value)
                )

        if order_by:
            col = self._col(order_by)
            stmt = stmt.order_by(col.desc() if order.lower() == "desc" else col.asc())
        if skip:
            stmt = stmt.offset(skip)
        if limit is not None:
            stmt = stmt.limit(limit)

        rows = self.session.execute(stmt).scalars().all()
        return [self._row_to_dict(r) for r in rows]

    def count(self, filters: Optional[dict] = None, where: Any = None) -> int:
        stmt = select(func.count()).select_from(self.model)

        if where is not None:
            if isinstance(where, (list, tuple)):
                stmt = stmt.where(*where)
            else:
                stmt = stmt.where(where)

        if filters:
            for field, value in filters.items():
                stmt = stmt.where(
                    self._col(field) == self._coerce_value(field, value)
                )

        return self.session.execute(stmt).scalar_one()

    def create(self, data: dict) -> dict:
        """Insert a new row. ``created_at``/``updated_at`` set here."""
        payload = self._snake_dict(data)
        now = utcnow()
        payload["created_at"] = now
        payload["updated_at"] = now
        obj = self.model(**payload)
        self.session.add(obj)
        self.session.flush()
        return self._row_to_dict(obj)

    def upsert(self, id_value: Any, data: dict) -> dict:
        """``INSERT .. ON CONFLICT (id) DO UPDATE``.

        Mirrors Mongo's ``update_one(upsert=True)``. ``created_at`` is only
        written on insert; ``updated_at`` is refreshed on every call.
        """
        payload = self._snake_dict(data)
        now = utcnow()
        payload["id"] = to_uuid(id_value)
        payload["created_at"] = now
        payload["updated_at"] = now

        stmt = pg_insert(self.model).values(**payload)
        update_cols = {
            col: stmt.excluded[col]
            for col in payload
            if col not in ("id", "created_at")
        }
        stmt = stmt.on_conflict_do_update(
            index_elements=["id"], set_=update_cols
        )

        self.session.execute(stmt)
        self.session.flush()
        return self.get_by_id(id_value)

    def update(self, id_value: Any, data: dict) -> dict:
        """Partial update by id — ``UPDATE ... SET``, no insert.

        Unlike :meth:`upsert`, this never inserts a row. Auth flows use it to
        mutate a single field on an already-fetched account (``password``,
        ``emailVerified``, ``two_factor_secret``, login status) without
        disturbing the other columns.
        """
        payload = self._snake_dict(data)
        if not payload:
            return self.get_by_id(id_value)
        payload["updated_at"] = utcnow()
        stmt = (
            sa_update(self.model)
            .where(self.model.id == to_uuid(id_value))
            .values(**payload)
        )
        self.session.execute(stmt)
        self.session.flush()
        return self.get_by_id(id_value)

    def delete(self, id_value: Any) -> None:
        stmt = sa_delete(self.model).where(self.model.id == to_uuid(id_value))
        self.session.execute(stmt)
