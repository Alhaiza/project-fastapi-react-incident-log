---
name: reactjs-administrator
description: Build a CRUD list page under /administrator/* (e.g. User, Role, Group, Permission, Workspace, Topic). Composite recipe on top of reactjs-architecture, reactjs-features, reactjs-menu-config, reactjs-app-layout, reactjs-data-display, and reactjs-service. Read this before adding, removing, or changing any /administrator/* route, menu entry, or list page.
---

# Skill — Administrator CRUD List Page (Composite Recipe)

This is a **recipe skill**: it does not replace the base skills, it sequences them for one
recurring task — a paginated, filterable, role-agnostic CRUD list page mounted at
`/administrator/{resource}`. Read the base skills for the rules; read this file for the
order of operations and the concrete file shape, using the already-built `user` feature as
the canonical example.

**Base skills (read as needed, in this order):**

1. [`reactjs-menu-config`](../reactjs-menu-config/SKILL.md) — menu entry shape, ID uniqueness, `data`/`system` grouping
2. [`reactjs-architecture`](../reactjs-architecture/SKILL.md) — file placement rules
3. [`reactjs-service`](../reactjs-service/SKILL.md) — `createResourceService` CRUD factory
4. [`reactjs-features`](../reactjs-features/SKILL.md) — feature folder scaffold
5. [`reactjs-data-display`](../reactjs-data-display/SKILL.md) — `DataDisplay` / `DataTable` composition
6. [`reactjs-design-system`](../reactjs-design-system/SKILL.md) — token resolution
7. [`reactjs-anti-slop`](../reactjs-anti-slop/SKILL.md) — pre-emit critique before calling it done

**Canonical example in this repo** (copy this shape for every new resource):

```
src/config/menu/administrator.menu.ts   ← qeuln (parent) + one entry per resource
src/routes/admin.routes.tsx             ← single route group, lazy-loaded children
src/components/layouts/
├── AdministratorLayout.tsx             ← header + AdministratorSidebar + <Outlet/>
└── AdministratorSidebar.tsx            ← renders ADMINISTRATOR_MENU, grouped Data/System
src/services/user.service.ts            ← createResourceService<TUser, ICreate, IUpdate>
src/features/administrator/user/
├── types/user.types.ts                 ← TUser
├── constants/user-filter.constants.ts  ← dropdown option lists, badge variant maps
├── utils/avatar-color.ts               ← domain-only helpers (not global)
├── hooks/useUserFilters.ts             ← search/filter/sort state → memoized params
├── config/user-table.config.tsx        ← ColumnDef<TUser>[] factory (JSX cells → .tsx)
├── components/
│   ├── UserListView.tsx                ← composition root: filter bar + DataDisplay
│   ├── UserFilterBar.tsx
│   ├── UserAvatarCell.tsx
│   └── UserStatusBadge.tsx
└── index.ts
src/pages/administrator/user/UserPage.tsx  ← <UserListView /> only, nothing else
```

Every other admin resource (`role`, `group`, `permission`, `workspace`, `topic`,
`topic-comparison`, `indicator`, `sc-account`, `user-activity`) follows the identical
shape, just without the extra filter dropdowns/avatar cell that only `user` needs —
see `src/features/administrator/role/` for the minimal variant (search box + Add button
only, no `constants/` or `utils/` needed until a resource actually requires them).

---

## Route & Access Contract (current state — read before touching routing)

- **One route group, one file:** `src/routes/admin.routes.tsx` exports `adminRoutes`
  (`RouteObject[]`) with a single top-level entry `path: 'administrator'`,
  `element: <AdministratorLayout />`, and one lazy child route per resource.
- **Registration:** `adminRoutes` is spread into `main.routes.tsx`'s `AppLayout` children
  array (`...adminRoutes` alongside the other ~100 app routes) — **never** also spread it
  into `routes/index.tsx`'s top-level `createBrowserRouter([...])` array. Doing both
  registers `path: 'administrator'` twice; the nested one always wins and the top-level
  one becomes dead code. `routes/index.tsx` only ever does
  `createBrowserRouter([...mainRoutes])`.
- **No route guard is currently applied.** `admin.routes.tsx` does **not** wrap
  `AdministratorLayout` in `RoleGuard` — this was an explicit project decision, not an
  oversight. `/administrator/*` is reachable by any authenticated-shell session today.
  If access control is reintroduced later, wire it through
  [`reactjs-auth-guard`](../reactjs-auth-guard/SKILL.md) or
  [`erp-rbac-privileges`](../erp-rbac-privileges/SKILL.md) — do **not**
  hand-roll a role check inline in `admin.routes.tsx` or inside a page component.
- **Shell nesting:** `/administrator/*` renders inside the same `AppLayout` as every
  other page (main `AppSidebar` stays visible, collapsed or not) — `AppLayout.tsx`
  special-cases `isAdminPath` to hide only `AppHeader`, not the sidebar. `Administrator`
  is not a standalone shell; don't give it its own `<html>`-level layout.

---

## Workflow — Adding One New Admin Resource

1. **Menu entry** — open `reactjs-menu-config/SKILL.md`, check the ID Quick Reference
   table for a reserved ID under "ADMINISTRATOR_MENU — Children of `qeuln`" (most
   resources migrated from the legacy Fusion admin panel already have one reserved).
   Add the entry to `ADMINISTRATOR_MENU` in `administrator.menu.ts` with
   `idParent: 'qeuln'` and `group: 'data'` or `group: 'system'` — see grouping rule below.
2. **Service** — add the endpoint to `API_ENDPOINTS` in `api-endpoints.ts`
   (`{RESOURCE}: { BASE: '${SUFFIX_BASE}/{resource-plural}' }`), then create
   `src/services/{resource}.service.ts` exporting `{resource}Service` via
   `createResourceService<T{Resource}, I{Resource}CreatePayload, I{Resource}UpdatePayload>`.
3. **Feature folder** — scaffold `src/features/administrator/{resource}/` per
   `reactjs-features`: `types/`, `config/{resource}-table.config.tsx` (a
   `ColumnDef<T>[]` factory — use `.tsx` here, not `.ts`, the moment a cell renders JSX),
   `components/{Resource}ListView.tsx`, `index.ts`. Add `constants/`, `utils/`, `hooks/`
   only when the resource actually needs filter dropdowns, formatting helpers, or
   cross-field derived state (don't pre-create empty folders — see `role/` vs `user/`
   for the minimal-vs-full split).
4. **Page** — `src/pages/administrator/{resource}/{Resource}Page.tsx`: one line,
   `return <{Resource}ListView />`. Nothing else lives in this folder.
5. **Route** — add the lazy import + child route entry to `admin.routes.tsx`, following
   the existing alphabetical-by-domain-group ordering (data resources first, then system).
6. **Menu path check** — confirm the `path` in the new menu entry matches the route path
   exactly (`/administrator/{resource}` ↔ `path: '{resource}'` under the `administrator`
   parent route).

Nothing else needs registering — `AdministratorSidebar` renders `ADMINISTRATOR_MENU`
directly, so the new entry appears in the Data/System nav automatically once added.

---

## Menu Grouping Rule (Data vs System)

`ADMINISTRATOR_MENU` entries render under two section headers in `AdministratorSidebar`,
driven purely by each entry's `group` field:

| `group` | Section header | Resources so far |
|---|---|---|
| `data` | "Data" | `topic`, `topic-comparison`, `indicator` |
| `system` | "System" | `user`, `user-activity`, `role`, `group`, `permission`, `workspace`, `sc-account` |

Rule of thumb inherited from the legacy Fusion admin panel: content/knowledge-base
resources (topics, indicators, comparisons) are `data`; access-control and platform
configuration resources (users, roles, groups, permissions, workspaces, connected
accounts) are `system`. When migrating a new resource from Fusion, its legacy folder
(`DataPages/` vs `SystemPages/`) is the fastest way to confirm which group it belongs to.

---

## List Page Composition Pattern

Every `{Resource}ListView.tsx` follows the same shape — a bordered card containing a
toolbar row and a `DataDisplay`:

```tsx
export function {Resource}ListView() {
  const [search, setSearch] = useState('')
  const data = useDataDisplayStore((s) => s.data) as T{Resource}[]

  return (
    <div className="flex flex-col gap-4 rounded-2xl border border-border-primary bg-background-primary p-5">
      {/* toolbar: search input (+ filter dropdowns / switches for richer resources) + Add button */}
      <DataDisplay<T{Resource}>
        endpoint={API_ENDPOINTS.{RESOURCE}.BASE}
        params={{ search, search_by: ['name'] }}
        itemPerPage={15}
        actions={{ edit: true, delete: true }}
        onEdit={() => toast.info('{Resource} form — coming soon')}
      >
        <DataTable columns={{RESOURCE}_COLUMNS} dataRows={data} />
      </DataDisplay>
    </div>
  )
}
```

- `params` must come from `useState`/`useMemo` — never an inline object literal (see
  `reactjs-data-display` § Step 2).
- Until a resource has a real create/edit form (`reactjs-form`), wire `onAdd`/`onEdit` to
  a `sonner` toast (`toast.info('{Resource} form — coming soon')`) instead of a silent
  no-op button — an inert button that looks clickable but does nothing is an anti-slop
  violation (honest copy / no dead affordances).
- Read-only log-style resources (e.g. `user-activity`) skip `actions` and the Add button
  entirely — don't fake CRUD affordances on a resource that is actually append-only.
- Reuse `src/components/common/FilterDropdown.tsx` and
  `src/components/common/SortableTableHeader.tsx` for any resource that needs filter
  dropdowns or clickable sortable columns — both are generic and already built; don't
  re-implement per-feature.
- Reuse `exportRowsToXlsx` from `src/utils/widget-export.ts` for any export button —
  don't write a new export helper per resource.

---

## Design Tokens for Admin List UI (Fusion theme)

| Element | Classes |
|---|---|
| Card wrapper | `rounded-2xl border border-border-primary bg-background-primary p-5` |
| Table header row | `bg-background-secondary text-font-secondary text-body-sm` (see `components/ui/table.tsx`) |
| Active/success status pill | `Badge variant="success"` → `bg-success-light text-success` |
| Inactive/neutral status pill | `Badge variant="neutral"` |
| Avatar fallback background | rotate through `bg-primary-base` / `bg-secondary-base` / `bg-tertiary-base` / `bg-quaternary-base` / `bg-quinary-base` (see `getAvatarColorClass` in `features/administrator/user/utils/avatar-color.ts`) — never hardcode one color for every avatar |
| Sidebar active item | `bg-primary-light font-semibold text-primary-base` |
| Pagination active page | `bg-primary text-font-on-accent`, inactive `border border-border-primary text-font-secondary` |

Never invent a new palette or write raw hex/rgb for any of the above — resolve through
`reactjs-design-system` and the existing `bg-*`/`text-*` token classes only.

---

## Definition of Done

- [ ] Menu entry added to `ADMINISTRATOR_MENU` with correct `group` and a path matching the new route
- [ ] Service created via `createResourceService`, endpoint added to `API_ENDPOINTS`
- [ ] Feature folder scaffolded under `features/administrator/{resource}/` with `index.ts` barrel
- [ ] Page file is a single-line composition (`{Resource}Page.tsx`)
- [ ] Route + lazy import added to `admin.routes.tsx`; **not** duplicated in `routes/index.tsx`
- [ ] `DataDisplay` is the only fetch mechanism on the page; `params` memoized
- [ ] No dead-looking buttons — unimplemented actions show a toast, not silence
- [ ] Ran `reactjs-anti-slop` pre-emit critique on the new list view before handoff
