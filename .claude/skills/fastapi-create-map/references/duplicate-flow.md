# Duplicate Flow — Full Map Clone Logic

## Overview

The `duplicate()` method deep-clones a map with all its layers and widgets, optionally duplicating the underlying queries. This is used when copying maps between dashboards or creating map variants.

> **Convention:** Services work entirely in **camelCase** dicts. Repositories map camelCase → snake_case on write and back on read. Timestamps (`createdAt`/`updatedAt`) are owned by the repository — the service only sets business fields like `createdBy`/`dashboardId`.

## Entry Point: Map Duplication

```python
def duplicate(self, map_id: str, created_by: str, dashboard_id: str,
              name: str = None, description: str = None,
              workspace_id: str = None, new_map_id: str = None,
              duplicate_query: bool = False) -> dict:
    map_doc = self.repo.get_by_id(map_id)        # camelCase dict, id as str
    old_map_id = map_doc["id"]
    new_map_id = new_map_id or str(uuid7())      # fresh UUID v7 for the clone

    map_doc["name"] = name or f"{map_doc['name']} (Copy)"
    map_doc["createdBy"] = created_by            # business field

    old_dashboard_id = map_doc.get("dashboardId")
    map_doc["dashboardId"] = dashboard_id

    # Duplicate queries ONLY if crossing dashboards or explicitly requested
    create_new_query = (old_dashboard_id != dashboard_id) or duplicate_query

    map_doc["layers"] = self.duplicate_layers(
        old_map_id, new_map_id, created_by, dashboard_id, create_new_query
    )

    if map_doc.get("widgets"):
        map_doc["widgets"] = self.duplicate_widgets(
            map_doc["widgets"], created_by, dashboard_id
        )

    self.repo.upsert(new_map_id, map_doc)        # timestamps set by repo
    return {"old_id": old_map_id, "new_id": new_map_id}
```

### Decision: When to Duplicate Queries

```
Duplicate queries?
├─ old_dashboardId != new_dashboardId  → YES (different dashboard = separate query namespace)
├─ duplicate_query == True             → YES (explicitly requested)
└─ Otherwise                           → NO  (same dashboard, share queries)
```

## Layer Duplication

```python
def duplicate_layers(self, old_map_id: str, new_map_id: str,
                     created_by: str, dashboard_id: str,
                     create_new_query: bool = False) -> list:
    layers = self.layer_repo.find({"mapsId": old_map_id})
    if not layers:
        return []

    new_layer_ids = []
    queries_cache = {}

    # Pre-fetch all queries in one batch (if duplicating queries)
    if create_new_query:
        query_ids = [l.get("metaData", {}).get("params", {}).get("queryId") for l in layers]
        query_ids = [qid for qid in query_ids if qid]
        if query_ids:
            queries_cache = {
                q["id"]: q
                for q in self.query_repo.find({"id": query_ids})
            }

    for layer in layers:
        # Size guard: skip layers > 15MB
        layer_str = json.dumps(layer, default=str)
        if len(layer_str) > 15_000_000:
            logger.error(f"Layer exceeds 15MB limit: {layer.get('id')}")
            continue

        new_layer_id = str(uuid7())
        layer.pop("id")
        layer["mapsId"] = new_map_id
        layer["createdBy"] = created_by

        # Duplicate the underlying query (if applicable)
        if create_new_query:
            query_id = layer.get("metaData", {}).get("params", {}).get("queryId")
            query_def = queries_cache.get(query_id)
            if query_def:
                new_query_name = f"{query_def.get('name')}_{dashboard_id}"
                new_query = {**query_def}
                new_query["name"] = new_query_name
                new_query.pop("id")
                # legacy_id = md5(name) for idempotent dedup, PK = uuid7()
                new_query["legacyId"] = get_md5(new_query_name)
                new_query_id = self.query_repo.upsert(str(uuid7()), new_query)
                layer["metaData"]["params"]["queryId"] = new_query_id

        new_layer_ids.append(
            self.layer_repo.upsert(new_layer_id, layer)
        )

    return new_layer_ids
```

