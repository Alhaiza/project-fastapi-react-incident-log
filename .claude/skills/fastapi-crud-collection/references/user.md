# Reference — `user`

Heaviest deviation from the base pattern — `user` is an identity/auth resource, not a plain CRUD
resource. Read this before copying `user` as a scaffolding template: most of what makes it different
is auth-specific and belongs with `fastapi-auth`, not this skill. Use `topic`/`role` as the copy
source for a new resource; consult `user` only for the specific techniques below when a new resource
genuinely needs them (secrets, uniqueness constraints, companion tables, presence tracking).

## Files

```
apps/backend/schemas/user.py
apps/backend/models/user.py
apps/backend/repositories/user.py
apps/backend/service/user.py
apps/backend/router/user.py
```

Frontend: `apps/web/src/services/user.service.ts`, `apps/web/src/services/user-activity.service.ts`,
`apps/web/src/features/administrator/user/` (`components/` — UserListView, UserFormDialog,
UserFilterBar; `services/directory.service.ts`; `hooks/useUserFilters.ts`,
`useUserFilterOptions.ts`; `types/user.types.ts`), `apps/web/src/pages/administrator/user/*Page.tsx`.

## Deviations from base pattern

1. **`legacy_id` derived from `email-phone`, not the full payload:**
   ```python
   legacy_id = get_md5(f"{dto.email}-{dto.phone}")
   ```
   (topic/role hash the entire dict — user hashes only the identity-defining fields so the same
   person can't be re-added with different profile data.)

2. **Two tables in one module**: `users` and `user_status` (companion presence/status table), both
   declared in `models/user.py` (`User`, `UserStatus`) with two repositories
   (`UserRepository`, `UserStatusRepository`). A resource needing a companion "status"/"presence"
   table alongside its main record follows this shape, not a single-table one — closer to
   `fastapi-data-management` territory if the joins get more complex than this.

3. **Password handling** — never returned in plaintext:
   - `get_by_id`: `data["password"] = "##########"` (masked), `data["email"] = censor_email(...)`.
   - create: `data["password"] = encrypt(data["password"])`; update: password/email are dropped from
     the write payload entirely — updates to credentials go through the dedicated
     `reset_password(dto: ResetPasswordDTO)` method instead of the generic update path.
   - Use `util/helper.py::encrypt`/`censor_email` — do not hand-roll hashing here; for login/session
     concerns (bcrypt, JWT) see `fastapi-auth`, not this skill.

4. **Uniqueness enforcement before create/update** (email/username/phone must be unique across the
   table, not just per-id). `UserRepository` exposes `find_by_identity(...)` and
   `find_conflicting(...)`; the service raises on conflict:
   ```python
   if repo.find_conflicting(email, username, phone, exclude_id=user_id):
       raise Exception("Email, Username or Phone already exists!")
   ```
   Plus a standalone `check_unique(check_field, value)` method the frontend calls for live
   validation before submit. A resource with any unique-besides-id field should add this pattern
   rather than relying solely on the deterministic-`legacy_id` collision the base pattern uses.

5. **`get_all` combines the generic filter with a manual clause** — `online` is declared on the
   `FindDTO` subclass but deliberately excluded from the automatic filter pass
   (`additional_ignore="online"`) and handled by hand because it isn't a stored column, it's derived
   from a companion-table join (presence within the last 5 minutes). This is the pattern to follow
   whenever a filter field is computed/joined rather than a literal column — declare it, pass it in
   `additional_ignore`, apply it manually after `build_filter` runs.

6. **Extra endpoints beyond the standard five**: `/reset-password`, `/check-unique`,
   `/update-profile` (self-service variant of `/update`), plus a parallel user-status
   add/get pair. Each still follows the same try/except → `BaseResponse`/`HTTPException` envelope
   skeleton as the standard five.

## Registration

```
models/__init__.py   → from models.user import User, UserStatus
api.py               → ROUTER_MODULES["user"] = "user"
alembic              → revision --autogenerate + upgrade head ("users", "user_status" tables)
```
