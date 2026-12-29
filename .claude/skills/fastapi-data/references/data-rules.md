# Data & Performance Rules

The absolute baseline rules for data access, performance, and async behavior.

---

## 3. Data, Safety & Performance

### DB Access Rules

Routers are STRICTLY FORBIDDEN from touching the SQLAlchemy engine/session or
the ORM directly. All DB access lives in `service/`, and the service goes
through `repositories/` — the only layer that touches ORM models.

### Layering

```
router/  →  service/  →  repositories/  →  models/ (ORM)  →  PostgreSQL
```

- `router/` — validates request, calls service, wraps in `BaseResponse`. No DB.
- `service/` — business logic. Talks to repositories with DTOs and camelCase dicts. No ORM imports.
- `repositories/` — the only layer that imports `models/*` and builds SQLAlchemy queries.
- `models/` — table definitions (SQLAlchemy 2.0 `Mapped` / `mapped_column`).

### Session Rules

- Use `with session_scope() as session:` for per-request work. It commits on
  success, rolls back on error, always closes.
- Singleton services (`Auth`, `TwoFactorService`) hold a repository with a lazy
  session; wrap every mutation in `with repo.transaction():` so the session
  never sits `idle in transaction` across requests.
- Never create a raw `engine.connect()` inside a service or router.

### Column Naming & Mapping

- Postgres columns are `snake_case`; the API shape is `camelCase`.
- `repositories/base.py` maps both ways (`camel_to_snake` / `snake_to_camel`).
- Never return `created_at` / `group_id` to API consumers — the repository
  returns `createdAt` / `groupId` automatically.

### Primary Key & Dedup

- Primary key = UUID v7 (`id`), generated in `models/base.py` via `util/uuid.uuid7()`.
- Deterministic dedup key = `legacy_id` (old Mongo MD5), kept as a unique column.
- Use `repo.get_by_legacy_id(md5)` to enforce duplicate-detection behaviour.

### Filtering — `build_filter`

- `repo.build_filter(dto, ...)` translates a `FindDTO` into SQLAlchemy WHERE
  expressions (replaces `mongo_query_builder`).
- `text_type` lists fields for `ILIKE` substring search when `search` is set.
- `additional_ignore` lists fields to skip in the generic field pass.
- The full operator mapping lives in `util/sql_query_builder.py` — do not
  reimplement it per service.

### Pagination & Metadata

- Paginated/list endpoints MUST populate `metaData.pagination` via `Pagination.count_total_pages(dto.size, count)`.
- Always set `execution_time` in both success and failure envelopes.
- Return `(data, count)` tuple from `get_all()` — the router constructs the `Pagination` object.

### Async & Threading

- `main.py` configures a `ThreadPoolExecutor` as the event loop's default executor via `loop.set_default_executor(threadpool)`.
- If an endpoint is `async` and you must call blocking code, use `await asyncio.to_thread(...)`.
- Do not introduce long CPU-bound loops in request handlers.

---

## Forbidden Patterns

| Pattern | Use Instead |
|---------|-------------|
| `engine.connect()` / raw `psycopg2` inside service or router | repository layer via `session_scope()` |
| Importing `models/*` inside a service | pass DTOs to `repo.build_filter` / repository methods |
| Hand-built SQL strings | SQLAlchemy expression builder |
| Hardcoded table/column names | ORM models + repository mapping |
| Returning `created_at` / snake_case columns in API | repository maps to `createdAt` / camelCase |
| Leaving password hashes in returned data | `data["password"] = "##########"` |
| `return BaseResponse(...)` from service | service returns plain data; router wraps |
| DB call directly in `router/` | all data access in `service/` + `repositories/` |
| Business logic in `router/` | belongs in `service/` |
| Holding a session open across requests | `session_scope()` / `transaction()` always close |
| `except: return None` | re-raise or propagate |
| `print(...)` for logging | `loguru.logger` |
| `time.sleep()` in async handler | `await asyncio.sleep()` |
| Long CPU loop in request handler | `asyncio.to_thread` or background queue |
| Logging passwords / tokens | never |