### Batch Processing Rules

| Threshold | Action |
|-----------|--------|
| Single transaction | Wrap bulk upserts in one `session_scope` (commit on success, rollback on error) |
| Layer > 15MB | Skip (log error) |
| End of loop | Commit remaining |

### Query Dedup Pattern

Pre-fetch all query IDs in a single `IN` query, map by `id`, then reuse across layers. This avoids N+1 query lookups.

### Query Naming Convention

Duplicated queries are dashboard-scoped: `{original_name}_{dashboardId}`. This prevents name collisions when the same query is duplicated to multiple dashboards.

## Widget Duplication

```python
def duplicate_widgets(self, widgets: list, created_by: str,
                      dashboard_id: str) -> list:
    # Create a new menu for the duplicated map's widgets
    new_menu_id = self.widget_service.create_menu(dashboard_id, created_by, "map")

    # Batch-fetch all widget documents
    widget_ids = [w["widgetId"] for w in widgets]
    widget_docs = self.widget_repo.find({"id": widget_ids})

    # Prepare paste DTOs
    paste_data = [
        UpdateWidgetDTO(
            **{**doc, 'id': doc['id'],
               'name': doc.get('name') or doc.get('widgetConfig', {}).get('name', '')}
        )
        for doc in widget_docs
    ]
    paste_param = PasteWidgetsDTO(
        menuId=new_menu_id, dashboardId=dashboard_id,
        isChild=True, data=paste_data,
        source_widget="map", pastedBy=created_by
    )
    duplicated_widgets = self.widget_service.paste_widgets(paste_param)

    # Rewire to new dashboard + menu
    for w in duplicated_widgets:
        w_data = w.model_dump()
        self.widget_repo.upsert(w_data["id"], w_data)

    # Rewire references in the map's widgets array
    for widget in widgets:
        widget["dashboardId"] = dashboard_id
        widget["pageId"] = new_menu_id
        widget["widgetId"] = get_md5(f"{dashboard_id}_{widget.get('widgetId')}_map")

    return widgets
```

### Widget ID Rewiring

When `source_widget="map"` and `isChild=True`, widget `legacy_id` becomes deterministic:

```python
# PasteWidgetsDTO legacy_id generation
if isChild and source_widget:
    new_widget_id = get_md5(f"{dashboardId}_{old_widget_id}_{source_widget}")
```

New widget `legacy_id` = `md5({dashboardId}_{oldWidgetId}_map)` — deterministic per dashboard. Same old widget + same dashboard → same new `legacy_id`.

## Object Dependency Graph During Duplication

```
Map (new UUID v7 id)
  ├── new_name = f"{old_name} (Copy)"
  ├── new_dashboardId
  ├── Layers[]  (new UUID v7 ids, re-pointed mapsId)
  │     └── metaData.params.queryId → (optional: duplicated query with scoped name)
  └── Widgets[] (new legacy_id, new menu, re-pointed dashboardId)
```

## Common Mistakes

| Mistake | Fix |
|---------|-----|
| Duplicating queries unnecessarily (same dashboard) | Only duplicate when crossing dashboards or explicitly requested |
| N+1 query lookups during layer duplication | Pre-fetch all query IDs in one `IN`, map by `id` |
| Not handling large layers | Skip layers > 15MB with error log |
| Not wrapping bulk upserts in a transaction | Use one `session_scope` for the whole batch (commit on success, rollback on error) |
| Setting `createdAt`/`updatedAt` manually | Repository owns timestamps — only set business fields (`createdBy`, `dashboardId`) |
| Using snake_case dict keys in service code | Services work in camelCase; the repository converts both ways |
| Losing dashboard scope on query names | Append `_{dashboardId}` to duplicated query names |
