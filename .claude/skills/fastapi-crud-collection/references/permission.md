# Reference — `permission`

Deviates from the baseline in two ways: it has no `FindPermissionDTO` (uses the bare `FindDTO`), and
it adds an `/update-partial` endpoint for merge-updating a nested JSONB array field (`privileges`)
instead of overwriting it.

## Files

```
apps/backend/schemas/permission.py
apps/backend/models/permission.py
apps/backend/repositories/permission.py
apps/backend/service/permission.py
apps/backend/router/permission.py
```

Frontend: `apps/web/src/services/permission.service.ts`,
`apps/web/src/features/administrator/permission/` (`PermissionListView.tsx`,
`PermissionFormDialog.tsx`, `PermissionPrivilegeMatrix.tsx`; `config/permission-table.config.tsx`;
`types/permission.types.ts`), `apps/web/src/pages/administrator/permission/*Page.tsx`.

## Deviations from base pattern

1. **No `FindPermissionDTO`.** `router/permission.py` types `get_all(dto: FindDTO)` directly — no
   resource-specific top-level filter fields were needed, so it skips the subclass entirely. This is
   valid when a resource has no extra filterable fields beyond what `FindDTO` already provides.

2. **`privileges` is a JSONB column**, not a separate table. In `models/permission.py`:
   ```python
   from sqlalchemy.dialects.postgresql import JSONB
   privileges: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
   ```

3. **`update_partial` — merge-by-id into the JSONB array**, used for privilege editing without
   clobbering privileges not present in the request payload:
   ```python
   def update_partial(self, dto: UpdatePermissionDTO):
       with session_scope() as session:
           repo = PermissionRepository(session)
           data = repo.get_by_id(dto.id)
           if not data:
               return f"There is no data with id: {dto.id}"
           dto_dump = dto.model_dump(exclude_defaults=True)
           update_privileges = dto_dump.pop("privileges", None)
           data.update(dto_dump)
           privileges = data.get("privileges")
           if privileges is not None and update_privileges is not None:
               for item in update_privileges:
                   if item.get("id") is None:
                       continue
                   index = next((i for i, d in enumerate(privileges) if d["id"] == item["id"]), None)
                   if index is not None:
                       privileges[index] = item
                   else:
                       privileges.append(item)
               data["privileges"] = privileges
           return repo.upsert(dto.id, data)
   ```
   Router adds a matching `PUT /update-partial` endpoint alongside the standard `PUT /update`.
   Reach for this pattern only when a field is an array-of-objects keyed by `id` and full-array
   overwrite on every update would be lossy (e.g. per-menu privilege matrices).

Everything else (DTO shape, `legacy_id` = md5 hash, `create`/`upsert`, `delete`, five-endpoint
router skeleton) matches the base pattern — copy `topic`/`role`, then layer these deviations on top
only if the new resource actually needs them.

## Registration

```
models/__init__.py   → from models.permission import Permission
api.py               → ROUTER_MODULES["permission"] = "permission"
alembic              → revision --autogenerate + upgrade head ("permissions" table)
```
