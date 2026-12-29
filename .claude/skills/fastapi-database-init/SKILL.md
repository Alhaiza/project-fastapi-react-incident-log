---
name: fastapi-database-init
description: "Teach agents how to replicate the PostgreSQL/SQLAlchemy connection pattern (util/database.py + models/ + repositories/ + config/base.py) for other database types: Elasticsearch, MongoDB, MySQL, etc. Use when the user asks to add a new database type to a be-fastapi FastAPI project."
---

# database-init — Add a New Database Type (be-fastapi)

## Use this skill when

- User asks to add Elasticsearch, MongoDB, MySQL, or any non-PostgreSQL database to a be-fastapi project
- User wants to connect to an additional database alongside PostgreSQL
- User asks "how do I connect to Mongo/Elastic/etc. in this boilerplate?"
- Scaffolding a new database client that follows the boilerplate's engine + repository pattern

## Patterns (do this)

| Pattern | Example (Elasticsearch) |
| --- | --- |
| Singleton connection in `util/<db>.py` | `class ElasticService` with `__new__` + `instance = None` |
| Env vars in `config/base.py` with types | `<DB>_URI: str`, `<DB>_NAME: str` |
| Env vars mirrored in `.env` with `BE_` prefix | `BE_ELASTIC_URI="https://..."` |
| Base repository in `repositories/` | `class BaseElasticRepository` |
| Factory method in `Services` class | `@staticmethod def elastic()` |
| Access connection via `settings.<DB>_*` | `settings.ELASTIC_URI` |

## Anti-patterns (don't do this)

| Anti-pattern | Use instead |
| --- | --- |
| Ad-hoc client creation in service/route | singleton via `Services.<db>()` |
| Hardcoded connection string | `settings.<DB>_URI` from `.env` |
| New env var without `config/base.py` entry | always add typed field in `BaseSetting` |
| New env var without `.env` entry | always mirror both files |
| Skipping the `Services` factory method | every DB gets a `@staticmethod` in `Services` |
| Mixing sync/async inconsistently | pick one pattern: sync singleton or async pool |
| Creating DB client in `__init__` of repo | delegate to `Services.<db>()` factory |

---

## Overview

The be-fastapi boilerplate's **primary** database is PostgreSQL via SQLAlchemy.
This skill teaches how to add a *second* database type (Elasticsearch, MongoDB,
MySQL, ClickHouse, Neo4j, …) using the same three-file pattern that the primary
connection follows:

```
config/base.py       ← env vars (connection string, db/index name)
util/<db>.py         ← singleton client wrapper
repositories/<db>.py ← base repository (+ optional Services factory method)
```

The primary PostgreSQL connection already exists in `util/database.py`
(engine + `SessionLocal` + `session_scope`). This skill is for *additional*
databases, not for changing the primary.

---

## Step 1: Add Env Vars to `config/base.py`

```python
# config/base.py — inside class BaseSetting(BaseSettings):

# Primary PostgreSQL (existing — for reference)
DATABASE_URL: Optional[str]

# Elasticsearch (new)
ELASTIC_URI: str
ELASTIC_INDEX: str
```

### Env var naming convention

| Database | URI/Connection | DB/Index Name | Additional Vars |
|----------|---------------|---------------|-----------------|
| PostgreSQL (primary) | `DATABASE_URL` | — | — |
| Elasticsearch | `ELASTIC_URI: str` | `ELASTIC_INDEX: str` | `ELASTIC_USER`, `ELASTIC_PASS` |
| MongoDB | `MONGO_URI: str` | `MONGO_DB: str` | `MONGO_COLLECTION_*` |
| MySQL | `MYSQL_URI: str` | `MYSQL_DB: str` | — |
| Redis | `REDIS_HOST`, `REDIS_PORT`, `REDIS_PASSWORD` | `REDIS_DB: int` | — |

Rule of thumb:
- If the library accepts a single URI → one `{DB}_URI: str` field
- If it needs host/port/user/pass → separate fields
- Always add a database/index name field: `{DB}_NAME`, `{DB}_DB`, or `{DB}_INDEX`

### Mirror in `.env` (prefix each key with `BE_`):

```env
BE_ELASTIC_URI="https://user:pass@es-host:9200"
BE_ELASTIC_INDEX="logs"
```

