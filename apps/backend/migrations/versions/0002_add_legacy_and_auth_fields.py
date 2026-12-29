"""add legacy_id + user auth fields (last_login, login, two_factor_secret)

Revision ID: 0002
Revises: 0001
Create Date: 2026-10-21

Phase 6 preparation:
- ``legacy_id`` (unique, nullable) on every table — deterministic key formerly
  held by the Mongo ``_id`` (MD5). Used for dedup + backfill of old data.
- ``users.last_login``, ``users.login``, ``users.two_factor_secret`` — fields
  written by ``service/auth.py`` that were missed in the initial schema.
"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ---- legacy_id on every table (formerly Mongo _id / MD5) -------------
    for table in ("users", "groups", "roles", "permissions", "uploads", "connections", "user_status"):
        op.add_column(table, sa.Column("legacy_id", sa.String(255), nullable=True))
        op.create_index(f"ix_{table}_legacy_id", table, ["legacy_id"], unique=True)

    # ---- user auth fields written by service/auth.py ---------------------
    op.add_column("users", sa.Column("last_login", sa.DateTime(timezone=True), nullable=True))
    op.add_column("users", sa.Column("login", sa.Boolean(), nullable=True))
    op.add_column("users", sa.Column("two_factor_secret", sa.String(255), nullable=True))


def downgrade() -> None:
    op.drop_column("users", "two_factor_secret")
    op.drop_column("users", "login")
    op.drop_column("users", "last_login")

    for table in ("user_status", "connections", "uploads", "permissions", "roles", "groups", "users"):
        op.drop_index(f"ix_{table}_legacy_id", table_name=table)
        op.drop_column(table, "legacy_id")
