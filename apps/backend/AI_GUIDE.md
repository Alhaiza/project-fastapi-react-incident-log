# AI Agent Guide — Backend (Python/FastAPI + PostgreSQL)

Quick start guide for AI agents working with this boilerplate.

## 🚀 First Time Setup

Read these files **every time before writing any code**, in order:

1. **This file** (`AI_GUIDE.md`) — Quick start and navigation
2. **`skills/fastapi-api-design/SKILL.md`** — Endpoint pattern, schemas, BaseResponse, pagination, error handling
3. **`skills/fastapi-data/SKILL.md`** — Service layer, `BaseSQLRepository`, PostgreSQL/SQLAlchemy/Redis access
4. **`skills/fastapi-file-naming/SKILL.md`** — File/module naming and new-module registration

Then load additional skill(s) per task (see Documentation Map below).

## 📖 Documentation Map
| File | Purpose | Load When |
|------|---------|-----------|
| **`skills/fastapi-api-design/SKILL.md`** | Endpoints, schemas, BaseResponse envelope, pagination, error handling, AES encryption | Adding/changing an endpoint or response shape |
| **`skills/fastapi-auth/SKILL.md`** | JWT bearer auth, RBAC, password hashing, session/single-login, ownership scoping | Implementing auth, guarding routes, permissions |
| **`skills/fastapi-data/SKILL.md`** | Service layer, `BaseSQLRepository`, repository pattern, `sql_query_builder` | Creating services, querying PostgreSQL, business logic |
| **`skills/fastapi-config/SKILL.md`** | Settings (`Setting`), app startup, middleware (decrypt, rate limit, CORS) | Adding env vars, changing startup, middleware |
| **`skills/fastapi-async-performance/SKILL.md`** | Async/blocking calls, `asyncio.to_thread`, threadpool | Slow endpoints, mixing `def`/`async def`, blocking I/O |
| **`skills/fastapi-logging/SKILL.md`** | `loguru` usage, PII masking (`censor_email`), forbidden `print()` | Adding logs, debugging with safe logging |
| **`skills/fastapi-file-naming/SKILL.md`** | File/module naming rules, new-module registration | Creating/renaming files or adding new modules |
| **`skills/fastapi-dependency-constraints/SKILL.md`** | Rules for adding dependencies in be-fastapi boilerplate | Adding a new Python dependency |
| **`skills/fastapi-virtual-environment/SKILL.md`** | Virtual environment setup + dependency installation | Setting up venv, installing packages |
| **`skills/fastapi-alembic-migration/SKILL.md`** | Alembic migrations, zero-downtime schema changes | Changing the DB schema (new table/column) |

### Project Docs

| File | Purpose | When to Read |
|------|---------|--------------|
| **`docs/api-spec.md`** | Endpoint registry | Any API work |
| **`models/`** | SQLAlchemy ORM table definitions | DB / schema work |

## 🚨 Critical Rules Summary

### 🔴 MOST IMPORTANT: Layer Boundary

**NEVER access DB directly from a router or service — always go through repository layer!**

- ✅ Router → Service → Repository → Model (ORM) → PostgreSQL (this order, always)
- ✅ Business logic in `service/` only — **no ORM imports in service**
- ✅ Data access in `repositories/` only — the **only** layer that imports `models/`
- ✅ Thin routers — no logic, just call service and return response
- ❌ **NEVER query PostgreSQL from `router/`**
- ❌ **NEVER import `models/` (ORM) from `service/`** — layering leaks
- ❌ **NEVER put business logic in `router/`**
- ❌ **NEVER skip `BaseResponse` wrapper**

### API Conventions
- ✅ List endpoints: `POST /{resource}/get-all` with `FindDTO` body
- ✅ Delete: `DELETE /{resource}/delete?id=` (query param, not path)
- ✅ Update: `PUT /{resource}/update` with full object in body (includes `id`)
- ✅ Wrap success: `BaseResponse(metaData=MetadataSuccess(execution_time=...))`
- ✅ Wrap failure: `HTTPException(detail=BaseResponseFailed(...).dict())`
- ✅ Paginate: `Pagination.count_total_pages(dto.size, count)`
- ⚠️ **NEVER use `GET` for list endpoints with filters**
- ⚠️ **NEVER put `id` in URL path for update/delete**

### Tech Stack
- ⚠️ **NEVER add new packages** without checking `requirements.txt` first
- ✅ Use only what's already installed
- 📦 FastAPI · Pydantic v2 · SQLAlchemy 2.0 · PostgreSQL (psycopg2) · Alembic · uuid6 (UUID v7) · Redis · Loguru · PyJWT · bcrypt · pycryptodome

### Logging
- ✅ Use `loguru.logger` for all logging
- ❌ **NEVER use `print()`** — not even for debugging

