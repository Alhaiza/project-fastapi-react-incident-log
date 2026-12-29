---
name: fastapi-file-naming
description: "File naming and module structuring rules for Python/FastAPI (PostgreSQL + SQLAlchemy). Load when adding a new feature module, creating new files, or organizing code."
---

# File Naming & Module Structure

---

## New Feature Module Layout

When adding a new feature/module, create all five layers:

```
schemas/
└── <feature>.py          ← <Feature>DTO, Update<Feature>DTO, Find<Feature>DTO(FindDTO)

models/
└── <feature>.py          ← SQLAlchemy ORM table (class <Feature>(Base))

repositories/
└── <feature>.py          ← class <Feature>Repository(BaseSQLRepository), model = <Feature>

service/
└── <feature>.py          ← class <Feature> (business logic, uses session_scope + repo)

router/
└── <feature>.py          ← router = APIRouter(**router_param_builder(tag))
```

---

## Naming Rules Per Layer

### Schema (`schemas/<feature>.py`)

| Class | Pattern | Example |
|-------|---------|---------|
| Create payload | `<Feature>DTO` | `UserDTO` |
| Update payload | `Update<Feature>DTO` | `UpdateUserDTO` |
| Search / filter | `Find<Feature>DTO` | `FindUserDTO` |

### Model (`models/<feature>.py`)

| Element | Pattern | Example |
|---------|---------|---------|
| Class name | `<Feature>` (PascalCase) | `class User(Base)` |
| Table name | `snake_case` plural | `__tablename__ = "users"` |
| Columns | `snake_case` | `group_id`, `created_at` |

### Repository (`repositories/<feature>.py`)

| Element | Pattern | Example |
|---------|---------|---------|
| Class name | `<Feature>Repository` | `class UserRepository(BaseSQLRepository)` |
| Bound model | `model = <Feature>` | `model = User` |

### Service (`service/<feature>.py`)

| Element | Pattern | Example |
|---------|---------|---------|
| Class name | `<Feature>` (PascalCase) | `class User` |
| Method names | `snake_case` verbs | `add`, `update`, `delete`, `get_by_id`, `get_all` |

### Router (`router/<feature>.py`)

| Element | Pattern | Example |
|---------|---------|---------|
| Tag variable | `tag = "<feature>"` | `tag = "user"` (derived from filename) |
| Exported variable | `router` (always this name) | `router = APIRouter(...)` |

---

## File Naming Convention

| Layer | Convention | Example |
|-------|-----------|---------|
| Schema | `snake_case.py` | `user_group.py` |
| Model | `snake_case.py` | `user_group.py` |
| Repository | `snake_case.py` | `user_group.py` |
| Service | `snake_case.py` | `user_group.py` |
| Router | `snake_case.py` | `user_group.py` |

Multi-word features use `snake_case` — never `kebab-case` or `camelCase` for Python file names.

---

## Case Conventions (API vs DB)

The boilerplate keeps two case conventions in sync through the repository layer:

| Layer | Case | Example |
|-------|------|---------|
| DB table / column | `snake_case` | `group_id`, `created_at`, `is_active` |
| API request / response field | `camelCase` | `groupId`, `createdAt`, `isActive` |

- **Never** name a DB column `camelCase` — it forces SQL quoting and breaks the Postgres convention.
- **Never** expose `snake_case` to API consumers.
- The `camelCase ↔ snake_case` mapping is **done in the repository layer only** (`repositories/base.py`), never in `service/` or `router/`.
- Primary keys are **UUID v7** (`id`), generated via `util/uuid.py` — never `_id`/MD5. Document-oriented fields use **JSONB**.

---

## Registering a New Router

After creating `router/<feature>.py`, add it to `ROUTER_MODULES` in `api.py`:

```python
ROUTER_MODULES = {
    "auth": "auth",
    "user": "user",
    "feature": "feature",    # ← new module
}
```

The table itself is created by an Alembic migration — there are no `MONGO_COLLECTION_*` env keys to add. Run `alembic revision` + `alembic upgrade head` after adding a new model.

---

## Forbidden Patterns

| Pattern | Reason |
|---------|--------|
| `router/ProductManager.py` (PascalCase filename) | Python files must be `snake_case` |
| Creating a router without registering it in `api.py` | The module will never load |
| Putting multiple unrelated features in one schema file | One feature per file — keeps scope clear |
| Naming the exported router anything other than `router` | `api.py` relies on the `router` variable name |
| Using `dto/` instead of `schemas/` | The `dto/` folder was renamed to `schemas/` during the Postgres migration |
| Inheriting `BaseMongoRepository` in a service | Services use `session_scope()` + repositories now |

---

> Detailed rules, forbidden-pattern matrix, naming conventions per layer, and router registration: [references/file-naming-rules.md](references/file-naming-rules.md)
