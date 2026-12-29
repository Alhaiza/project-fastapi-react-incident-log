---
name: fastapi-topic
description: Use when implementing a topic/keyword monitoring service — building per-platform Elasticsearch queries, generating sequential topic codes, cloning topics across dashboards, resolving workspace sharing, bulk importing from Excel, and cross-database syncing to external systems
---

# topic — Topic Monitoring & Keyword Management

## Overview

This skill documents the Topic service pattern — a system for managing monitored keywords/topics across multiple media platforms. Each topic defines per-platform filter configurations that are compiled into Elasticsearch `query_string` queries. Topics support workspace sharing, dashboard cloning, sequential code generation, bulk Excel import, and cross-database synchronization.

**Core principle:** A topic is a named collection of filters grouped by platform (Twitter, Facebook, news/online, etc.). Each platform's filters are compiled into an Elasticsearch bool query and stored in a `queries` dict. Topics can be shared across workspaces and cloned into dashboards with deterministic IDs.

## When to Use

- Implementing a keyword/topic monitoring service
- Building per-platform query configurations that compile to Elasticsearch queries
- Generating sequential auto-incrementing codes within a category
- Cloning topics from a shared registry into specific dashboards
- Implementing workspace sharing (feature sharing) for topic visibility
- Bulk importing topics from Excel files with parallel processing

## Architecture

```
Topic Service
    │
    ├── PostgreSQL (topics table)          ← primary store
    ├── PostgreSQL (view/join)             ← read with joined data
    ├── PostgreSQL (clients table)         ← client metadata enrichment
    ├── PostgreSQL (workspace sharing)     ← cross-workspace visibility
    ├── Redis                              ← topic code counter cache
```

## Topic Document Structure

```json
{
    "name": "Election Monitoring 2025",
    "description": "Monitor election-related keywords",
    "type": "social_media",
    "topicCode": "S0042",
    "active": true,
    "tags": ["politics", "election"],
    "workspaceId": "ws_001",
    "dashboardId": "db_001",
    "clientId": "client_123",
    "client": "acme_corp",
    "client_code": "ACME",
    "client_full_name": "Acme Corporation",
    "createdBy": "user_001",
    "createdAt": "2025-06-24T10:00:00Z",
    "updatedAt": "2025-06-24T15:30:00Z",
    "filters": {
        "general": [
            {
                "field": "content",
                "operator": "is contains",
                "value": {"is": "election AND voting", "gte": 0, "lte": 0, "isOneOf": []}
            },
            {
                "field": "media_tags",
                "operator": "is one of",
                "value": {"isOneOf": ["politics", "government"]}
            }
        ],
        "twitter": [
            {
                "field": "content",
                "operator": "is contains",
                "value": {"is": "@election_comm OR #Pemilu2025"}
            }
        ],
        "online": [...]
    },
    "queries": {
        "general": {"query": {"bool": {...}}},
        "twitter": {"query": {"bool": {...}}},
        "online": {"query": {"bool": {...}}}
    },
    "sharedWorkspace": [
        {"workspaceId": "ws_002", "workspaceName": "Marketing Team"}
    ]
}
```

### Supported Platforms

```
news:       online, printed, tv
social_media: twitter, facebook, instagram, youtube, tiktok
other:      general, telegram, whatsapp, threads
```

Each platform key in `filters` must be one of the allowed platforms. Validation happens on `add()`.

## ID Generation

Topics use **UUID v7 primary keys** with a content-based `legacy_id` for idempotent dedup:

```python
legacy_id = dto.id if dto.id else get_md5(json.dumps(dto.dict()))
```

If the DTO provides an explicit `id` (e.g., from a clone operation), it is used as the `legacy_id`. Otherwise, the full serialized DTO is hashed — making topic creation idempotent per payload. The primary key is always a fresh UUID v7.

> See [`fastapi-create-map` references/upsert-and-lifecycle.md](../fastapi-create-map/references/upsert-and-lifecycle.md) for the ID generation pattern comparison.

## Topic Code Generation

Each topic gets a sequential code based on its type:

| Type | Code Prefix | Example |
|------|------------|---------|
| `news` | `M` (Media) | `M0042` |
| `social_media` | `S` (Social) | `S0157` |
| Other | `SM` (default) | `SM0003` |

### Code Generation Flow

```python
def get_topic_code(topic_type):
    code = CODE_PREFIX_MAP.get(topic_type, "SM")

    # 1. Try Redis cache
    last_code = redis.get(f"topic_code_{code}")

    # 2. Fallback: query PostgreSQL for highest existing code
    if not last_code:
        last_code = get_last_code(code)    # ILIKE prefix search on topic_code

    # 3. Increment + zero-pad to 4 digits
    last_code = int(last_code) + 1
    return f"{code}{str(last_code).zfill(4)}", code, last_code
```

