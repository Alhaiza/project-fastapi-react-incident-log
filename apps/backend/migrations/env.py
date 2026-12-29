"""Alembic environment for be-fastapi (PostgreSQL).

Reads the database URL from ``BE_DATABASE_URL`` (the boilerplate env prefix)
with a plain ``DATABASE_URL`` fallback, then runs migrations with the
production-safe settings from the ``alembic-migration`` skill:

- one advisory lock so only a single migrator runs (K8s Job with N replicas)
- ``transaction_per_migration=True`` so locks are released per revision
- ``lock_timeout`` / ``statement_timeout`` so a blocked migration fails fast
  instead of queueing every app query behind it
"""
import os

from alembic import context
from dotenv import load_dotenv
from sqlalchemy import engine_from_config, pool, text

# Match config/base.py: load .env with override so BE_DATABASE_URL always wins.
# Import order matters — load_dotenv must run before `models` is imported.
load_dotenv(".env", override=True)

from models import Base  # noqa: E402

target_metadata = Base.metadata

# Arbitrary but fixed — must stay identical across deploys so competing
# migrators contend on the same lock.
MIGRATION_LOCK_ID = 7271001


def _database_url() -> str:
    url = os.getenv("BE_DATABASE_URL") or os.getenv("DATABASE_URL")
    if not url:
        raise RuntimeError(
            "No database URL found. Set BE_DATABASE_URL (or DATABASE_URL) "
            "before running migrations."
        )
    return url


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode (emit SQL without a live connection).

    Used by ``alembic upgrade head --sql`` to review generated DDL.
    """
    context.configure(
        url=_database_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        transaction_per_migration=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations against a live database with safe locking settings."""
    # Inject the resolved URL into the config so engine_from_config picks it
    # up (alembic.ini deliberately ships an empty sqlalchemy.url).
    context.config.set_main_option("sqlalchemy.url", _database_url())

    connectable = engine_from_config(
        context.config.get_section(context.config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
        connect_args={
            "application_name": "alembic-migration",
            "keepalives": 1,
            "keepalives_idle": 30,
            "keepalives_interval": 10,
            "keepalives_count": 3,
        },
    )

    with connectable.connect() as connection:
        # Grab the advisory lock first: a second migrator waits here.
        connection.execute(
            text("SELECT pg_advisory_lock(:id)"), {"id": MIGRATION_LOCK_ID}
        )
        # Set timeouts AFTER the lock is acquired so a queued migrator does
        # not error out immediately while waiting.
        connection.execute(text("SET lock_timeout = '5s'"))
        connection.execute(text("SET statement_timeout = '30min'"))
        connection.commit()

        try:
            context.configure(
                connection=connection,
                target_metadata=target_metadata,
                transaction_per_migration=True,
            )
            with context.begin_transaction():
                context.run_migrations()
        finally:
            connection.execute(
                text("SELECT pg_advisory_unlock(:id)"), {"id": MIGRATION_LOCK_ID}
            )
            connection.commit()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
