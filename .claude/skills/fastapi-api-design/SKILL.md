---
name: fastapi-api-design
description: "be-fastapi FastAPI conventions: router/schema/service/repository layout, BaseResponse envelope, JWT, pagination, file naming, encrypted payloads, PostgreSQL+SQLAlchemy data access. Use when adding or changing endpoints, schemas, or module boundaries."
---

# api-design — FastAPI API & Interface Conventions (be-fastapi)

## Use this skill when

- Adding a new FastAPI router/module or endpoint to the be-fastapi boilerplate
- Designing or changing request schemas (`UserDTO`, `UpdateUserDTO`, `FindUserDTO`)
- Standardising response shapes, pagination, or error envelopes
- Naming a new file in `router/`, `schemas/`, `service/`, `repositories/`, or `models/`
- Wiring router enablement (`ENABLED_ROUTERS`, `--routers` CLI flag, `is_include_schema`)

## Patterns (do this)

| Pattern | Example |
| --- | --- |
| Build router with `router_param_builder(tag)` | `router = APIRouter(**router_param_builder("user"))` |
| Gate every endpoint via `is_include_schema` | `@router.post("/add", include_in_schema=is_include_schema(tag, "add"))` |
| Standard CRUD verbs in `kebab-case` | `add`, `update`, `delete`, `get-all`, `get-one` |
| `id` for delete/get-one as **query param** | `DELETE /user/delete?id=...` |
| `id` for update inside the **request body** | `PUT /user/update` with `UpdateUserDTO.id` |
| `get-all` is **POST** with `FindDTO` body | `POST /user/get-all` carries pagination + filters |
| Wrap success in `BaseResponse + MetadataSuccess` | `BaseResponse(data=..., metaData=MetadataSuccess(execution_time=get_execution_time(start_time)))` |
| Wrap failure in `HTTPException(detail=BaseResponseFailed(...).dict())` | Always include `execution_time`, never leak secrets |
| List endpoints include `Pagination.count_total_pages(dto.size, count)` | Inside `MetadataSuccess.pagination` |
| Measure execution time | `start_time = time()` ... `get_execution_time(start_time)` |
| Service accesses data via `session_scope()` + repository | `with session_scope() as session: repo = RoleRepository(session)` |

## Anti-patterns (don't do this)

| Anti-pattern | Use instead |
| --- | --- |
| `DELETE /<module>/delete/{id}` (path param) | `DELETE /<module>/delete?id=...` (query param) |
| `GET /<module>/get-all` | `POST /<module>/get-all` with `FindDTO` body |
| `PUT /<module>/update/{id}` | `id` field inside `UpdateUserDTO` body |
| `router = APIRouter(prefix=..., tags=...)` raw | `router_param_builder(tag)` is mandatory |
| Missing `is_include_schema` on an endpoint | Schema exposure must be gated per endpoint |
| `metadata` or `meta_data` field | Always `metaData` (camelCase) |
| `executionTime` field | Always `execution_time` (snake_case) |
| Returning a raw dict | Always `BaseResponse` (envelope + encryption contract) |
| `def add(data: dict)` untyped input | Typed Pydantic DTO |
| Validating in service layer | Validate at the schema boundary |
| Reusing one DTO for create + update | Separate `UserDTO` and `UpdateUserDTO` |
| Path param before static route | Static routes declared first (avoids Starlette shadowing) |
| Service importing an ORM model directly | Repository is the only layer that touches ORM models |

---

## Overview

This boilerplate's API surface follows established conventions for router structure, schema modeling, response wrapping, pagination, and optional AES encryption at the HTTP boundary. Data access goes through **PostgreSQL + SQLAlchemy**, layered as:

```
router (thin) → service (business logic) → repository (SQLAlchemy) → models (ORM) → PostgreSQL
```

## Template map (what lives where)

- `api.py`
  - FastAPI app entrypoint, `ROUTER_MODULES` dict, CLI arg parsing, middleware, uvicorn runner
- `config/base.py`
  - `BaseSetting` via `pydantic.v1.BaseSettings`
  - `Setting` singleton that loads `.env` + CLI overrides
  - Builds `ACTIVE_ROUTERS` for schema inclusion
- `router/`
  - FastAPI routers (one file per module)
  - Conventional endpoints: `add`, `update`, `delete`, `get-all`, `get-one`, etc.
- `schemas/`
  - Pydantic DTOs for request bodies (`BaseFindDTO`, `FindDTO`, per-module DTOs)
  - Response envelope (`base_response.py`, `metadata.py`, `pagination.py`)
- `service/`
  - Business logic only — no ORM access
  - Uses `session_scope()` + repositories from `repositories/`
  - `Services` factory for `redis()`, `a_redis()` (no Mongo)
- `repositories/`
  - The **only** layer that touches ORM models
  - `BaseSQLRepository` + one repository per entity
- `models/`
  - SQLAlchemy ORM definitions (tables) — `base.py` + one module per entity
- `auth/`
  - JWT signing/decoding (`auth_handler.py`)
  - FastAPI auth dependencies (`auth_bearer.py`)
