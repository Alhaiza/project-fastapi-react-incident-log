# Backend (FastAPI) — Running `api.py`

This template runs a FastAPI service. The application entry point is `api.py`.

## Requirements

- Python 3.10+
- Access to the backing services referenced in `.env` (PostgreSQL/Redis/Elasticsearch/Kafka, etc.) if you use endpoints that depend on them

## 1) Setup (virtualenv)

Run the commands from this folder so `.env` is found and loaded correctly.

```bash
cd apps/backend   # the folder this template was scaffolded into

python3.10 -m venv .venv
source .venv/bin/activate

pip install -U pip wheel
```

## 2) Install dependencies

This template ship with a `requirements.txt`. Install dependencies for your project/environment.


```bash
pip install -r requirements.txt
```

## 3) Environment configuration (`.env`)

- Copy `.env.example` to `.env` and fill in the values.
- `config/base.py` loads `.env` from the current working directory.
- **Every key in the env file must be prefixed with `BE_`** (`BE_DATABASE_URL`, `BE_JWT_SECRET`, …). Keys without the prefix are ignored with a warning at startup.
- The prefix lives only in the env file. `BaseSetting` fields and app code stay unprefixed — `BE_DATABASE_URL` in `.env` is read as `settings.DATABASE_URL`.

Recommended workflow:

1. Keep the env file named `.env`.
2. Run the server from this folder (see the next section).

Note:

- Avoid running `source .env` in your shell when values contain special characters like `$` (shell expansion can change the value). Let the app load `.env`.

## 4) Run the API

Important: run using `python api.py ...`. Do **not** run `uvicorn api:app ...`.

`api.py` parses CLI arguments at import time, so using the `uvicorn` CLI often fails with “unrecognized arguments”.

### Development (auto-reload)

With the default `--worker=1`, `api.py` enables `reload=True`.

```bash
python api.py --port 8020
```

Open:

- Swagger UI: http://localhost:8020/docs
- OpenAPI JSON: http://localhost:8020/openapi.json

### Multi-worker

If `--worker > 1`, `api.py` automatically disables reload.

```bash
python api.py --port 8020 --worker 4
```

## 5) CLI options

| Option | Default | Description |
|--------|---------|-------------|
| `-p`, `--port` | `8020` | HTTP port |
| `-worker`, `--worker` | `1` | Uvicorn worker count (reload auto-off when `> 1`) |
| `--routers` | `None` | Include specific routers (comma-separated) |
| `-uenv`, `--update_env` | `None` | Override env values: `"BE_KEY=VAL BE_KEY2=VAL2"` (the `BE_` prefix is optional here) |
| `-fenv`, `--file_env` | `.env` | Env file argument (simplest: keep using `.env`) |

### Available routers

`api.py` can include these routers:

- `auth`
- `group`
- `permission`
- `user`

Run only a subset:

```bash
python api.py --routers auth,user --port 8020
```

You can also set `BE_ENABLED_ROUTERS` in `.env` (comma-separated). If empty, all routers are enabled.

## 6) Monitoring endpoint

- Threadpool stats: http://localhost:8020/monitoring/threadpool

## 7) Database migrations (Alembic)

The Postgres schema is managed with Alembic. Migrations live in `migrations/versions/` (configured by `script_location` in `alembic.ini`).

```bash
# Apply pending migrations
alembic upgrade head

# Generate a new migration after changing models/
alembic revision --autogenerate -m "describe change"

# Preview the SQL Alembic would run (no live connection)
alembic upgrade head --sql

# Roll back one revision (only if safe)
alembic downgrade -1
```

Notes:

- The connection URL is read from `BE_DATABASE_URL` (fallback `DATABASE_URL`) — see `migrations/env.py`.
- Run migrations as a one-shot Job / init step **before** the server starts, never inside app startup. See the `fastapi-alembic-migration` skill for the production-safe pattern (advisory lock, per-revision transactions, timeouts).

## Troubleshooting

- `ValidationError`: usually means required env vars are missing/invalid. Check `.env` and make sure required keys are filled **and prefixed with `BE_`** (a missing prefix reads as a missing key).
- `ModuleNotFoundError`: install the missing Python package.
- `.env` not applied: ensure you ran `cd` into this template's folder before running `python api.py ...`.
- `Address already in use`: change `--port` or stop the process using that port.

