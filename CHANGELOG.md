# Changelog

All notable changes to the backend are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

`2026-12-30`

### Added

- Production VPS + Dokploy deployment guide (`docs/DEPLOYMENT_VPS_DOKPLOY.md`) covering Ubuntu
  24.04 SSH/UFW hardening, Dokploy + GHCR registry setup, private PostgreSQL/Redis provisioning
  on `prod_db_net`, `compose.prod.yaml` env parity, post-deploy verification, backups, and rollback.
- Production deployment artifacts for Dokploy/Coolify and GHCR (`compose.prod.yaml`,
  `.env.prod.example`, `.github/workflows/deploy.yml`): pre-built GHCR images with one-shot
  `migrate` (`alembic upgrade head`) init-service gating `backend`, zero public host ports,
  separated `app_net`/`db_net`/`proxy_net` networks, `json-file` log rotation, and a 4-job
  GitHub Actions CI/CD pipeline (`test-backend`, `test-web`, `build-push`, `deploy`).
- Docker integration for full-stack local deployment (`compose.yaml`, `apps/backend/Dockerfile`,
  `apps/backend/.dockerignore`, `apps/web/Dockerfile`, `apps/web/.dockerignore`,
  `apps/web/nginx.conf`, `.env.docker.example`): multi-stage non-root builds on
  `python:3.12.10-slim`, `node:26.15.1-alpine`, and `nginx:1.30.9-alpine` connected to the shared
  `local-db_db_net` PostgreSQL/Redis Docker network with loopback port bindings, read-only root
  filesystems, memory caps, and Nginx reverse proxying for `/api/v1/apps/` and `/cdn-assets/`.

### Changed

- Standardized Docker and PostgreSQL naming across local, production, CI/CD, and docs
  (`compose.yaml`, `compose.prod.yaml`, `.env.docker.example`, `.env.prod.example`,
  `.github/workflows/deploy.yml`, `apps/web/package.json`, `README.md`,
  `docs/DEPLOYMENT_VPS_DOKPLOY.md`): renamed stack/images/containers to `tactical-incident`
  (`tactical-incident-backend`, `tactical-incident-web`, GHCR prefix
  `ghcr.io/<owner>/tactical-incident`) and migrated PostgreSQL database to `db_tactical_incident`.
- `POST /incident/add` (`apps/backend/schemas/incident.py`, `apps/backend/repositories/incident.py`,
  `apps/backend/service/incident.py`, `docs/api/incident.md`): server now auto-generates sequential
  `INC-<YYYY>-<SEQ>` incident codes under a PostgreSQL transaction advisory lock
  (`pg_advisory_xact_lock`, namespace `7271002`) with 3x collision retry, ignoring any client-sent
  `code`; `PUT /incident/update` treats `code` as immutable.
- `apps/web/src/modules/incident/components/IncidentFormModal.tsx`,
  `apps/web/src/modules/incident/schemas/incident-form.schema.ts`,
  `apps/web/src/services/incident.service.ts`, and `apps/web/src/types/incident.ts`: removed the
  manual `Incident Code` input and payload field from create/edit forms while keeping `code` visible
  read-only in edit modal headers, table columns, sorting, and search.

### Fixed

- `apps/backend/auth/auth_bearer.py`: removed the hardcoded JWT bypass token check in `JWTBearer`
  so all authenticated requests require a valid signed token when `BE_JWT_ACTIVE=true`.
- `apps/backend/config/base.py`, `apps/backend/api.py`, and `.env.docker.example`: replaced the
  hardcoded `CORSMiddleware` origin list with environment-driven `BE_CORS_ORIGINS` parsing
  (defaulting to local dev origins and filtering out wildcard `*` when `allow_credentials=True`).
- `apps/web/index.html`: replaced all `{{...}}` SEO and Open Graph metadata placeholders with
  Tactical Incident & Operations Log metadata.

`2026-12-29`

### Added