- `middleware/` and `router/middleware.py`
  - `RateLimitMiddleware` (Redis-backed), `DecryptPayload` (AES decryption)
- `util/`
  - `sql_query_builder` (SQLAlchemy filter builder), `case`, `uuid`, `database` (engine/session), crypto helpers, Redis clients
- `exceptions/`
  - `FusionBaseException` hierarchy with `ErrorCategory`/`ErrorSubCategory`

## Runtime & configuration conventions

### Run the server

```bash
python api.py --port 8020
python api.py --routers auth[login:refresh],user[get-all:get-one] --port 8020
```

### Router enablement

1) `--routers` CLI arg (comma-separated, supports endpoint filtering with brackets)
2) `ENABLED_ROUTERS` env (comma-separated allowlist; empty = all routers enabled)

## Router + endpoint design (the public contract)

### Router construction pattern

- `tag` is derived from the filename: `tag = os.path.splitext(os.path.basename(os.path.abspath(__file__)))[0]`
- `APIRouter` is created via `router_param_builder(tag)`
- Every endpoint uses `include_in_schema=is_include_schema(tag, endpoint_name)`

### Endpoint path style (RPC-style)

- `POST /<module>/add`
- `PUT /<module>/update`
- `DELETE /<module>/delete?id=...`
- `POST /<module>/get-all` (filter + pagination in request body)
- `GET /<module>/get-one?id=...`

## Schema conventions (inputs)

- Schemas live in `schemas/` and extend `pydantic.BaseModel` (via `CustomBaseModel`).
- `FindDTO` extends `BaseFindDTO` with `filters: list`.
- `BaseFindDTO` fields: `search`, `search_by` (list), `operator`, `orderBy`, `order`, `page`, `size`, `searchIgnoreSpecial`.
- `Update<Feature>DTO` extends the create DTO and adds `id: str`.
- Validate at boundaries (schema/router). Services assume schemas are well-formed.

## Data access conventions (PostgreSQL + SQLAlchemy)

The layering rule is strict: **services never import ORM models** — only repositories do.

```python
# service/role.py
from repositories import RoleRepository
from util.database import session_scope

def add(self, dto: RoleDTO):
    with session_scope() as session:
        repo = RoleRepository(session)
        return repo.create(dto.dict())
```

### Repository method cheat-sheet

| Need | Repository method |
| --- | --- |
| Single record by id | `repo.get_by_id(id)` |
| Single record by legacy MD5 key | `repo.get_by_legacy_id(md5)` |
| Single record by equality | `repo.find_one(email=...)` |
| List + pagination + sort | `repo.find(skip=..., limit=..., order_by=..., order=...)` |
| Count | `repo.count(where=...)` |
| Insert | `repo.create(data)` |
| Insert or update (ON CONFLICT) | `repo.upsert(id, data)` |
| Partial update | `repo.update(id, data)` |
| Delete | `repo.delete(id)` |
| Build filters from a DTO | `repo.build_filter(dto, text_type=...)` |

Complex filters (`$regex`, `$in`, `$gte`, …) are produced by `util/sql_query_builder.py` and passed as `where=` expressions — see `fastapi-data` for the full operator mapping.

## Response envelope conventions (outputs)

### Success

```python
start_time = time()
return BaseResponse(
    data=data,
    metaData=MetadataSuccess(execution_time=get_execution_time(start_time)),
)
```

### Success with pagination

```python
data, count = obj.get_all(dto)
return BaseResponse(
    data=data,
    metaData=MetadataSuccess(
        pagination=Pagination.count_total_pages(dto.size, count),
        execution_time=get_execution_time(start_time),
    ),
)
```

### Failure

```python
except Exception as error:
    raise HTTPException(
        status_code=400,
        detail=BaseResponseFailed(
            metaData=MetadataFailed(
                execution_time=get_execution_time(start_time),
                message=str(error),
            )
        ).dict(),
    )
```

## Optional payload encryption (ENC_ACTIVE)

When `settings.ENC_ACTIVE == True`:

- `DecryptPayload` middleware decrypts `{ "hashedPayload": "<base64 AES ECB>" }` for POST/PUT/PATCH requests
- `BaseResponse.model_dump()` and `BaseResponseFailed.dict()` automatically encrypt the entire response payload
- Never encrypt manually in handlers

## Checklist: add a new module/router

1. Create `schemas/<module>.py` (request DTOs + validators)
2. Create `models/<module>.py` (SQLAlchemy ORM table) + a migration via Alembic
3. Create `repositories/<module>.py` (bind `model = <Module>` to `BaseSQLRepository`)
4. Create `service/<module>.py` (business logic using `session_scope()` + repository)
5. Create `router/<module>.py` — `router_param_builder(tag)`, `BaseResponse`, `is_include_schema`
6. Register in `api.py` (`ROUTER_MODULES` dict)

> No collection-name env keys are needed — PostgreSQL tables come from Alembic migrations, not `MONGO_COLLECTION_*`.

---

> Detailed rules, full forbidden-pattern matrix, architectural integrity, canonical endpoint template, and the new-module checklist: [references/api-rules.md](references/api-rules.md)
