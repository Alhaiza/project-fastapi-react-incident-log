# AGENTS.md — backend

Backend-specific guidance for `apps/backend/`, the FastAPI service that exposes event formation
data over HTTP. The general engineering rules (naming, layering, async, error handling, comments,
testing) live in [`../AGENTS.md`](../AGENTS.md) and apply here in full. This file only adds what is
specific to the backend. If the two conflict, this file wins for code under `apps/backend/`.

Stack: Python 3.12, FastAPI, Pydantic v2, pydantic-settings, uvicorn, managed with `uv`.

## Hard Rules

Every change must satisfy all of these. They are review blockers, not suggestions.

### Don't

- **Don't over-comment.**
  - No comment that restates the code.
  - No file-level docstring longer than one short paragraph.
  - No function docstring longer than one sentence.
  - No docstrings on trivial private helpers.
  - Route `summary`/`description` belong in the decorator, not in a docstring that repeats them.
- **Don't abbreviate identifiers.**
  - Not even in loops or comprehensions: write `for key, value in items.items()`, not
    `for k, v in ...`.
  - Avoid names like `res`, `req`, `resp`, `tmp`, `cfg`, `db`, `svc`, `e`; use `result`,
    `request`, `response`, `config`, `session`, `service`, `error`.
  - Only universally canonical short forms are allowed: `id`, `url`, `api`, `http`, `llm`, `sql`.
- **Don't use non-English or non-canonical names.**
  - Files, folders, classes, functions, variables, constants, and JSON fields use canonical
    English.
  - `snake_case` for files, modules, functions, variables, and JSON fields; `PascalCase` for
    classes, Pydantic models, and exceptions.
  - Reuse the term the codebase already uses for a concept instead of inventing a synonym.
- **Don't exceed the file size limit.**
  - Aim for at most 300 lines per file; 500 lines is the hard limit.
  - Split by responsibility, not by line count: one router module per resource, one service
    module per resource.
- **Don't write redundant code.**
  - No duplicated logic, copy-pasted variants, or wrappers that only alias another function.
  - Before writing a helper, schema, or dependency, search for an existing one.
  - When you replace a module, delete the old one in the same change once nothing imports it.
- **Don't mix responsibilities.**
  - Routers do HTTP only: parse input, call one service function, return a schema.
  - Services hold business rules and never import `fastapi`.
  - Database and client modules do I/O only and hold no business rules.
- **Don't leak internals through the API.**
  - Never return a database model or a raw `dict` from a route; always declare
    `response_model` (or a return type annotation) with a schema from `source/schemas/`.
  - Never expose stack traces, SQL, or upstream error bodies in responses.
- **Don't block the event loop.**
  - Route handlers and services are `async def`.
  - Use async libraries for I/O (`httpx.AsyncClient`, an async database driver). Never call
    `requests`, `time.sleep`, or a sync driver inside `async def`.