### get_last_code — PostgreSQL Fallback

```python
def get_last_code(code):
    # Find rows whose topic_code matches the prefix pattern (highest numeric suffix)
    last = topic_repo.find({"topic_code__ilike": f"{code}%"}, order_by={"topic_code": "desc"}, limit=1)
    # Extract numeric portion, return 0 if no existing codes
    return int("".join(c for c in last[0]["topic_code"] if c.isdigit())) if last else 0
```

**Caching:** After generating a code, the counter is stored in Redis:
```python
redis.set(f"topic_code_{code}", last_code)
```

This ensures fast increments without repeated PostgreSQL `ILIKE` queries.

---

## Add Flow

```
add(dto)
    │
    ├──► Validate platforms (each key in dto.filters must be in BASE_PLATFORM)
    ├──► Generate legacy_id = dto.id or md5(json.dumps(dto.dict()))
    ├──► Check duplicate (get_by_legacy_id)
    ├──► Enrich with client metadata (if clientId provided)
    ├──► Strip internal fields (reprocess, createTopic)
    ├──► add_or_update_process(data, legacy_id)
    │       │
    │       ├──► Generate topicCode
    │       ├──► Build queries dict: for each platform, query_builder_elastic(filters)
    │       ├──► Set updatedAt
    │       ├──► PostgreSQL upsert (repository)
    │       ├──► Update Redis topic_code counter
    │       └──► Return data
    │
    └──► Return topic_result
```

### Platform Validation

```python
BASE_PLATFORM = [
    "online", "printed", "tv",
    "twitter", "facebook", "instagram", "youtube", "tiktok",
    "general", "telegram", "whatsapp", "threads"
]

for platform in dto.filters.keys():
    if platform not in BASE_PLATFORM:
        raise ValueError(f"Platform must be one of: {BASE_PLATFORM}")
```

### Client Metadata Enrichment

When `dto.clientId` is provided, enrich the topic with client metadata:

```python
def add_metadata_client(data, clientId):
    client = client_repo.get_by_id(clientId)
    if client:
        data["client"] = client.get("percolateName")
        data["client_code"] = client.get("code")
        data["client_full_name"] = client.get("name")
        data["clientId"] = str(client.get("id"))
    return data
```

### Query Building Per Platform

For each platform in `dto.filters`, compile the filter list into an Elasticsearch bool query:

```python
queries = {}
for platform, filters in data["filters"].items():
    query = {
        "query": {
            "bool": query_builder_elastic(filters, topic_query_builder=True)
        }
    }
    queries[platform] = query

data["queries"] = queries
```

When `topic_query_builder=True`, `query_builder_elastic()` uses a relaxed mode that allows filters without a `field` property — needed because topic filters may be partial query_string clauses.

> See [`fastapi-build-filter-elasticsearch`](../fastapi-build-filter-elasticsearch/SKILL.md) for the filter builder details.

---

## Update Flow

```
update(dto)
    │
    ├──► get_by_id(dto.id) → must exist
    ├──► Enrich with client metadata (if clientId provided)
    ├──► add_or_update_process(dto_dict, dto.id, isUpdate=True)
    │       │
    │       ├──► Generate topicCode
    │       ├──► Rebuild queries dict from filters
    │       ├──► Set updatedAt
    │       ├──► PostgreSQL upsert (repository)
    │       └──► Return data
    │
    └──► Return updated topic
```

Update also goes through `add_or_update_process()`, which means the `queries` dict is rebuilt — keeping the Elasticsearch queries in sync with any filter changes.

---

## Delete Flow

```python
def delete(topic_id):
    data = topic_repo.get_by_id(topic_id)
    if data:
        topic_repo.delete(topic_id)
        return f"{topic_id} has been deleted."
    raise Exception(f"{topic_id} doesnt exists.")
```

Simple single-row delete. The topic is removed from PostgreSQL and any associated percolator documents (outside scope) are also deleted.

---

## Get All — SQL Joins for Related Entities

`get_all()` resolves four related entities via SQL LEFT JOINs (the SQLAlchemy equivalent of the old `$lookup` pipeline):

```
Topic
  ├── author       ← v_author (by created_by)
  ├── clientDetail ← client (by client)
  ├── workspaceDetail ← workspace (by workspace_id)
  └── sharedWorkspace ← workspace_feature_sharing → workspace
```

### Query Structure

