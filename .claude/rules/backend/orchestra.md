# Orchestra — Rules › backend

> Read this file FIRST before opening any backend rule file.
> Discover the installed `{ttype}` folder, then load only what the task needs.

## Discover Installed Template

List subfolders in `.claude/rules/backend/` **and** `.claude/skills/backend/` to find the active template type:

| Template | Folder | Has `rules/`? | Populated by |
|----------|--------|---------------|--------------|
| Python FastAPI (Supabase) | `python/` | ✅ | `python .ai init --template=be-python` |
| Python FastAPI (PostgreSQL + SQLAlchemy) | `fastapi/` | ❌ skills only | `python .ai init --template=be-fastapi` |
| Python FastAPI (MongoDB, legacy baseline) | `fastapi-mongo/` | ❌ skills only | `python .ai init --template=be-fastapi-mongo` |
| Rust Axum | `rust/` | ✅ | `python .ai init --template=be-rust` |

Once the folder exists, open its orchestra first:
- `python/` → [`python/orchestra.md`](python/orchestra.md)
- `rust/` → [`rust/orchestra.md`](rust/orchestra.md)
- `fastapi/` → `.claude/skills/backend/fastapi/orchestra.md` (brain ships no `rules/`, so the skills orchestra is the entry point)
- `fastapi-mongo/` → `.claude/skills/backend/fastapi-mongo/orchestra.md` (same — skills only)

> `fastapi/` and `fastapi-mongo/` teach different data layers (SQLAlchemy repositories vs pymongo collections). Never mix skills from both in one project — load only the one matching the installed boilerplate.

> If no subfolder exists (only `.gitkeep`), fall back to global rules — no backend-specific rules are loaded.
