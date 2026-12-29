---
name: fastapi-data
description: "be-fastapi service & data layer: BaseSQLRepository pattern, SQLAlchemy + PostgreSQL access, Redis, sql_query_builder (build_filter), UUID v7, camelCase/snake_case mapping. Use when creating services, querying PostgreSQL, or implementing business logic."
---

# data — Service & Data Layer (be-fastapi, PostgreSQL + SQLAlchemy)

## Use this skill when

- Creating a new service for a new domain/module
- Adding, modifying, or deleting business logic in an existing service
- Querying PostgreSQL (filters, CRUD) through the repository layer
- Using Redis (caching, session storage, rate limiting)
- Translating a `FindDTO` into a SQL WHERE via `repo.build_filter(...)`
- Handling `id` (UUID v7) and `legacy_id` (deterministic dedup key)

## Layering rule (non-negotiable)

```
routers (schemas) → services → repositories → models (ORM) → PostgreSQL
```

| Layer | Allowed to touch | Forbidden to touch |
|-------|------------------|--------------------|
| `router/` | request DTO, call service, wrap in `BaseResponse` | ORM, session, business logic |
| `service/` | repositories, business logic | ORM models (`models/*`) |
| `repositories/` | ORM models, session | — (this is the only layer that touches ORM) |
| `models/` | table definitions | — |

If a service imports a `models/*` class, the layering leaks and the Mongo-era
problem returns in a new shape. Keep services ORM-agnostic: pass DTOs in, get
camelCase dicts out.

## Patterns (do this)

| Pattern | Example |
| --- | --- |
| Use a repository bound to the entity | `class UserRepository(BaseSQLRepository): model = User` |
| Run work inside `session_scope()` | `with session_scope() as session: return UserRepository(session).find_one(email=...)` |
| Singleton services wrap mutations in `transaction()` | `with self.user_repo.transaction(): ...` |
| Build filters via `repo.build_filter(dto, ...)` | `where = repo.build_filter(dto, text_type="fullname,email")` |
| List with `find(where=..., skip=..., limit=..., order_by=...)` | `rows = repo.find(where=where, skip=(page-1)*size, limit=size, order_by="createdAt", order="desc")` |
| Count with `count(where=...)` | `total = repo.count(where=where)` |
| Upsert (insert-or-update) | `repo.upsert(user_id, data)` |
| Partial update (no insert) | `repo.update(user_id, {"password": hashed})` |
| Mask PII in service output | `data["password"] = "##########"` |
| `loguru.logger` only | `from loguru import logger` |

## Anti-patterns (don't do this)

| Anti-pattern | Use instead |
| --- | --- |
| Ad-hoc `psycopg2` / `engine.connect()` inside service | repository layer via `session_scope()` |
| Importing `models/*` inside a service | pass DTOs to `repo.build_filter` / repository methods |
| Building SQL string by hand | SQLAlchemy expression builder (`util/sql_query_builder.py`) |
| Hardcoded table/column names | ORM models (`models/*`) + repository mapping |
| Returning DB column names (`created_at`) in API | repository maps to camelCase (`createdAt`) |
| Leaving password hashes in returned data | `data["password"] = "##########"` |
| `return BaseResponse(...)` from service | service returns plain data; router wraps |
| DB call directly in `router/` | all data access in `service/` + `repositories/` |
| Holding a session open across requests | `session_scope()` / `transaction()` always close |
| `print(...)` for logging | `loguru.logger` |

---

## Overview

This skill documents the service and data-access conventions of the be-fastapi
template after its Mongo→PostgreSQL migration. Data access runs through
**SQLAlchemy 2.0** over **PostgreSQL**, with a strict repository layer that is
the only place ORM models are touched.

## Key Files and Components

- **`models/base.py`** — `Base` (declarative) + `TimestampMixin` (UUID v7 `id`, `legacy_id`, `created_at`, `updated_at`).
- **`models/<entity>.py`** — one ORM class per table (`User`, `Group`, `Role`, `Permission`, `Upload`, `Connection`, `UserStatus`).
- **`repositories/base.py`** — `BaseSQLRepository`: generic CRUD + session management + camelCase↔snake_case mapping.
- **`repositories/<entity>.py`** — `UserRepository`, `GroupRepository`, … each binds `model` and adds entity-specific lookups.
- **`util/database.py`** — `engine`, `SessionLocal`, `session_scope()` (transactional context manager).
- **`util/sql_query_builder.py`** — `build_query` / `build_filter_conditions`: translates `FindDTO` → SQLAlchemy expressions.
- **`util/case.py`** — `camel_to_snake`, `snake_to_camel`, `to_uuid`.
- **`util/redis.py`** — `RedisService`, `AsyncRedisService`, `NewRedisService` (unchanged from Mongo era).
- **`config/base.py`** — `BaseSetting` — `DATABASE_URL` and per-service env fields.

## BaseSQLRepository

Every entity repository subclasses it and declares the ORM model:

```python
from models.user import User
from repositories.base import BaseSQLRepository

class UserRepository(BaseSQLRepository):
    model = User
```

It provides the full CRUD surface that mirrors the old Mongo idioms:

| Mongo idiom | Repository method |
|-------------|-------------------|
| `find_one({"_id": id})` | `get_by_id(id)` / `get_by_legacy_id(md5)` |
| `find_one({field: value})` | `find_one(field=value)` |
| `find(query).skip().limit().sort()` | `find(where=..., skip=..., limit=..., order_by=..., order=...)` |
| `count_documents(query)` | `count(where=...)` |
| `update_one(upsert=True)` | `upsert(id, data)` |
| `update_one($set)` | `update(id, data)` (partial, no insert) |
| `delete_one({"_id": id})` | `delete(id)` |
| `insert` | `create(data)` |

