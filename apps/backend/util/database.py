"""SQLAlchemy engine and session management (PostgreSQL).

The engine is built lazily so importing this module does not crash while
``DATABASE_URL`` is still unset. Repositories use ``session_scope()`` from
this module.
"""
from contextlib import contextmanager

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from config.base import settings


def _database_url():
    """Resolve the configured URL, tolerating ``settings`` being ``None``.

    ``config.base`` exposes ``settings = Setting()`` which is ``None`` until
    the app bootstrap calls ``Setting(file=".env")``. Reading the attribute
    through ``getattr`` keeps a bare ``import util.database`` safe regardless
    of import order, instead of raising ``AttributeError``.
    """
    return getattr(settings, "DATABASE_URL", None)


def _build_engine():
    url = _database_url()
    if not url:
        raise RuntimeError(
            "DATABASE_URL is not set. Set BE_DATABASE_URL in .env before "
            "using the SQLAlchemy engine."
        )
    return create_engine(url, pool_pre_ping=True)


engine = _build_engine() if _database_url() else None

SessionLocal = (
    sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    if engine is not None
    else None
)


@contextmanager
def session_scope():
    """Provide a transactional session scope.

    Usage::

        with session_scope() as session:
            repo = UserRepository(session)
            return repo.find_one(user_id)

    Commits on success, rolls back on exception, always closes the session.
    """
    if SessionLocal is None:
        raise RuntimeError(
            "DATABASE_URL is not set. Set BE_DATABASE_URL in .env before "
            "using the SQLAlchemy engine."
        )
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
