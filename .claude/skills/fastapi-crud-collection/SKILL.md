---
name: fastapi-crud-collection
description: Scaffold a single-PostgreSQL-table CRUD module (model + repository + DTO + service + router) — add/update/delete/get-all/get-one — reusing the shared generic filter/search/pagination pipeline (sql_query_builder + FindDTO) that /user/get-all and /group/get-all already use. Use when adding a brand-new resource backed by one Postgres table (e.g. topic, permission-like resources) that needs the same list-filtering contract as existing modules.
---

# fastapi-crud-collection — Single-Table PostgreSQL CRUD Module

## Overview

This repo's `be-fastapi` backend has a repeating pattern for simple,
single-table resources: `router/group.py` + `schemas/group.py` +
`service/group.py` + `repositories/group.py` + `models/group.py`, and the same
quintet for `user`, `topic`, etc. All of them share one generic filter engine
(`util/sql_query_builder.py::build_query`, reached through
`BaseSQLRepository.build_filter`) so every `/*/get-all` endpoint accepts the
exact same request shape (`search`, `search_by`, `operator`, `orderBy`,
`order`, `page`, `size`, `searchIgnoreSpecial`, `filters`, plus any
resource-specific top-level fields) and returns the same `BaseResponse` +
`Pagination` envelope.

**Core principle:** don't hand-roll filtering. Reuse `FindDTO` (or subclass it)
and `repo.build_filter(dto, ...)` — every resource's `get_all` becomes a 3-line
method.

## When to Use

- Adding a new resource backed by exactly one PostgreSQL table (no multi-database
  dispatch — for that use `fastapi-data-management` instead).
- The resource needs standard CRUD: create, update (upsert-by-id), delete, list
  with filters/search/pagination, get-by-id.
- The list endpoint should accept the same filter contract already used by
  `/user/get-all`, `/group/get-all`.

Do **not** use this for Elasticsearch/MongoDB/MySQL-backed resources, or
resources that need multi-backend dispatch — see `fastapi-data-management` and
`fastapi-build-filter-elasticsearch` for those.

## Real Implementations (reference before scaffolding)

Four resources in this repo already implement this pattern — read the matching
reference file for concrete file paths and, where relevant, deviations from the
base pattern below:

| Module | Reference | Deviates from base pattern? |
|---|---|---|
| `topic` | [`references/topic.md`](references/topic.md) | No — pure baseline, best copy source |
| `role` | [`references/role.md`](references/role.md) | No — pure baseline, best copy source |
| `permission` | [`references/permission.md`](references/permission.md) | Yes — no `Find*DTO`, `/update-partial` merge-array endpoint |
| `user` | [`references/user.md`](references/user.md) | Yes, heavily — auth/identity resource (password encryption, uniqueness checks, companion table); consult `fastapi-auth` alongside it |

When scaffolding a new resource, copy `topic` or `role`, not `permission` or
`user` — only reach for the latter two's specific techniques (nested-array
merge-updates, uniqueness enforcement, companion tables) if the new resource
genuinely needs them.

## Files to Create (per resource, e.g. `topic`)

```
schemas/topic.py      → TopicDTO, UpdateTopicDTO, FindTopicDTO(FindDTO)
models/topic.py       → Topic(TimestampMixin, Base)  with __tablename__ = "topics"
repositories/topic.py → TopicRepository(BaseSQLRepository)  model = Topic
service/topic.py      → Topic (business logic)
router/topic.py       → APIRouter: /add /update /delete /get-all /get-one
```

Plus three registration edits:

```
models/__init__.py    → from models.topic import Topic
api.py                → add "topic": "topic" to ROUTER_MODULES
alembic revision      → generate + upgrade the "topics" table
```

## 1. Model (`models/topic.py`)

```python
from sqlalchemy import String, Text
from sqlalchemy.orm import Mapped, mapped_column
from typing import Optional

from models.base import Base, TimestampMixin


class Topic(TimestampMixin, Base):
    __tablename__ = "topics"

    name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    type: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    # ...remaining business fields, all Optional/nullable
```

Every table inherits `id` (UUID v7), `legacy_id`, `created_at`, `updated_at`
from `TimestampMixin`. Declare business columns in `snake_case`; the repository
maps to `camelCase` for the API.