---

## Step 2: Create Singleton Client in `util/<db>.py`

Follow the same lazy-singleton shape used by the primary engine:

```python
# util/elastic.py
from config.base import settings
from elasticsearch import Elasticsearch


class ElasticService:

    instance = None

    def __new__(cls, *args, **kwargs):
        if cls.instance is None:
            cls.instance = Elasticsearch(
                getattr(settings, "ELASTIC_URI", None),
                basic_auth=(
                    getattr(settings, "ELASTIC_USER", None),
                    getattr(settings, "ELASTIC_PASS", None),
                ),
            )
        return cls.instance
```

For an async-only driver, use an explicit `init()` factory returning a pool
instead of `__new__`, and document it in the repository layer.

---

## Step 3: Add Base Repository + Factory Method

```python
# repositories/elastic.py
from config.base import settings
from service import Services


class BaseElasticRepository:
    def __init__(self):
        self.elastic = Services.elastic()

    def get_index(self, index_name: str = ""):
        return index_name or settings.ELASTIC_INDEX

    def search(self, index: str, query: dict):
        return self.elastic.search(index=index, body=query)

    def index_document(self, index: str, doc: dict, doc_id: str = None):
        return self.elastic.index(index=index, id=doc_id, body=doc)
```

Add the factory method to the `Services` class (in `service/__init__.py`):

```python
from util.elastic import ElasticService

class Services:
    @staticmethod
    def elastic():
        return ElasticService()
```

Only create a base repository if 2+ services will reuse it — for a one-off,
the service can hold the singleton directly.

---

## Step 4: Use in a Service Class

```python
# service/report.py
from repositories.elastic import BaseElasticRepository
from config.base import settings
from loguru import logger


class Report(BaseElasticRepository):
    def __init__(self):
        super().__init__()
        self.index = self.get_index(settings.ELASTIC_INDEX)

    def search_logs(self, query: dict):
        logger.info(f"Searching index {self.index}")
        return self.search(self.index, query)
```

---

## Decision Tree: Which Pattern to Use?

```
New database type requested?
├─ Relational (MySQL / a second PostgreSQL)
│   → util/<db>.py: engine + session (mirror util/database.py)
│   → repositories/<db>.py: BaseSQLRepository-style CRUD
│
├─ Elasticsearch / OpenSearch (REST-ish client, index-based)
│   → util/<db>.py: singleton Elasticsearch() client
│   → repositories/<db>.py: search(), index_document(), get_index()
│
├─ MongoDB / document DB (single URI, collection-based)
│   → util/<db>.py: singleton client
│   → repositories/<db>.py: find_one(), find(), upsert(), delete()
│
├─ Redis-like (already exists — just add a new DB number)
│   → Use existing util/redis.py — pass db number via env var
│
└─ Graph / Vector / other
    → Follow the same pattern:
      config/base.py → util/<db>.py → repositories/<db>.py
```

---

## Full Checklist: Adding a New Database Type

1. Determine the env var names (follow `{DB}_{PURPOSE}` convention).
2. Add typed fields to `config/base.py` in `BaseSetting`.
3. Add entries to `.env` / `.env.example` (keys prefixed with `BE_`).
4. Create `util/<db>.py` — singleton class `<Db>Service`.
5. Add import in `service/__init__.py` + a `@staticmethod` on `Services`.
6. (If applicable) Create `repositories/<db>.py` base repository.
7. (If applicable) Add dependency to `requirements.txt` (check `fastapi-dependency-constraints` first).
8. Verify: `grep <DB>_URI config/base.py` and `grep BE_<DB>_URI .env` both return results.

---

## Reference: Existing PostgreSQL Pattern (source of truth)

| File | What to replicate |
|------|-------------------|
| `util/database.py` | lazy engine build + `session_scope()` |
| `config/base.py` → `BaseSetting` | typed fields (`DATABASE_URL: Optional[str]`) |
| `.env` / `.env.example` | `BE_DATABASE_URL` key |
| `repositories/base.py` → `BaseSQLRepository` | session + generic CRUD + camelCase mapping |
| `models/*` | SQLAlchemy 2.0 ORM definitions |
| `service/__init__.py` → `Services` | `@staticmethod` returning each singleton |
