---
name: fastapi-config
description: "be-fastapi settings, environment variables, app startup, router enablement, and middleware. Use when adding env vars, changing startup behavior, enabling/disabling routers, or creating new middleware."
---

# config — Configuration & Middleware (be-fastapi)

## Use this skill when

- Adding or modifying environment variables (`config/base.py` + `.env`)
- Changing application startup or `api.py` arguments
- Enabling/disabling routers or endpoints (`ENABLED_ROUTERS`, `--routers`)
- Creating new middleware (rate limiter, decryption, logging)
- Understanding AES encryption settings (`ENC_ACTIVE`)

## Patterns (do this)

| Pattern | Example |
| --- | --- |
| Read config via `settings` | `from config.base import settings; settings.DATABASE_URL` |
| Add env var with type + default | `FEATURE_X_ENABLED: bool = Field(default=False)` in `BaseSetting` |
| Prefix every key in `.env` with `BE_` | `.env` has `BE_FEATURE_X_ENABLED=false`; the field stays `FEATURE_X_ENABLED` |
| Mirror new env var in `.env` + `.env.example` | Add with default or example value, prefixed |
| Run server via `python api.py` | Never `uvicorn` CLI — argparse fires at import |
| Override env at runtime | `python api.py --update_env "JWT_ACTIVE=False"` |
| Load alternate env file | `python api.py --file_env .env.staging` |
| Subset routers | `python api.py --routers auth,user[get-all:get-one]` |
| Add middleware in `api.py` | `app.add_middleware(RateLimitMiddleware)` |
| Custom middleware extends `BaseHTTPMiddleware` | Implement `async def dispatch(self, request, call_next)` |
| AES encryption toggle | `settings.ENC_ACTIVE` — controlled via env |

## Anti-patterns (don't do this)

| Anti-pattern | Use instead |
| --- | --- |
| `os.getenv("VAR")` in app code | `settings.VAR` |
| Hardcoded secrets, URIs, or feature flags | `settings.*` from env |
| `uvicorn api:app --reload` | `python api.py` |
| `if True:` toggles | `settings.<FLAG>` |
| `settings.JWT_ACTIVE` check inside endpoints | Handled by `router_param_builder` |
| New env var without `.env` entry | Always document |
| Unprefixed key in `.env` (`DATABASE_URL=...`) | `BE_DATABASE_URL=...` — unprefixed keys are ignored at startup |
| `BE_` prefix on the `BaseSetting` field name | Field stays unprefixed; `env_prefix` adds `BE_` |
| Installing deps globally (no venv) | Isolated `venv/` |
| New env var without type annotation | Pydantic needs typed fields for validation |

---

## Overview

Configuration uses Pydantic v1 `BaseSettings` in `config/base.py`. The `Setting` singleton loads from `.env` and CLI args. The `api.py` entrypoint handles middleware setup, router registration, and uvicorn startup.

### `BE_` env prefix

`BaseSetting.Config.env_prefix = "BE_"` (via the `ENV_PREFIX` constant in `config/base.py`). This means:

- **Env file keys are prefixed**: `BE_DATABASE_URL`, `BE_JWT_SECRET`, `BE_REDIS_HOST`, …
- **Field names and app code are not**: the field is `DATABASE_URL`, read as `settings.DATABASE_URL`.
- Keys in `.env` without the prefix are skipped by the `Setting` loader and logged as a warning — they will not populate a field.
- `--update_env` accepts either form (`"BE_JWT_ACTIVE=False"` or `"JWT_ACTIVE=False"`); the prefix is stripped before matching.

Tables below list **field names**. Prepend `BE_` when writing them into `.env` / `.env.example`.

## Key Files and Components