### PostgreSQL / SQLAlchemy Conventions
- ✅ Services use `repositories/` (subclass `BaseSQLRepository`) — never ad-hoc `Session`/`engine`
- ✅ Use `session_scope()` / `transaction()` context managers — never leak sessions
- ✅ Table columns are `snake_case`; API responses are `camelCase` (mapping in repository)
- ✅ Primary keys are **UUID v7** (`util/uuid.py` `uuid7()`) — never `_id`/MD5
- ✅ Document-oriented fields use **JSONB** (`settings`, `address`, `tags`, `additional`, `privileges`, `filters`, `personalization`)
- ✅ Use `legacy_id` for dedup/backfill of old MD5 keys — never as primary key
- ✅ Schema changes go through **Alembic** (`alembic revision` + `alembic upgrade head`)
- ✅ Use `sql_query_builder.build_query()` / `repo.build_filter(dto)` for list queries — never raw SQL strings
- ✅ Mask sensitive fields: `data["password"] = "##########"`, `censor_email(data["email"])`

## 🎯 Quick Decision Guide

### What type of task is this?

```
New endpoint needed?
├─ Simple CRUD
│   ├─ Create   → POST /{resource}/add       + {Resource}DTO
│   ├─ Update   → PUT  /{resource}/update    + Update{Resource}DTO
│   ├─ Delete   → DELETE /{resource}/delete  + ?id=
│   ├─ Get one  → GET  /{resource}/get-one   + ?id=
│   └─ Get all  → POST /{resource}/get-all   + FindDTO body
│
└─ Custom action → POST/GET /{resource}/{action}
                   (e.g. /auth/refresh, /user/reset-password)
```

### New module or existing?

```
Adding feature to existing module?
├─ YES → modify schemas/{module}.py, repositories/{module}.py,
│        service/{module}.py, router/{module}.py
└─ NO  → create schema + model + repository + service + router files,
         register router in api.py, add Alembic migration
         (see checklist below)
```

## 📋 Code Generation Workflow

1. ✅ Check `docs/api-spec.md` — does the endpoint already exist?
2. ✅ Check `models/` — does the table exist (or need a new ORM model)?
3. ✅ Load `skills/orchestra.md` — pick relevant skill files
4. ✅ Create/update schema in `schemas/{module}.py`
5. ✅ Create/update ORM model in `models/{module}.py` (if new table)
6. ✅ Create/update repository in `repositories/{module}.py` (extend `BaseSQLRepository`)
7. ✅ Create/update service in `service/{module}.py` (no ORM imports)
8. ✅ Create/update router in `router/{module}.py`
9. ✅ Register in `api.py` (`ROUTER_MODULES`) if new module
10. ✅ Create Alembic migration + run `alembic upgrade head` if schema changed
11. ✅ Update `docs/api-spec.md` endpoint registry


## 📁 File Locations

```
.
├── api.py                   → App entry point, ROUTER_MODULES, middleware, uvicorn
├── alembic.ini              → Alembic config (script_location, DB URL injected by env.py)
├── migrations/
│   ├── env.py               → Migration environment (reads DATABASE_URL)
│   └── versions/            → Migration revisions (0001_initial_schema.py, ...)
├── requirements.txt         → Dependencies (check before adding anything)
├── auth/
│   ├── auth_bearer.py       → JWTBearer, JWTRefresh, JWTChangeUserId, etc.
│   └── auth_handler.py      → sign_jwt, decode_jwt, password hashing
├── config/
│   └── base.py              → Setting (env vars, single source of truth)
├── schemas/
│   ├── __init__.py          → BaseFindDTO, FindDTO (shared pagination/filter)
│   ├── base_response.py     → BaseResponse, BaseResponseFailed (AES auto-encrypt)
│   ├── metadata.py          → MetadataSuccess, MetadataFailed
│   ├── pagination.py        → Pagination (size, totalElements, totalPages)
│   ├── auth.py, user.py, group.py, role.py, permission.py, upload.py
│   └── {module}.py          → Add new DTOs here
├── models/
│   ├── __init__.py          → Re-exports all ORM models (for Alembic metadata)
│   ├── base.py              → Base + TimestampMixin (id UUID v7, created_at, updated_at)
│   ├── user.py, group.py, role.py, permission.py, upload.py, connection.py
│   └── {module}.py          → Add new ORM tables here
├── repositories/
│   ├── __init__.py          → Re-exports all repositories
│   ├── base.py              → BaseSQLRepository (CRUD + build_filter + session mgmt)
│   ├── user.py, group.py, role.py, permission.py, upload.py, connection.py
│   └── {module}.py          → Add new repositories here
├── exceptions/
│   └── fusion_exceptions.py → FusionBaseException hierarchy
├── middleware/
│   └── rate_limiter.py      → Redis-backed rate limiting
├── router/
│   ├── auth.py
│   ├── middleware.py        → DecryptPayload (AES request decryption)
│   ├── user.py, group.py, role.py, permission.py, upload.py
│   └── {module}.py          → Add new routers here
├── service/
│   ├── __init__.py          → Services factory (Redis, Kafka, S3)
│   ├── auth.py
│   ├── user.py, group.py, role.py, permission.py, upload.py
│   └── {module}.py          → Add new services here
└── util/
    ├── aes_encryption.py    → encrypt_aes_data, decrypt_aes_data
    ├── case.py              → camel_to_snake, snake_to_camel, to_uuid
    ├── database.py          → engine, SessionLocal, session_scope
    ├── helper.py            → get_md5, encrypt, censor_email, date_converter
    ├── kafka_util.py        → Kafka producer pool
    ├── redis.py             → RedisService, AsyncRedisService
    ├── s3_filesystem.py     → S3 file storage (Boto3)
    ├── sql_query_builder.py → build_query, build_filter_conditions
    └── uuid.py              → uuid7, uuid7_str, uuid7_hex
```