```python
# 1. Build filter from DTO via the query builder
conditions = build_filter_conditions(Topic, dto)

# 2. LEFT JOIN related tables (preserve null — some topics may have no author/client/workspace)
query = (
    select(Topic, Author, Client, Workspace)
    .outerjoin(Author, Author.id == Topic.created_by)
    .outerjoin(Client, Client.id == Topic.client_id)
    .outerjoin(Workspace, Workspace.id == Topic.workspace_id)
    .where(*conditions)
    .order_by(Topic.topic_code.desc() if dto.order == "desc" else Topic.topic_code.asc())
    .offset((dto.page - 1) * dto.size)
    .limit(dto.size)
)

# 3. Shared workspaces resolved in a second pass (nested join)
shared = (
    select(WorkspaceSharing, Workspace.name)
    .outerjoin(Workspace, Workspace.id == WorkspaceSharing.workspace_id)
    .where(WorkspaceSharing.reference_id.in_(topic_ids))
)
```

### Why Filter/Paginate BEFORE Joins?

Joins are expensive. By applying `WHERE`/`ORDER BY`/`OFFSET`/`LIMIT` before joining (via a subquery or a filtered join), only the rows that will actually be returned (max = `dto.size`) go through the joins. This keeps the query performant even with millions of topics.

### Total Count

The total count is queried separately (with indexes, without join overhead):
```python
total = topic_repo.count(conditions)
```

### Workspace Sharing Filter

When `dto.workspaceId` is provided, topics visible to that workspace include:
- Topics owned by the workspace (`workspace_id == dto.workspaceId`)
- Topics shared to the workspace via `workspace_feature_sharing`

```python
if dto.workspaceId:
    shared = workspace_sharing_repo.find({"workspace_id": dto.workspaceId}, fields=["reference_id"])
    shared_ids = [s["reference_id"] for s in shared]

    conditions.append(
        or_(
            Topic.workspace_id == dto.workspaceId,   # owned
            Topic.id.in_(shared_ids)                  # shared
        )
    )
```

---

## Clone Topics to Dashboard — `use_topic_to_application()`

Copies existing topics into a dashboard with new IDs and codes:

```python
def use_topic_to_application(dto):
    topics = topic_repo.find({"id": dto.topicIds})
    current_time = datetime.now()
    created_ids = []

    for topic in topics:
        parent_id = str(topic["id"])
        topic["parent_id"] = parent_id
        topic["dashboard_id"] = dto.dashboardId
        topic["topic_code"], code, last_code = get_topic_code(topic["type"])
        topic["created_by"] = dto.createdBy
        topic["created_at"] = current_time
        topic["updated_at"] = current_time

        # Deterministic clone legacy_id
        legacy_id = get_md5(f"{parent_id}_{dto.dashboardId}")
        row = topic_repo.upsert(topic, legacy_id=legacy_id)
        created_ids.append(str(row.id))

        # Update Redis counter for each generated code
        redis.set(f"topic_code_{code}", last_code)

    return created_ids
```

**Key patterns:**
- **Deterministic clone `legacy_id`:** `md5({parent_id}_{dashboardId})` — same parent + same dashboard always produces the same clone
- **New topic code:** Each clone gets its own sequential code
- **parentId tracking:** The original topic ID is preserved for lineage
- **Idempotent upsert:** Uses the repository `upsert` (PostgreSQL `INSERT..ON CONFLICT`) for idempotent cloning

---


## Process Status Tracking — `update_process()`

Each topic can have a `process` dict tracking the status of various pipeline stages:

```python
def update_process(topicId, process_dict):
    topic_repo.update(topicId, {"process": process_dict})
    return {"process": process_dict, "status": True}
```

Typical process stages (stored in the `process` dict):
- `create_topic` — topic creation status
- `raw` — raw data collection progress
- `enrichment` — data enrichment progress
- `process_event` — event processing status
- `pg_event` — PostgreSQL event sync status

Each stage has `{"status": "success" | "failed" | "on queue" | "disable" | "progress", "message": ""}`.

---

## Get Clients — `get_clients()`

Returns a deduplicated view of clients associated with topics:

```python
def get_clients(dto):
    conditions = build_filter_conditions(Topic, dto, text_type="name")
    data = clients_repo.find(conditions, order_by={"name": "asc"}, offset=..., limit=...)
    return data, clients_repo.count(conditions)
```

Uses a pre-joined view (or a `SELECT DISTINCT` over the joined relation) that provides a distinct list of clients referenced by topics.

---

## Get Tags — `get_tags()`

Returns tags filtered to type `"topic"`:

```python
def get_tags(dto):
    conditions = build_filter_conditions(Tag, dto, text_type="name")
    conditions.append(Tag.types == "topic")   # only topic-type tags
    data = tags_repo.find(conditions, order_by={"name": "asc"}, offset=..., limit=...)
    # Strip the "types" field from results
    return clean_results, tags_repo.count(conditions)
```

---

## Bulk Import from Excel — `import_file()`

Imports topics from an uploaded Excel file with parallel processing:

