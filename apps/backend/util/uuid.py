"""UUID v7 helpers.

UUID v7 (RFC 9562) is time-ordered, which keeps B-tree primary-key indexes
compact, while remaining random — unlike v1 it carries no MAC/IP and leaks
nothing about the generating host.

Python's stdlib only gained ``uuid.uuid7()`` in 3.14, so we use the tiny
``uuid6`` package (supports Python 3.9+) as a stable, battle-tested source.
"""
import uuid as _uuid

import uuid6


def uuid7() -> _uuid.UUID:
    """Return a new UUID v7 as a stdlib ``uuid.UUID`` (time-ordered)."""
    return uuid6.uuid7()


def uuid7_str() -> str:
    """Return a new UUID v7 as a canonical 36-char string."""
    return str(uuid6.uuid7())


def uuid7_hex() -> str:
    """Return a new UUID v7 as a 32-char hex string (no dashes)."""
    return uuid6.uuid7().hex
