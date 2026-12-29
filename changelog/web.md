# Web Changelog

Tracks all frontend changes across sprints — screens added, components built, bugs fixed, design tokens applied.

Append-only. Newest entries at the top. Updated whenever a frontend task is created or completed.

---

<!-- ENTRY FORMAT:
### YYYY-MM-DD · [Sprint NN — slug](../sprint/active/NN-slug/sprint.md) · Task: [task title](../sprint/.../frontend/NN-task.md) · STATUS

**Event:** Task created | Task completed | Files modified
**Files:** `path/to/file.tsx`, `path/to/style.css`
> One-line summary of what changed or was delivered.
-->

### 2026-12-29 · Sprint 01 — incident-log · Task: Fix modal double-translation clipping & DESIGN.md dialog alignment · ✅ Done

**Event:** Files modified
**Files:** `apps/web/src/styles/components.css`, `apps/web/src/components/ui/dialog.tsx`, `apps/web/src/modules/incident/components/IncidentDeleteDialog.tsx`
> Removed duplicate `translate(-50%, -50%)` from `.dialog-content` keyframes conflicting with Tailwind v4 `translate`, replaced `bg-black/80` overlay with solid `bg-background-primary`, added `w-[calc(100%-2rem)]` and `max-h-[90vh]` containment; verified centered within `<= 2px` at `1366x768` and `375x812`.

### 2026-12-29 · Sprint 01 — incident-log · Task: M4.1 E2E + governance alignment · ✅ Done

**Event:** Task completed
**Files:** `apps/web/src/config/menu/app.menu.ts`, `apps/web/src/modules/incident/**`, `apps/web/src/index.css`, `apps/web/src/services/api-client.ts`
> Chrome Headless E2E through the Vite proxy passed (`.dark` isolation, `0` uncaught exceptions, no timezone drift); `/incidents` registered in `APP_MENU` and module imports use the `@/` alias.

### 2026-12-29 · Sprint 01 — incident-log · Task: M3.1–M3.5 Tactical Dark UI · ✅ Done

**Event:** Task completed
**Files:** `apps/web/src/types/incident.ts`, `apps/web/src/services/incident.service.ts`, `apps/web/src/services/api-endpoints.ts`, `apps/web/src/services/api-factory-crud.service.ts`, `apps/web/src/modules/incident/schemas/incident-form.schema.ts`, `apps/web/src/modules/incident/components/IncidentBadges.tsx`, `apps/web/src/modules/incident/components/IncidentFilterBar.tsx`, `apps/web/src/modules/incident/components/IncidentTable.tsx`, `apps/web/src/modules/incident/components/IncidentFormModal.tsx`, `apps/web/src/modules/incident/components/IncidentDeleteDialog.tsx`, `apps/web/src/modules/incident/pages/IncidentPage.tsx`, `apps/web/src/routes/main.routes.tsx`, `apps/web/index.html`
> `/incidents` page with server-side TanStack table, 300ms debounced filters, Zod create/edit modal showing backend `400`/`422`, delete dialog, Montserrat font, and `0` `rounded-`/`shadow-`/opacity modifiers.