- **`config/base.py`**: `BaseSetting` (Pydantic v1) + `Setting` singleton. All env vars defined here with types and defaults.
- **`api.py`**: FastAPI app creation, `ROUTER_MODULES` dict, middleware (CORS, SessionMiddleware, DecryptPayload, RateLimitMiddleware), argparse CLI, uvicorn runner.
- **`.env`**: Environment variables for local development.
- **`middleware/rate_limiter.py`**: Redis-backed rate limiting (`RATE_LIMIT`, `RATE_LIMIT_WINDOW`).
- **`router/middleware.py`**: `DecryptPayload` — AES decryption middleware for `ENC_ACTIVE` mode.

## BaseSetting Structure

Key settings groups:

| Group | Example Fields |
|-------|---------------|
| PostgreSQL | `DATABASE_URL` |
| Redis | `REDIS_HOST`, `REDIS_PORT`, `REDIS_PASSWORD`, `REDIS_DB` |
| JWT | `JWT_SECRET`, `JWT_ALGORITH`, `JWT_EXPIRED`, `JWT_REFRESH`, `JWT_ACTIVE` |
| Encryption | `ENC_ACTIVE`, `ENC_SECRET`, `ENC_SECRET_PERMISSION` |
| Rate Limiting | `RATE_LIMIT`, `RATE_LIMIT_WINDOW`, `ACCOUNT_LOCK_TIME`, `ACCOUNT_FAIL_LIMIT` |
| Router Control | `ENABLED_ROUTERS` |
| SMTP | `SMTP_EMAIL`, `SMTP_PASSWORD`, `SMTP_HOST`, `SMTP_PORT` |

## Application Startup (`api.py`)

### CLI Arguments

| Arg | Default | Purpose |
|-----|---------|---------|
| `-p` / `--port` | `8020` | Server port |
| `-worker` / `--worker` | `1` | Uvicorn worker count |
| `-routers` / `--routers` | `None` | Enable specific routers (supports endpoint filtering) |
| `-uenv` / `--update_env` | `None` | Override env vars at runtime |
| `-fenv` / `--file_env` | `.env` | Alternate env file path |

### Router Registration

Routers are registered via `ROUTER_MODULES` dict in `api.py`:

```python
ROUTER_MODULES = {
    "auth": "auth",
    "user": "user",
    "group": "group",
    "permission": "permission",
}

for router_name, module_name in ROUTER_MODULES.items():
    if (not args.routers or router_name in args.routers) and router_name in enable_routers:
        module = __import__(f"router.{module_name}", fromlist=["router"])
        app.include_router(module.router)
```

### Middleware Stack (order matters)

1. `DecryptPayload` — AES request decryption when `ENC_ACTIVE=True`
2. `SessionMiddleware` — session cookie support
3. `CORSMiddleware` — cross-origin support
4. `RateLimitMiddleware` — Redis-backed rate limiting

## AES Encryption (`ENC_ACTIVE`)

When `settings.ENC_ACTIVE == True`:
- **Request**: POST/PUT/PATCH bodies must be `{ "hashedPayload": "<base64 AES ECB>" }`. `DecryptPayload` middleware decrypts before FastAPI parsing.
- **Response**: `BaseResponse.model_dump()` and `BaseResponseFailed.dict()` automatically encrypt the full response payload.
- Uses `pycryptodome` (AES MODE_ECB) with `settings.ENC_SECRET`.

## Adding a New Environment Variable

1. Add to `.env` **and** `.env.example` as `BE_<VAR>` with a default or example value.
2. Add to `config/base.py` as a typed field named `<VAR>` (no `BE_`) in `BaseSetting` (use `Field(default=...)` for optional fields).
3. Access via `settings.VAR` — never `os.getenv("VAR")`.

## Checklist: Adding New Middleware

1. Create `middleware/<name>.py` — class extending `BaseHTTPMiddleware`.
2. Implement `async def dispatch(self, request, call_next)`.
3. Import and `app.add_middleware(...)` in `api.py`.
4. Add config fields to `config/base.py` if needed.

---

> Detailed rules, full forbidden-pattern matrix, deployment flags, execution rules, virtual environment, dependency constraints, and settings source of truth: [references/config-rules.md](references/config-rules.md)