- Local development incident seeding CLI (`apps/backend/scripts/seed_incidents.py`): idempotent
  insertion of 15 synthetic incidents (`INC-2026-001` through `INC-2026-015`) via
  `IncidentCreateDTO` and `add_incident()` with deterministic `--cleanup` deletion by code.
- Governance alignment: permanent `apps/backend/tests/feature/test_incident.py` suite (CRUD, duplicate
  `400`, validation `422`, page `999`; run with `python -m unittest discover -s tests -t .`),
  `docs/api/incident.md`, `/incident/*` rows in `docs/api-spec.md`, `incident-log` entry in
  `apps/web/src/config/menu/app.menu.ts`, and trace files in `changelog/`, `sprint/01-sprint-planning.md`,
  and `apps/orchestra.md`.
- Tactical Dark frontend CRUD module for `/incidents` (`apps/web/src/modules/incident/`,
  `apps/web/src/types/incident.ts`, `apps/web/src/services/incident.service.ts`, registered in
  `apps/web/src/routes/main.routes.tsx`): server-side TanStack Table with sorting and pagination,
  300ms debounced search and enum filters, Zod-validated create/edit modal with UTC timestamp
  conversion and backend `400`/`422` error display, and delete confirmation dialog.
- Incident CRUD API (`apps/backend/router/incident.py`, registered in `apps/backend/api.py`):
  `POST /incident/add`, `POST /incident/get-all`, `GET /incident/get-one?id=`,
  `PUT /incident/update`, and `DELETE /incident/delete?id=` backed by Pydantic v2 strict contracts
  (`apps/backend/schemas/incident.py`), integer-PK `IncidentRepository`
  (`apps/backend/repositories/incident.py`), and synchronous service logic
  (`apps/backend/service/incident.py`).
- `incidents` table (`apps/backend/models/incident.py`, Alembic revision
  `0003_add_incidents_table.py`) with `bigint` identity primary key (`IdentityKeyMixin`), unique
  indexed `code`, typed operational context columns (`source_system`, `affected_service`,
  `environment`, `external_reference`, `resolution_notes`), and `CHECK` constraints (`one_of()` in
  `apps/backend/models/base.py`) for `severity`, `status`, and `environment`.

### Changed

- Updated root `README.md` incrementally with the Tactical Incident & Operations Log overview,
  implemented backend/frontend capabilities, monorepo layout highlights, local quick start
  (migration, seeding, servers, tests), and tracked documentation links.
- Verified `BE_JWT_ACTIVE=true` enforcement across `/incident/*` end-to-end (`401`
  unauthenticated, `403` invalid token, `200` with valid Bearer JWT across Create, Read, Filter,
  Update, and Delete) and restored `apps/backend/.env` to `BE_JWT_ACTIVE=false` for local
  development.

### Fixed

- `apps/web/src/styles/components.css`, `apps/web/src/components/ui/dialog.tsx`, and
  `apps/web/src/modules/incident/components/IncidentDeleteDialog.tsx`: removed redundant
  `translate(-50%, -50%)` from `@keyframes dialog-content-in`/`dialog-content-out` to eliminate
  Tailwind v4 double-translation clipping dialogs to the top-left viewport edge, replaced
  `bg-black/80` overlay with solid `bg-background-primary`, added `w-[calc(100%-2rem)]` mobile
  gutter and `max-h-[90vh]` flex overflow containment.
- `apps/web/src/index.css`: bound `--font-sans` to `"Montserrat"` inside `.dark` so Tactical Dark
  `/incidents` renders Montserrat per `design/web/DESIGN.md` without altering light-mode `/`.
- `apps/web/src/services/api-client.ts`: attached `Authorization: Bearer <token>` from
  `localStorage`/`sessionStorage` (`access_token`) alongside cookie credentials, fixed the
  `/auth/refresh` path concatenation (`/appsapps/` bug), and preserved the backend `401` detail
  message when unauthenticated.