- **Don't put code in the wrong folder.** Follow the folder convention below.
- **Don't skip the changelog.** Every added, changed, or fixed behavior gets a dated entry in
  `CHANGELOG.md` (see [Changelog](#changelog)).

### Folder Convention

```text
apps/backend/
├── source/
│   ├── main.py        # app factory: create FastAPI app, lifespan, include routers, handlers
│   ├── dependencies.py # Annotated dependency aliases (session, clients from app.state)
│   ├── configs/       # Settings (pydantic-settings) and the shared settings instance
│   ├── routers/       # APIRouter per resource: HTTP only, thin
│   ├── schemas/       # Pydantic request/response models (the public API contract)
│   ├── services/      # business rules and use cases; framework-agnostic
│   ├── models/        # persistence models (database rows / tables)
│   ├── database/      # engine, session factory, and the session dependency
│   └── clients/       # async clients for external services (one module per service)
├── migration/         # Alembic environment (env.py) and versions/, schema public only
├── alembic.ini
└── tests/             # outside source/, mirroring its structure
```

- Dependencies point one way: `routers → services → (database, models, clients)`.
  - `routers/` imports `services/`, `schemas/`, and `dependencies.py`; never `database/`
    queries or `clients/` directly.
  - `services/` never imports `fastapi` or `routers/`; it raises domain exceptions, not
    `HTTPException`.
  - `schemas/` and `models/` import nothing from the other layers.
- `main.py` is the composition root: it builds the app, owns the lifespan (opening and closing
  clients and database pools), registers exception handlers, and includes routers.
- Tests live in `apps/backend/tests/`, never inside `source/`.

### Changelog

Every change that adds, changes, removes, or fixes behavior must be recorded in
[`CHANGELOG.md`](CHANGELOG.md) in the same change. The file follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

- Record entries under `## [Unreleased]`, grouped by the date of the change (`yyyy-mm-dd`),
  newest date first. If a block for today already exists, add to it.
- Inside a date block, use only `### Added`, `### Changed`, `### Fixed`, in that order, and omit
  empty ones.
- One entry per line, written for an API consumer or backend developer, not as a commit log.
  - Name endpoints (`GET /events/{event_id}`), settings, and modules exactly.
  - Prefix breaking changes with **Breaking:**, for example a removed response field or a renamed
    environment variable.
- Do not record pure refactors with no visible effect, test-only changes, or formatting.

## Commands

Run everything from `apps/backend/`.

```bash
uv sync --extra dev                                   # install runtime + dev dependencies
uv run uvicorn source.main:app --reload --host 0.0.0.0  # dev server, reachable from the network
uv run pytest -q                                      # test suite
uvx ruff check source tests                           # lint (line length 100, target py312)
uvx ruff format source tests                          # format
uv run alembic upgrade head                           # apply migrations
uv run alembic revision --autogenerate -m "<change>"  # new migration from models
uv run alembic check                                  # models and database agree
```

Containers run from the repository root:

```bash
make run-backend        # build the image and start it on BACKEND_PORT (default 8002)
make down-backend       # stop and remove the container
make migrate-backend    # alembic upgrade head inside the image
```

- The image (`Dockerfile`, Python 3.12 + `uv sync --frozen --no-dev`) runs uvicorn as a non-root
  user and checks `GET /healthz`, which touches neither the database nor ACIS.
- Settings come from `apps/backend/.env` through compose `env_file`; `.dockerignore` keeps `.env`,
  `.venv`, and tests out of the image. Compose interpolates `$` in env files, so escape a literal
  `$` in a secret as `$$`.

- Add dependencies with `uv add <package>` (dev: `uv add --optional dev <package>`) and remove
  them with `uv remove <package>`. Commit `pyproject.toml` and `uv.lock` together.
- Packages under `source/` are discovered automatically (`[tool.setuptools.packages.find]`), so a
  new package only needs an `__init__.py`.
- If another project's virtualenv is active, `uv` warns about `VIRTUAL_ENV` and ignores it. Run
  `deactivate` first or just rely on `uv run`.

## Configuration

- All configuration goes through `Settings` in [`source/configs/base.py`](source/configs/base.py)
  (pydantic `BaseSettings`). Import the shared instance with
  `from source.configs import settings`.
- Precedence: field default < `apps/backend/.env` < real environment.
- Every environment variable carries the `BACKEND_` prefix (`database_url` ↔
  `BACKEND_DATABASE_URL`), set via `SettingsConfigDict(env_prefix="BACKEND_")`.
- Settings exist only for code that reads them. When you add or remove a setting, update
  `Settings` and [`.env.example`](.env.example) together.
- Do not read `os.environ` anywhere else.
- Secrets (database URL, API keys) belong in `.env` only, never in defaults or `.env.example`
  values. Type them as `SecretStr`.

## FastAPI

- **App factory.** `source/main.py` exposes `create_app() -> FastAPI` and a module-level
  `app = create_app()`. Startup and shutdown use the `lifespan` context manager; never
  `@app.on_event`.
- **Routers.** One `APIRouter(prefix="/<resource>", tags=["<resource>"])` per module in
  `routers/`, named after the plural resource (`routers/events.py`). Version prefixes such as
  `/api/v1` are applied once in `main.py` with `include_router`, not per route.
- **Dependencies.** Use `Annotated` aliases for shared dependencies and reuse them:

  ```python
  SessionDependency = Annotated[AsyncSession, Depends(get_session)]
  ```

  Dependencies that hold resources use `yield` so cleanup always runs.
- **Status codes.** Set `status_code=` explicitly on create (`201`) and delete (`204`) routes.
- **Errors.** Services raise exceptions defined in the service layer (for example
  `EventNotFoundError`). Map them to HTTP responses in one place with exception handlers
  registered in `main.py`. Routes raise `HTTPException` only for pure HTTP concerns.
- **Pagination.** List endpoints accept `limit` and `offset` (or a cursor) with bounded
  `Query(ge=..., le=...)` validation; never return an unbounded list.

## Pydantic

- Pydantic v2 only: `model_config = ConfigDict(...)`, `model_validate`, `model_dump`,
  `field_validator`, `model_validator`. Never use v1 APIs (`class Config`, `.dict()`,
  `.parse_obj()`, `@validator`).
- Schemas are grouped per resource in `schemas/<resource>.py` and named by role:
  `EventCreate`, `EventUpdate`, `EventResponse`, `EventListResponse`. Shared bases go in
  `schemas/common.py`.
- Request schemas use `ConfigDict(extra="forbid")` so unknown fields fail fast.
- Response schemas built from ORM objects use `ConfigDict(from_attributes=True)`.
- Use precise types (`UUID`, `datetime` with timezone, `HttpUrl`, `Literal`, `Enum`,
  `Field(ge=..., max_length=...)`) instead of loose `str`/`int` plus manual checks.
- Use built-in generics and `X | None` (`list[str]`, `dict[str, int]`), not `typing.List` or
  `Optional`.

## Database

- [`source/database/session.py`](source/database/session.py) owns the async engine, the session
  factory, and the `get_session` dependency. Nothing else creates engines or sessions.
- The connection pool is opened and disposed in the app lifespan.
- Queries live in services (or a per-resource query module next to them when they grow), never
  in routers.
- Schema changes go through migrations; never call `create_all` outside tests.
- **Schema `public` only.** Backend tables live in `public`; other schemas (for example the
  engine's `silver`) belong to other stacks and are excluded from autogenerate in
  `migration/env.py`. Models do not set `schema=`, so reflection and models agree.
- **Migrations** live in `migration/versions/` (Alembic, async engine from `Settings`). Review
  every autogenerated file before applying it, keep `upgrade()` and `downgrade()` symmetric, and
  put reference data (for example `platforms`) in the migration with `op.bulk_insert`.
- **Table design** (see [`docs/proposed_schemas.dbml`](docs/proposed_schemas.dbml)):
  - Surrogate keys are `bigint` identity (`IdentityKeyMixin`); external ids (ACIS) are natural
    keys or unique columns.
  - No JSONB for data we act on: use typed columns.
  - Closed value sets are `varchar` + `CHECK` (`one_of()` in `models/base.py`), not native enums.
  - Index every foreign key; PostgreSQL does not do it automatically.

## External Clients

- One async module per service in `clients/` (`clients/<service>.py`), configured from
  `Settings`, with explicit timeouts.
- Clients are created once in the lifespan and injected through a dependency; never construct
  an `httpx.AsyncClient` per request.
- Retry only transient errors (timeouts, connection errors, 5xx), never 4xx.

## Testing

- Use FastAPI's `TestClient` (or `httpx.AsyncClient` with `ASGITransport`) against
  `create_app()`.
- Replace dependencies with `app.dependency_overrides`, not monkeypatching module globals.
- Tests must not touch the network or a shared database. Stub HTTP with
  `httpx.MockTransport`, and use a throwaway database per test session.
- Async code without `TestClient` is tested with `asyncio.run(...)` inside ordinary test
  functions; `pytest-asyncio` is not a dependency.
- Every new endpoint gets at least a success test and one error test (validation or not found).
