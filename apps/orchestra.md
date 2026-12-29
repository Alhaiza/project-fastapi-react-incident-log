# Orchestra — Apps

> AI: Read this file FIRST before any file operation. Do NOT scan the filesystem.
> Update immediately after every execution — append new files and mark features done.

## Features Implemented

- ✅ Tactical Incident & Operations Log (`incident`) — table `incidents`, `/incident/*` API, `/incidents` page (2026-12-29)

---

## File Index

### Backend (`apps/backend/`)

| File | Purpose |
|------|---------|
| `models/incident.py` | `Incident` ORM model (`incidents`, `bigint` identity PK, `CHECK` constraints) |
| `models/base.py` | `IdentityKeyMixin` and `one_of()` helpers |
| `migrations/versions/0003_add_incidents_table.py` | Creates the `incidents` table and indexes |
| `schemas/incident.py` | Pydantic v2 DTOs (`extra="forbid"`) and sort/search allowlist |
| `repositories/incident.py` | `IncidentRepository` (integer PK, `exists_by_code`) |
| `service/incident.py` | Business logic with `session_scope()` and `400` error mapping |
| `router/incident.py` | `/incident/add`, `/get-all`, `/get-one`, `/update`, `/delete` |
| `tests/feature/test_incident.py` | Permanent CRUD, `400`, and `422` regression suite |

### Web (`apps/web/`)

| File | Purpose |
|------|---------|
| `src/types/incident.ts` | Incident types and enum constants |
| `src/services/incident.service.ts` | `incidentService` with payload sanitizers and error extractor |
| `src/modules/incident/schemas/incident-form.schema.ts` | Zod form schema and payload converters |
| `src/modules/incident/components/IncidentBadges.tsx` | Severity, status, and environment badges |
| `src/modules/incident/components/IncidentFilterBar.tsx` | Debounced search and enum filters |
| `src/modules/incident/components/IncidentTable.tsx` | Server-side TanStack table |
| `src/modules/incident/components/IncidentFormModal.tsx` | Create and edit modal |
| `src/modules/incident/components/IncidentDeleteDialog.tsx` | Delete confirmation |
| `src/modules/incident/pages/IncidentPage.tsx` | `/incidents` route page |
| `src/config/menu/app.menu.ts` | `incident-log` menu entry |

### Mobile (`apps/mobile/`)

| File | Purpose |
|------|---------|
