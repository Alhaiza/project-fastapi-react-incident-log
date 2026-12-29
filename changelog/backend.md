# Backend Changelog

Tracks all backend changes across sprints — API routes added, DB migrations applied, services built, auth changes.

Append-only. Newest entries at the top. Updated whenever a backend task is created or completed.

---

<!-- ENTRY FORMAT:
### YYYY-MM-DD · [Sprint NN — slug](../sprint/active/NN-slug/sprint.md) · Task: [task title](../sprint/.../backend/NN-task.md) · STATUS

**Event:** Task created | Task completed | Files modified
**Files:** `path/to/route.py`, `path/to/migration.sql`
> One-line summary of what changed or was delivered.
-->

### 2026-12-29 · Sprint 01 — incident-log · Task: M4.2 + regression suite · ✅ Done

**Event:** Task completed
**Files:** `apps/backend/tests/feature/test_incident.py`, `docs/api/incident.md`, `docs/api-spec.md`
> `BE_JWT_ACTIVE=true` verified (`401` no token, `403` invalid token, `200` valid JWT) and `.env` restored to `false`; permanent `unittest`/`TestClient` suite covers CRUD, duplicate `400`, validation `422`, and page `999`, and removes its own rows.

### 2026-12-29 · Sprint 01 — incident-log · Task: M2.1–M2.4 API, service, router · ✅ Done

**Event:** Task completed
**Files:** `apps/backend/schemas/incident.py`, `apps/backend/repositories/incident.py`, `apps/backend/repositories/__init__.py`, `apps/backend/service/incident.py`, `apps/backend/router/incident.py`, `apps/backend/api.py`
> Pydantic v2 strict DTOs (`extra="forbid"`), integer-PK `IncidentRepository` with `exists_by_code()`, service with `session_scope()`, `IntegrityError` mapped to `400`, an 11-field sort/search allowlist, and five `/incident/*` endpoints registered in `ROUTER_MODULES`.

### 2026-12-29 · Sprint 01 — incident-log · Task: M1.1–M1.3 incidents table · ✅ Done

**Event:** Task completed
**Files:** `apps/backend/models/incident.py`, `apps/backend/models/base.py`, `apps/backend/models/__init__.py`, `apps/backend/migrations/versions/0003_add_incidents_table.py`
> `incidents` table (15 columns, `bigint` identity PK, unique `code`, `CHECK` on `severity`/`status`/`environment`, no JSONB) via `IdentityKeyMixin` and `one_of()`; migration `0003 (head)` passed `upgrade → downgrade -1 → upgrade` and `alembic check`, 9 tables in `public`.