## 2. Repository (`repositories/topic.py`)

```python
from models.topic import Topic
from repositories.base import BaseSQLRepository


class TopicRepository(BaseSQLRepository):
    model = Topic
```

That's the whole file for a plain single-table resource — `BaseSQLRepository`
provides `create`, `upsert`, `update`, `get_by_id`, `get_by_legacy_id`,
`find_one`, `find`, `count`, `delete`, and `build_filter`.

## 3. DTO (`schemas/topic.py`)

```python
from typing import Optional, List
from pydantic import BaseModel, Field
from schemas import FindDTO


class TopicDTO(BaseModel):
    name: Optional[str] = Field(default=None)
    description: Optional[str] = Field(default=None)
    type: Optional[str] = Field(default=None)
    # ...remaining business fields, all Optional/default=None


class UpdateTopicDTO(TopicDTO):
    id: str


class FindTopicDTO(FindDTO):
    type: Optional[str] = Field(default=None)
    tags: Optional[List[str]] = Field(default=[])
    # ...only resource-specific top-level filter fields
```

`FindDTO` (from `schemas/__init__.py`) already provides `search`, `search_by`,
`operator`, `orderBy`, `order`, `page`, `size`, `searchIgnoreSpecial`,
`filters`. Extra top-level fields become automatic equality/`IN` filters for
free (see step 4).

## 4. Service (`service/topic.py`)

```python
from loguru import logger
from util.database import session_scope
from util.helper import get_md5
from repositories.topic import TopicRepository
from schemas.topic import TopicDTO, UpdateTopicDTO


class Topic:
    def add(self, dto: TopicDTO):
        legacy_id = get_md5(json.dumps(dto.dict()))
        with session_scope() as session:
            repo = TopicRepository(session)
            if repo.get_by_legacy_id(legacy_id):
                raise Exception("data already exist!")
            return repo.create({**dto.dict(), "legacyId": legacy_id})

    def update(self, dto: UpdateTopicDTO):
        with session_scope() as session:
            repo = TopicRepository(session)
            if not repo.get_by_id(dto.id):
                return f"There is no data with id: {dto.id}"
            return repo.upsert(dto.id, dto.dict())

    def get_by_id(self, _id):
        with session_scope() as session:
            return TopicRepository(session).get_by_id(_id)

    def delete(self, _id):
        with session_scope() as session:
            TopicRepository(session).delete(_id)
        return f"{_id} has been deleted."

    def get_all(self, dto):
        with session_scope() as session:
            repo = TopicRepository(session)
            where = repo.build_filter(dto, text_type="name,description")
            data = repo.find(where=where,
                             skip=(dto.page - 1) * dto.size,
                             limit=dto.size,
                             order_by=dto.orderBy,
                             order=dto.order)
            return data, repo.count(where=where)
```

Notes:
- `legacy_id` is an MD5 hash of the create payload (`get_md5(json.dumps(dto.dict()))`) — deterministic, not a random UUID. Duplicate `add` calls with identical payloads raise `"data already exist!"`.
- `text_type="name,description"` tells `build_filter` which fields get partial `ILIKE` matching when they appear as plain top-level DTO values (as opposed to exact-match). Adjust to whichever free-text fields the resource has.

## 5. The Filter Engine — `build_filter` (do not reimplement)

Defined once in `util/sql_query_builder.py`, shared by every `get_all`. Given a
`FindDTO`-derived DTO instance, it builds a list of SQLAlchemy WHERE
expressions handling, in order:

1. `id`/`_id` → PK equality (`UUID`).
2. `startDate`/`endDate` → range on `created_at`.
3. `timeframe: {field, start, end}` → range on the given field.
4. `searchIgnoreSpecial` → strips special chars from `search`.
5. `search` + `search_by` (+ optional `operator: "and"|"or"`) → `ILIKE`/word-boundary `~*`.
6. `multiSearch` + `search_by` → word-boundary regex across fields.
7. `filters: [...]` (the structured filter list) → `build_filter_conditions`, supporting `is`, `is not`, `is one of`, `greater than equals`, `less than equals`, `is between`, `is exist`, `is contains`, `all`.
8. Every remaining non-ignored DTO field with a non-`None` value: list → `IN` (JSONB array → `?|`), string with `!` → `!=`, field in `text_type` → `ILIKE`, otherwise exact equality.