## Session Management

There are two patterns, both of which guarantee commit/rollback/close:

**1. `session_scope()` — the default for per-request work:**

```python
from util.database import session_scope
from repositories.user import UserRepository

def get_one(user_id: str):
    with session_scope() as session:
        return UserRepository(session).find_one(id=user_id)
```

**2. `transaction()` — for singleton services** (`Auth`, `TwoFactorService`
are instantiated once at module level in `router/auth.py`). A persistent
session held by a singleton would otherwise stay `idle in transaction`
forever, so every mutation is wrapped:

```python
class Auth:
    def __init__(self):
        self.user_repo = UserRepository()   # owns its own lazy session

    def _update_login_status(self, user_id, status):
        with self.user_repo.transaction():
            self.user_repo.update(user_id, {"login": status})
```

## Field mapping: snake_case ↔ camelCase

Postgres columns are `snake_case`; the API shape is `camelCase`. The
repository maps both directions automatically:

- `_snake_dict()` — incoming `{groupId: ...}` → `{group_id: ...}` (drops `id`).
- `_row_to_dict()` — outgoing row → `{groupId: ..., createdAt: ...}`, `UUID` → `str`.

So services keep talking in the same camelCase dicts they always used — no
`_id` popping anywhere, no `change_field_id`.

## Primary key: UUID v7 (+ legacy_id)

- `id` — UUID v7 primary key, generated in `models/base.py` via `util/uuid.uuid7()`. Time-ordered for B-tree friendliness, random enough not to leak host info.
- `legacy_id` — the old deterministic Mongo `_id` (MD5 of the business key), kept as a unique column for dedup and backfill of old data.

Use `get_by_legacy_id(md5)` to enforce the old "duplicate payload → already exists" behaviour:

```python
def add(self, dto):
    legacy_id = get_md5(f"{dto.email}-{dto.phone}")
    if self.repo.get_by_legacy_id(legacy_id):
        raise Exception("User already exist!")
    return self.repo.create({**dto.dict(), "legacyId": legacy_id})
```

## Filtering: `build_filter` (replaces `mongo_query_builder`)

```python
from util.database import session_scope
from repositories.user import UserRepository

def get_all(self, dto):
    with session_scope() as session:
        repo = UserRepository(session)
        where = repo.build_filter(dto, text_type="username,fullname,email")
        data = repo.find(where=where,
                         skip=(dto.page - 1) * dto.size,
                         limit=dto.size,
                         order_by=dto.orderBy,
                         order=dto.order)
        total = repo.count(where=where)
        return data, total
```

`build_filter(dto, ...)` accepts the same parameters the old
`mongo_query_builder` did (`text_type`, `additional_ignore`, `ignore`, …) and
returns a list of SQLAlchemy expressions to AND-combine. The operator mapping
(`$regex`→`ILIKE`, `$in`→`IN`, `$gte`→`>=`, `$exists`→`IS NOT NULL`, JSONB
`?|`/`@>`, …) lives entirely inside `util/sql_query_builder.py` — do **not**
reimplement it per service.

## Example: a `GroupService`

```python
from config.base import settings
from loguru import logger
from util.database import session_scope
from util.helper import get_md5
from repositories.group import GroupRepository

class Group:
    def add(self, dto):
        legacy_id = get_md5(dto.name)
        with session_scope() as session:
            repo = GroupRepository(session)
            if repo.get_by_legacy_id(legacy_id):
                raise Exception("Group already exist!")
            return repo.create({**dto.dict(), "legacyId": legacy_id})

    def get_all(self, dto):
        with session_scope() as session:
            repo = GroupRepository(session)
            where = repo.build_filter(dto, text_type="name,description")
            data = repo.find(where=where,
                             skip=(dto.page - 1) * dto.size,
                             limit=dto.size,
                             order_by=dto.orderBy,
                             order=dto.order)
            return data, repo.count(where=where)

    def delete(self, _id):
        with session_scope() as session:
            GroupRepository(session).delete(_id)
        return f"{_id} has been deleted."
```

## Using Redis (unchanged from Mongo era)

```python
from service import Services

redis = Services.redis()
redis.setex("session:123", 3600, "token_value")
value = redis.get("session:123")

a_redis = Services.a_redis()
await a_redis.setex("session:123", 3600, "token_value")
```

## Checklist: Creating a New Service

1. Add the ORM model in `models/<entity>.py` (subclass `TimestampMixin`).
2. Create `repositories/<entity>.py` binding `model = <Entity>` and adding any entity-specific lookups.
3. Create `service/<module>.py` with a `<Module>` class holding business logic.
4. Access data **only** through the repository, wrapped in `session_scope()` (or `transaction()` for singletons).
5. Use `repo.build_filter(dto, ...)` for `get_all` list queries.
6. Let the repository map `camelCase` ↔ `snake_case`; never return `created_at` to the API.
7. Mask sensitive fields (passwords → `"##########"`, emails → `censor_email()`).
8. Register any new router module in `api.py` (`ROUTER_MODULES`) and add a response envelope (see `fastapi-api-design`).
9. Add a migration with Alembic for new tables/columns (see `fastapi-alembic-migration`).

---

> Detailed rules, full forbidden-pattern matrix, DB access constraints, async/threading guidance, and pagination requirements: [references/data-rules.md](references/data-rules.md)
