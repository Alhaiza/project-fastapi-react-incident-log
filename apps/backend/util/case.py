"""Shared case-conversion and UUID helpers.

camelCase (API/service layer) <-> snake_case (Postgres columns), plus UUID
coercion for the primary key. These live in ``util/`` so both the repository
layer and the Phase 5 query-builder can import them without creating an
import cycle.
"""
from __future__ import annotations

import re
import uuid as _uuid
from typing import Any, Optional

_CAMEL_RE_1 = re.compile(r"(.)([A-Z][a-z]+)")
_CAMEL_RE_2 = re.compile(r"([a-z0-9])([A-Z])")


def camel_to_snake(name: str) -> str:
    """``groupId`` -> ``group_id``, ``createdAt`` -> ``created_at``.

    Leaves already-lowercase tokens (``fullname``, ``filesize``) untouched.
    """
    s = _CAMEL_RE_1.sub(r"\1_\2", name)
    return _CAMEL_RE_2.sub(r"\1_\2", s).lower()


def snake_to_camel(name: str) -> str:
    """``group_id`` -> ``groupId``, ``created_at`` -> ``createdAt``."""
    parts = name.split("_")
    return parts[0] + "".join(p.title() for p in parts[1:])


def to_uuid(value: Any) -> Optional[_uuid.UUID]:
    """Coerce a string/bytes value into a ``uuid.UUID`` (used for the PK)."""
    if value is None:
        return None
    if isinstance(value, _uuid.UUID):
        return value
    return _uuid.UUID(str(value))