This is why `FindTopicDTO` only needs to declare extra top-level fields — no
extra code; `build_filter` picks them up automatically.

## 6. Router (`router/topic.py`)

Copy `router/group.py` verbatim, rename `Group` → `Topic`,
`GroupDTO`/`UpdateGroupDTO` → `TopicDTO`/`UpdateTopicDTO`, and use `FindTopicDTO`
(not the bare `FindDTO`) as the `/get-all` body type if you added
resource-specific filter fields.

```python
import os
from time import time
from fastapi import APIRouter, HTTPException
from util.helper import get_execution_time, router_param_builder, is_include_schema
from schemas.base_response import BaseResponseFailed, BaseResponse
from schemas.metadata import MetadataSuccess, MetadataFailed
from schemas.pagination import Pagination
from schemas.topic import TopicDTO, UpdateTopicDTO, FindTopicDTO
from service.topic import Topic

obj = Topic()
tag = os.path.splitext(os.path.basename(os.path.abspath(__file__)))[0]
router = APIRouter(**router_param_builder(tag))


@router.post("/add", include_in_schema=is_include_schema(tag, "add"))
def add(dto: TopicDTO):
    start_time = time()
    try:
        return BaseResponse(data=obj.add(dto),
                             metaData=MetadataSuccess(execution_time=get_execution_time(start_time)))
    except Exception as error:
        raise HTTPException(status_code=400, detail=BaseResponseFailed(
            metaData=MetadataFailed(execution_time=get_execution_time(start_time),
                                     message=str(error))).dict())
```

Every handler follows the same skeleton: `start_time = time()`, call the
service, wrap success in `BaseResponse(data=..., metaData=MetadataSuccess(...))`,
wrap failure in `HTTPException(400, BaseResponseFailed(metaData=MetadataFailed(...)).dict())`.
Never deviate — the frontend envelope decoding depends on it.

`router_param_builder(tag)` derives the URL prefix from the filename
(`router/topic.py` → `/topic`) and attaches `JWTBearer()` as a dependency when
`settings.JWT_ACTIVE`. Don't hardcode the prefix.

## 7. Registration

`models/__init__.py` — re-export the model so Alembic autogenerate sees it:
```python
from models.topic import Topic
```

`api.py` — add the router to `ROUTER_MODULES` (key = module filename, no `.py`):
```python
ROUTER_MODULES = {
    ...
    "topic": "topic",
}
```

Then generate + apply the migration:
```bash
alembic revision --autogenerate -m "add topics table"
alembic upgrade head
```

## Response Envelope Reference

```
BaseResponse:      { metaData, data, additionalInfo, copyright }
MetadataSuccess:    { pagination, status: true,  executionTime, responseCode: 200, message: "Success" }
MetadataFailed:     { status: false, executionTime, responseCode: 400, message: "<error>" }
Pagination:         { size, totalElements, totalPages, scrollId }
                    → build via Pagination.count_total_pages(dto.size, count)
```

The repository already returns `id` (UUID string) and camelCase fields — no
`_id` popping, no `change_field_id` anywhere.

## Verification Checklist

- [ ] `models/<name>.py`: `<Name>(TimestampMixin, Base)` with `__tablename__` in snake_case.
- [ ] `repositories/<name>.py`: `class <Name>Repository(BaseSQLRepository): model = <Name>`.
- [ ] `schemas/<name>.py`: `<Name>DTO`, `Update<Name>DTO(id: str)`, `Find<Name>DTO(FindDTO)`.
- [ ] `service/<name>.py`: mirrors `service/group.py`; all DB access via repository inside `session_scope()`.
- [ ] `router/<name>.py`: five endpoints, identical try/except envelope skeleton, `FindTopicDTO`-typed `get-all` body.
- [ ] `models/__init__.py` re-exports the new model.
- [ ] Alembic migration generated + `alembic upgrade head` runs clean.
- [ ] `api.py` `ROUTER_MODULES` includes the new key.
- [ ] `python -c "import api"` succeeds and the five `/<name>/*` routes appear in `app.routes`.
