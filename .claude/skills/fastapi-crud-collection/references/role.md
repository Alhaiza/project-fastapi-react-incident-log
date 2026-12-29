# Reference — `role`

Second pure baseline implementation — identical shape to [`topic.md`](topic.md), no deviations.

## Files

```
apps/backend/schemas/role.py
apps/backend/models/role.py
apps/backend/repositories/role.py
apps/backend/service/role.py
apps/backend/router/role.py
```

Frontend: `apps/web/src/services/role.service.ts`,
`apps/web/src/features/administrator/role/` (`RoleListView.tsx`;
`config/role-table.config.tsx`; `types/role.types.ts`),
`apps/web/src/pages/administrator/role/*Page.tsx`.

## Shape

- `RoleDTO` fields: `name`, `alias`, `description`, `type`, `rolePosition`, `parentId`,
  `workspaceId`, `organizationId`, `createdBy`, `updatedBy`.
- `FindRoleDTO(FindDTO)` extra fields: `workspaceId`, `organizationId`, `type`, `rolePosition`,
  `parentId` — no `tags`/`multiSearch`, no custom search array fields.
- `models/role.py::Role(TimestampMixin, Base)` — `__tablename__ = "roles"`.
- `repositories/role.py::RoleRepository(BaseSQLRepository)` — `model = Role`.
- `legacy_id` = `get_md5(json.dumps(dto.dict()))`, same `create`/`upsert` flow.
- `get_all` text search fields: `"name,alias,description"`.
- Router: five endpoints, identical envelope skeleton, `FindRoleDTO`-typed `get-all` body.

## Registration

```
models/__init__.py   → from models.role import Role
api.py               → ROUTER_MODULES["role"] = "role"
alembic              → revision --autogenerate + upgrade head ("roles" table)
```

Use `role` (alongside `topic`) as the copy source when scaffolding a new resource that has no
auth/nested-array concerns.
