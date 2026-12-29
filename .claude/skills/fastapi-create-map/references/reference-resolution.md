# Widget Reference Resolution

## Overview

Widgets are **references**, not containers. A widget of `type: "mapPlugin"` stores `referenceType: "maps"` and `referenceId: <map_id>`. The actual map data is resolved at read time — never embedded in the widget document.

This creates a **separation of concerns**: widgets define where and how to display, references define what data to display.

## Reference Resolution Chain (Widget → Map)

```
Widget (type="mapPlugin")
  ├─ referenceType = "maps"
  └─ referenceId = <map_id>
         │
         ▼
get_widget_references("maps", {<map_id>})
         │
         ▼
map_repo.find({"id": [<map_id>]})
         │
         ▼
widget["referenceDetail"] = {full map document}
```

## Widget Fetch — Three-Phase Resolution

When fetching widgets (e.g., `get_all`), references are resolved in three phases:

```python
def get_all_with_references(self, where) -> list:
    data = self.repo.find(where=where)   # where = repo.build_filter(dto, ...)

    # Phase 1: Group references by type
    type_map = {}
    for widget in data:
        ref_type = widget.get("referenceType")
        ref_id = widget.get("referenceId")
        if not ref_type or not ref_id:
            continue
        type_map.setdefault(ref_type, set()).add(ref_id)

    # Phase 2: Batch-fetch ALL reference documents (one query per type)
    for ref_type, ref_ids in type_map.items():
        type_map[ref_type] = self.resolve_references_by_type(ref_type, ref_ids)

    # Phase 3: Attach resolved references to each widget
    for widget in data:
        ref_type = widget.get("referenceType")
        ref_id = widget.get("referenceId")
        if ref_type in type_map and ref_id in type_map[ref_type]:
            widget["referenceDetail"] = type_map[ref_type][ref_id]

    return data
```

### Why Three Phases?

1. **Phase 1 (Group):** Collects all IDs by type. Multiple widgets may reference the same map — deduplication happens here.
2. **Phase 2 (Batch-fetch):** One database query per reference type, not one per widget. Avoids N+1 problem.
3. **Phase 3 (Attach):** Maps resolved documents back to widgets by reference ID.

## Reference Type → Repository Mapping

```python
def resolve_references_by_type(self, ref_type: str, ids: set) -> dict:
    """Resolve references for one type — one DB query for all IDs."""
    type_to_repo = {
        'maps':          self.map_repo,
        'dataManager':   self.data_management_repo,
        'networkGraph':  self.network_graph_repo,
        'aiAssistant':   self.ai_chat_repo,   # joined read
    }

    repo = type_to_repo.get(ref_type)
    if not repo:
        return {}

    # Single batch query for ALL ids of this type
    docs = repo.find({"id": list(ids)})

    # Return as dict keyed by id (UUID str)
    return {str(doc["id"]): doc for doc in docs}
```

### Adding a New Reference Type

1. Add entry to `type_to_repo` mapping
2. Ensure the target table's `id` matches the `referenceId` stored in widgets
3. Return dict keyed by `id` (UUID str) for Phase 3 attachment

## Reverse Resolution: URL → MVT Params

When the frontend loads a map page, the system walks the reference chain **backward** to extract MVT rendering parameters:

```python
def resolve_mvt_params_from_url(self, url: str, layer_name: str) -> dict:
    # 1. Find menu by URL path
    menu = self.menu_repo.get_by_path(urlparse(url).path)

    # 2. Find the mapPlugin widget under that menu
    widget = self.widget_repo.find_one(
        menuId=menu["id"],
        type="mapPlugin"
    )

    # 3. Find the map referenced by the widget
    map_doc = self.map_repo.get_by_id(widget["referenceId"])

    # 4. Find the specific layer by name (within the map)
    #    nested JSONB path (config.label) → resolved by the query-builder
    layer = self.layer_repo.find_one_by_config_label(
        mapsId=map_doc["id"],
        label=layer_name
    )

    # 5. Merge filters from layer config + map filterConfig
    filters = extract_layer_filters(layer)
    map_filters = map_doc.get("mapStyle", {}).get("filterConfig", {})

    # Only include enabled filters, merge with map-wide config
    filters = [
        {**f, **map_filters}
        for f in filters
        if f.get("enable") == True
    ]

    # Handle relative date ranges (e.g., "last 7 days")
    for f in filters:
        if f.get("enableRelativeType"):
            f["value"]["gte"], f["value"]["lte"] = get_relative_range(
                f.get("relativeType", 7)
            )

    # 6. Extract MVT params from layer metadata
    payload = layer.get("metaData", {}).get("params", {})
    mvt_keys = ["connectionId", "queryId", "database_type", "sourceId"]
    payload = {k: v for k, v in payload.items() if k in mvt_keys}
    payload["lookup_fields"] = []
    payload["filters"] = filters
    return payload
```

## Reference Map

```
widget.referenceType ──────► target table/repository
────────────────────────────────────────────
"maps"                  → maps table
"dataManager"           → data management table
"networkGraph"          → network graph table
"aiAssistant"           → AI chat table (joined read)
```

## Object Relationship Graph

```
Dashboard
  └── Menu
        └── Widget (type="mapPlugin")
              ├── referenceType = "maps"
              └── referenceId ──────► Map
                                        ├── layers[] ──► Layer (via mapsId)
                                        │                   ├── metaData.params.connectionId
                                        │                   ├── metaData.params.queryId
                                        │                   └── metaData.params.sourceId[]
                                        └── widgets[] ──► Widget (via widgetId)
```

MVT rendering walks: **Widget → Map → Layer** to resolve connection/query/source params for PostgreSQL tile generation.

## Key Resolution Patterns

| Pattern | Description |
|---------|-------------|
| Forward resolution | Widget → referenceDetail (at widget read time) |
| Reverse resolution | URL → Menu → Widget → Map → Layer → MVT params |
| Batch dedup | Group all reference IDs by type, fetch once per type |
| id normalization | UUID PKs are returned as strings; repository maps `id` for API responses |

## Common Mistakes

| Mistake | Fix |
|---------|-----|
| Embedding map data in widget instead of using reference | Widget is a reference — resolve at read time, don't embed |
| Fetching one reference at a time (N+1) | Group by type, batch-fetch with `IN` |
| Not returning UUID as string | Repository maps `id` → str for API responses |
| Forgetting to handle widget types without references | Check `referenceType` and `referenceId` exist before resolving |
| Hardcoding table names | Use repository classes / config keys with consistent naming convention |
| Not using LEFT JOIN for joined views | Some reference types use joined reads, some use base tables — match the repository method |