## ⚠️ Common Mistakes to Avoid

1. ❌ **DB access in router or service** — always via repository layer
2. ❌ **ORM model imported in service** — belongs in repository only
3. ❌ **Business logic in router** — belongs in service
4. ❌ **Raw `dict` return** — always use `BaseResponse`
5. ❌ **Missing `execution_time`** in response metadata
6. ❌ **`print()` for logging** — use `loguru.logger`
7. ❌ **Hardcoded secrets or connection strings** — use `config/base.py`
8. ❌ **`GET /{resource}/get-all`** — must be `POST` with `FindDTO`
9. ❌ **`_id` or MD5 as primary key** — use UUID v7 via `util/uuid.py`
10. ❌ **Leaking password hashes** — mask with `"##########"`
11. ❌ **Ad-hoc session/engine** — use `session_scope()` / repository methods
12. ❌ **New package without permission** — check `requirements.txt` first
13. ❌ **Schema change without Alembic** — always `alembic revision` + `upgrade head`
14. ❌ **Skip `docs/api-spec.md` update** — always update after adding endpoint

## 💡 Pro Tips

1. **Check `docs/api-spec.md` first** — endpoint may already exist
2. **Read `schemas/base_response.py`** — understand the response envelope before writing any endpoint
3. **Extend `BaseSQLRepository`** in repository — don't write raw DB queries
4. **Use `repo.build_filter(dto, text_type="...")`** for list queries — never raw SQL
5. **Use `router_param_builder(tag)`** — consistent router setup with JWT protection
6. **Repository maps `camelCase` ↔ `snake_case`** — API stays camelCase, DB stays snake_case
7. **`config/base.py` is the single source of truth** for env config — env-file keys carry the `BE_` prefix (`BE_DATABASE_URL`), `Setting` fields and app code do not (`settings.DATABASE_URL`)
8. **AES encryption is automatic** — `BaseResponse.model_dump()` handles it when `ENC_ACTIVE=True`
9. **Migrations are Python-side defaults** — `id`/`created_at`/`updated_at` set in `models/base.py`, not DB `server_default`

## 📞 Quick Commands

```bash
# Run the server
python api.py --port 8020

# Run with specific routers
python api.py --routers auth,user[get-all:get-one]

# Apply database migrations
alembic upgrade head

# Create a new migration revision
alembic revision -m "add_table_xyz"

# Check existing API contracts
cat docs/api-spec.md

# Check ORM table definitions
ls models/

# Check repository layer
ls repositories/

# Check installed dependencies
cat requirements.txt

# Check existing schemas
ls schemas/

# Check router registration
cat api.py
```

## ✅ Success Checklist

Your generated code is good if:

- [ ] Router calls service — no DB access in router
- [ ] Service has **no ORM imports** — only repository calls
- [ ] Repository extends `BaseSQLRepository` — no raw SQL strings
- [ ] Schema defined: `{Resource}DTO`, `Update{Resource}DTO`, `Find{Resource}DTO`
- [ ] ORM model defined in `models/` with UUID v7 + `snake_case` columns
- [ ] `BaseResponse` used for all success responses
- [ ] `BaseResponseFailed` used for all error responses
- [ ] `execution_time` included in both success and failure metadata
- [ ] `loguru.logger` used — no `print()`
- [ ] Env vars via `config/base.py` — no hardcoded values
- [ ] New env keys added to `.env` / `.env.example` with the `BE_` prefix
- [ ] New router registered in `api.py` (`ROUTER_MODULES`)
- [ ] New table has an Alembic migration (`alembic revision` + `upgrade head`)
- [ ] Primary key is UUID v7 (`util/uuid.py`) — not `_id`/MD5
- [ ] Passwords masked with `"##########"` in responses
- [ ] `docs/api-spec.md` endpoint registry updated
- [ ] Auth: `JWTBearer` dependency on protected routes (default via `router_param_builder`)
- [ ] List endpoint uses `POST` + `FindDTO` body + `Pagination.count_total_pages()`
- [ ] Delete endpoint uses `?id=` query param
