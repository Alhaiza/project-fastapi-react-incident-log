---
name: fastapi-database
description: "PostgreSQL database & table naming conventions (mandatory) + DATABASE_URL single-connection decision for be-fastapi. Use when creating new feature modules, adding tables/models, or setting up DATABASE_URL."
---

# database — PostgreSQL Database & Table Naming (be-fastapi)

## Use this skill when

- Creating a new feature module that needs a PostgreSQL table
- Adding a new `DATABASE_URL` / `BE_DATABASE_URL` environment variable
- Setting up `DATABASE_URL` for a new project
- Deciding the table name for any new domain entity
- Reviewing or refactoring table naming for consistency

> **Naming convention below uses `BaseSetting` field names.** In `.env` /
> `.env.example` every key carries the `BE_` prefix (`BE_DATABASE_URL`); app
> code reads the unprefixed field (`settings.DATABASE_URL`). See `fastapi-config`.

## Patterns (do this)

| Pattern | Example |
| --- | --- |
| Connection env key: `DATABASE_URL` | `DATABASE_URL="postgresql+psycopg2://user:pass@host:5432/dbname"` |
| Table name = snake_case of the entity | `users`, `groups`, `roles`, `permissions`, `uploads`, `connections`, `user_status` |
| ORM model class = `PascalCase` entity | `User`, `Group`, `Role`, `Permission`, `Upload`, `Connection`, `UserStatus` |
| Model lives in `models/<entity>.py` | `models/user.py` → `User` + `UserStatus` |
| Table declared via `__tablename__` | `__tablename__ = "users"` |
| New table registered via Alembic migration | `alembic revision` → edit → `alembic upgrade head` (see `fastapi-alembic-migration`) |

## Anti-patterns (don't do this)

| Anti-pattern | Use instead |
| --- | --- |
| Hardcoded connection string in code | `DATABASE_URL` via `.env` |
| Hardcoded table name in service/repository | `models/*` `__tablename__` + ORM class |
| camelCase table or column names | `snake_case` (Postgres convention); API mapping to camelCase happens in the repository |
| Adding a table without a migration | always `alembic revision` + `upgrade head` |
| Bypassing the ORM with raw `psycopg2` | repository layer via SQLAlchemy |
| A second connection URL with a different name | one `DATABASE_URL` — the boilerplate is single-database |

---

## Overview

This skill codifies the PostgreSQL database and table naming conventions used
across **all be-fastapi FastAPI projects** scaffolded from the boilerplate.
Every new feature module must follow these conventions so table names are
consistent, discoverable, and centrally managed.

Two independent conventions:

1. **Table naming convention** (mandatory): every table is a `snake_case` name
   declared on an ORM model via `__tablename__`.
2. **DATABASE_URL** (single connection): one `DATABASE_URL` in `.env`, consumed
   lazily by `util/database.py`.

---

## DATABASE_URL — Single Connection

be-fastapi is single-database. There is exactly one connection string:

```env
BE_DATABASE_URL="postgresql+psycopg2://user:password@host:5432/dbname"
```

- Driver is `psycopg2` (`postgresql+psycopg2://`).
- Read by `util/database.py`, which builds the engine lazily so importing the
  module does not crash while the URL is still unset.
- `config/base.py` exposes `DATABASE_URL: Optional[str]` (additive — optional so
  a partially-configured app still boots).

### Why one connection?

- The boilerplate's repositories all share `SessionLocal` from `util/database.py`.
- Multi-database routing (Elasticsearch, MySQL, etc.) belongs to the
  `fastapi-data-management` dispatcher, not to the core boilerplate connection.

---

## Table Naming Convention

### The Rule

Every table MUST be declared on an ORM model in `models/`, with a `snake_case`
`__tablename__`. The name is the plural/snake_case of the domain entity:

| Domain Entity | Model class | `__tablename__` | File |
|---------------|-------------|-----------------|------|
| User | `User` | `users` | `models/user.py` |
| User Status | `UserStatus` | `user_status` | `models/user.py` |
| Group | `Group` | `groups` | `models/group.py` |
| Role | `Role` | `roles` | `models/role.py` |
| Permission | `Permission` | `permissions` | `models/permission.py` |
| Upload | `Upload` | `uploads` | `models/upload.py` |
| Connection | `Connection` | `connections` | `models/connection.py` |
| Foo Bar | `FooBar` | `foo_bars` | `models/foo_bar.py` |

### Column Naming

Columns are `snake_case` too. The API keeps `camelCase`; the repository layer
maps between the two (`created_at` ↔ `createdAt`, `group_id` ↔ `groupId`). Do
not name a column camelCase — that leaks the API shape into the schema.

### Special columns (every table has them, via `TimestampMixin`)

| Column | Type | Purpose |
|--------|------|---------|
| `id` | `UUID` (v7) | primary key, time-ordered |
| `legacy_id` | `VARCHAR(255)` unique nullable | deterministic dedup key (old Mongo MD5) |
| `created_at` | `TIMESTAMPTZ` | insert timestamp |
| `updated_at` | `TIMESTAMPTZ` | update timestamp (refreshed on write) |

---

## Full Checklist: New Feature with a PostgreSQL Table

1. Determine the domain entity name in `snake_case` (e.g. `audit_log`).
2. Create `models/<entity>.py` with an ORM class:
   ```python
   from models.base import Base, TimestampMixin
   from sqlalchemy.orm import Mapped, mapped_column
   from sqlalchemy import String

   class AuditLog(TimestampMixin, Base):
       __tablename__ = "audit_logs"
       message: Mapped[str] = mapped_column(String(255))
   ```
3. Import/export it in `models/__init__.py` so Alembic autogenerate sees it.
4. Create `repositories/<entity>.py` binding `model = AuditLog`.
5. Generate the migration:
   ```bash
   alembic revision --autogenerate -m "add audit_logs"
   alembic upgrade head
   ```
6. Reference the entity through the repository, never a hardcoded table name.
7. Verify `grep -r "__tablename__" models/` shows all tables.

---

## Verification

After setting up, verify:
- `BE_DATABASE_URL` in `.env` points to a valid `postgresql+psycopg2://` URL.
- `grep __tablename__ models/` shows every table in snake_case.
- Every table has a corresponding `models/*.py` + `repositories/*.py`.
- `alembic heads` shows a single head; `alembic upgrade head` runs clean.
- No hardcoded table name string exists in `service/*.py` or `router/*.py`.