```python
def import_file(contents, created_by, dashboardId):
    df = pd.read_excel(BytesIO(contents))
    data = df.to_dict(orient="records")

    for row in data:
        # Build default filter: "is contains" on "title" field
        filters = {
            "general": [{
                "field": "title",
                "fieldType": "string",
                "queryType": "default",
                "field_type_origin": "text",
                "operator": "is contains",
                "value": {"gte": 0, "is": row["Query"], "isOneOf": [], "lte": 0}
            }]
        }

        topic = TopicDTO(
            name=row["Topic Name"],
            description=row["Description"],
            filters=filters,
            tags=parse_tags(row["Tags"]),
            type="all",
            splitPercolatorByPlatform=False,
            sharedDashboard=[],
            sharedWorkspace=[],
            dashboardId=row.get("dashboardId", dashboardId)
        )
        inserted_topics.append(topic)

    # Process in chunks of 10% of total with ThreadPoolExecutor
    chunks = chunk(inserted_topics, ceil(len(inserted_topics) / 10))
    for idx, chunk_items in enumerate(chunks):
        with ThreadPoolExecutor() as executor:
            futures = {executor.submit(lambda t=t: add(t)): t.name for t in chunk_items}
            for future in as_completed(futures):
                name = futures[future]
                try:
                    status[name] = future.result()
                except Exception as e:
                    status[name] = str(e)
```

### Expected Excel Columns

| Column | Purpose |
|--------|---------|
| `Topic Name` | Topic display name |
| `Description` | Topic description |
| `Query` | The keyword/search query string |
| `Tags` | Comma-separated tags in brackets `[tag1, tag2]` |
| `dashboardId` | (optional) Override the default dashboard ID |

### Chunked Parallel Processing

Topics are split into 10 chunks and processed via `ThreadPoolExecutor`. Each chunk runs its topics concurrently. This balances speed (parallelism) with resource usage (not all topics at once).

---

## Upsert Lifecycle

Topics use the standard repository upsert pattern — same as Maps, Layers, and API Gateways:

```python
def add_or_update_process(data, legacy_id, isUpdate=False):
    if "id" in data:
        data.pop("id")

    data["updated_at"] = datetime.now(timezone.utc)
    row = topic_repo.upsert(data, legacy_id=legacy_id)

    data["id"] = str(row.id)
    return data
```

> See [`fastapi-create-map` references/upsert-and-lifecycle.md](../fastapi-create-map/references/upsert-and-lifecycle.md) for the full upsert pattern documentation.

---

## Key Design Patterns

| Pattern | Where Used | Purpose |
|---------|-----------|---------|
| UUID v7 + content-based `legacy_id` | `add()` | `md5(json.dumps(dto.dict()))` — idempotent creation |
| Deterministic clone `legacy_id` | `use_topic_to_application()` | `md5({parent_id}_{dashboardId})` — reproducible clones |
| Sequential code + Redis cache | `get_topic_code()` | Fast increments with PostgreSQL ILIKE fallback |
| Filter/paginate before join | `get_all()` | `WHERE`/`ORDER BY`/`OFFSET`/`LIMIT` before joins |
| Idempotent upsert | `use_topic_to_application()` | `INSERT..ON CONFLICT` for idempotent batch operations |
| Chunked parallel import | `import_file()` | 10-chunk ThreadPoolExecutor for Excel imports |

---

## Common Mistakes

| Mistake | Fix |
|---------|-----|
| Platform key not in `BASE_PLATFORM` | Validate all keys in `dto.filters` against the allowed platforms list |
| Join before filter/limit | Always filter and paginate before joining — keeps joins scoped to returned rows |
| Forgetting to rebuild `queries` on update | `add_or_update_process()` always rebuilds queries from filters — make sure this is called on updates |
| Topic code collision | Redis cache + PostgreSQL ILIKE fallback for highest-existing-code ensures monotonic increments |
| Client metadata not attached before query building | `add_metadata_client()` must be called before `add_or_update_process()` |
| Counting over a joined view | Count from the base table — joins distort counts |
| Missing LEFT JOIN (vs inner join) | Without `outerjoin`, topics without a client/author/workspace are dropped from results |
| Duplicate topic creation | `legacy_id` means same payload → same `legacy_id` → upsert, but `add()` explicitly rejects duplicates |
| Excel import using single-threaded loop | Use `ThreadPoolExecutor` with chunked processing for large imports |

---

> **Related skills:**
> - [`fastapi-data`](../fastapi-data/SKILL.md) — BaseSQLRepository pattern, PostgreSQL access, view conventions
> - [`fastapi-create-map` references/upsert-and-lifecycle.md](../fastapi-create-map/references/upsert-and-lifecycle.md) — Upsert pattern, ID generation strategies, `legacy_id` ↔ `id` normalization
> - [`fastapi-build-filter-elasticsearch`](../fastapi-build-filter-elasticsearch/SKILL.md) — Elasticsearch filter query building (used for per-platform `queries`)
