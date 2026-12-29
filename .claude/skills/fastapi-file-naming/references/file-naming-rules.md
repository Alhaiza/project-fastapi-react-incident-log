# File Naming Rules

The absolute baseline rules for file and module naming in the be-fastapi boilerplate.

---

## 5. Naming Conventions (Mandatory)

### Files & Modules

Follow existing template conventions within the backend. Do not introduce new naming styles.

### Feature Layout (Mandatory)

When adding a new module, use the established layout:

```
schemas/
└── <feature>.py          ← <Feature>DTO, Update<Feature>DTO, Find<Feature>DTO(FindDTO)

models/
└── <feature>.py          ← SQLAlchemy ORM table

repositories/
└── <feature>.py          ← class <Feature>Repository(BaseSQLRepository)

service/
└── <feature>.py          ← class <Feature> (business logic)

router/
└── <feature>.py          ← router = APIRouter(**router_param_builder(tag))
```

### Schema Naming

| Class | Pattern | Example |
|-------|---------|---------|
| Create payload | `<Feature>DTO` | `UserDTO` |
| Update payload | `Update<Feature>DTO` | `UpdateUserDTO` |
| Search / filter | `Find<Feature>DTO` | `FindUserDTO` |

### Model Naming

| Element | Pattern | Example |
|---------|---------|---------|
| Class name | `<Feature>` (PascalCase) | `class User(Base)` |
| Table name | `snake_case` plural | `__tablename__ = "users"` |
| Columns | `snake_case` | `group_id`, `created_at` |

### Repository Naming

| Element | Pattern | Example |
|---------|---------|---------|
| Class name | `<Feature>Repository` | `class UserRepository(BaseSQLRepository)` |
| Bound model | `model = <Feature>` | `model = User` |

### Service Naming

| Element | Pattern | Example |
|---------|---------|---------|
| Class name | `<Feature>` (PascalCase) | `class User` |
| Method names | `snake_case` verbs | `add`, `update`, `delete`, `get_by_id`, `get_all` |

### Router Naming

| Element | Pattern | Example |
|---------|---------|---------|
| Tag variable | `tag = "<feature>"` | `tag = "user"` (derived from filename) |
| Exported variable | `router` (always this name) | `router = APIRouter(...)` |

### Router Registration

After creating `router/<feature>.py`, add it to `ROUTER_MODULES` in `api.py`:

```python
ROUTER_MODULES = {
    "auth": "auth",
    "user": "user",
    "feature": "feature",    # ← new module
}
```

Tables are created via Alembic migrations — no `MONGO_COLLECTION_*` env keys exist in the Postgres architecture.

---

## Forbidden Patterns

| Pattern | Reason |
|---------|--------|
| `router/ProductManager.py` (PascalCase filename) | Python files must be `snake_case` |
| Creating a router without registering it in `api.py` | The module will never load |
| Putting multiple unrelated features in one schema file | One feature per file — keeps scope clear |
| Naming the exported router anything other than `router` | `api.py` relies on the `router` variable name |
| Multi-word files in `kebab-case` or `camelCase` | Python files must be `snake_case` |
| Using `dto/` instead of `schemas/` | Folder renamed during the Postgres migration |
| `class <Feature>(BaseMongoRepository)` | Services use repositories now |
