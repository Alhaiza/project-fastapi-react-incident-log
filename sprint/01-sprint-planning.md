# Sprint Planning

Master tracking table for every sprint in this project. Update on every status change, sprint creation, or sprint move.

> **Project blueprint:** no `brief/` exists for this project; scope comes from the M1–M4 roadmap of the Tactical Incident & Operations Log.

| Sprint                       | Goal                                                    | Status  | Depends On | Brief | References                                              | Created At | Started At | Completed At |
|------------------------------|---------------------------------------------------------|---------|------------|-------|---------------------------------------------------------|------------|------------|--------------|
| Sprint 01 — incident-log     | Track incidents end to end: database, API, and web UI   | ✅ Done | -          | -     | [docs/api/incident.md](../docs/api/incident.md)         | 2026-12-29 | 2026-12-29 | 2026-12-29   |

## Sprint 01 — Milestone Tracking

| ID   | Milestone                                                                 | Status  | Verification                                                         |
|------|---------------------------------------------------------------------------|---------|----------------------------------------------------------------------|
| M1.1 | `Incident` model, `IdentityKeyMixin`, `one_of()`                          | ✅ DONE | 15 columns in `Base.metadata`                                        |
| M1.2 | Migration `0003_add_incidents_table.py`                                   | ✅ DONE | Only `incidents` objects touched                                     |
| M1.3 | `upgrade → downgrade -1 → upgrade` on `basic_crud_db`                     | ✅ DONE | `0003 (head)`, `alembic check` clean, 9 tables                       |
| M2.1 | Pydantic v2 DTOs (`extra="forbid"`)                                       | ✅ DONE | Positive and negative validation checks                              |
| M2.2 | `IncidentRepository` with integer PK                                      | ✅ DONE | No `to_uuid()`, `exists_by_code()`                                   |
| M2.3 | `service/incident.py`                                                     | ✅ DONE | Duplicate `400`, allowlist, pagination                               |
| M2.4 | Router, `api.py` registration, smoke test                                 | ✅ DONE | 5 `/incident/*` endpoints, DB back to 0 rows                         |
| M3.1 | `types/incident.ts`, `incident.service.ts`, endpoint constants            | ✅ DONE | `tsc` clean on touched files                                         |
| M3.2 | `IncidentBadges`, `IncidentFilterBar`                                     | ✅ DONE | 300ms debounce, 0 forbidden classes                                  |
| M3.3 | `IncidentTable` (server-side)                                             | ✅ DONE | Sorting and pagination bound to `metaData.pagination`                |
| M3.4 | `IncidentFormModal`, `IncidentDeleteDialog`                               | ✅ DONE | Zod plus backend `400`/`422` banner                                  |
| M3.5 | `IncidentPage`, `/incidents` route                                        | ✅ DONE | ESLint exit 0, `vite build` exit 0                                   |
| M4.1 | E2E CRUD via Vite proxy and Chrome Headless                               | ✅ DONE | 0 uncaught exceptions, DB back to 0 rows                             |
| M4.2 | `BE_JWT_ACTIVE=true` enforcement                                          | ✅ DONE | `401` / `403` / `200`, `.env` restored to `false`                    |
| M4.3 | Regression, port cleanup, hygiene                                         | ✅ DONE | `group`, `user`, `openapi`, `/` return `200`                         |

**Status legend:** 📋 Planned · 🚧 In Progress · ✅ Done · ⏸ Paused · ❌ Cancelled

---

*This file is updated whenever a sprint status changes, a new sprint is added, or when a phase begins/ends.*
*To add a new sprint after initial setup, follow the workflow in `skills/sprint-builder/SKILL.md` Step 2.*
*Append-only: never delete a sprint row. Cancelled sprints stay visible with status `❌ Cancelled` and a one-line reason.*
