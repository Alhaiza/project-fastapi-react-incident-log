# Reference — `topic`

Canonical/baseline implementation of this skill's pattern — no deviations. Use this as the template
to copy when scaffolding a new resource; `role` is the other pure baseline.

## Files

```
apps/backend/schemas/topic.py
apps/backend/models/topic.py
apps/backend/repositories/topic.py
apps/backend/service/topic.py
apps/backend/router/topic.py
```

Frontend: `apps/web/src/services/topic.service.ts`,
`apps/web/src/features/administrator/topic/` (`components/` — TopicCard, TopicForm, TopicListView,
TopicDetailDialog, TopicDeleteDialog; `schema/topic-form.schema.ts`; `types/topic.types.ts`),
`apps/web/src/pages/administrator/topic/*Page.tsx`.

## Shape

- `TopicDTO` / `UpdateTopicDTO(id: str)` / `FindTopicDTO(FindDTO)` — straight `schemas/__init__.py::FindDTO`
  subclass, extra top-level filter fields: `workspaceId`, `organizationId`, `type`, `dashboardId`,
  `startDate`, `endDate`, `isPercolator`, `client`, `clientCode`, `tags`, `multiSearch`.
- `models/topic.py::Topic(TimestampMixin, Base)` — `__tablename__ = "topics"`, business columns in snake_case.
- `repositories/topic.py::TopicRepository(BaseSQLRepository)` — `model = Topic`, no extra methods.
- `service/topic.py::Topic` — all DB access via `TopicRepository` inside `session_scope()`.
- `legacy_id` = `get_md5(json.dumps(dto.dict()))` (deterministic hash of the full create payload).
- `get_all` text search fields: `"name,description"`.
- Router: five endpoints (`add` POST, `update` PUT, `delete` DELETE, `get-all` POST, `get-one` GET),
  identical try/except envelope skeleton, no extra endpoints.

## Registration

```
models/__init__.py   → from models.topic import Topic
api.py               → ROUTER_MODULES["topic"] = "topic"
alembic              → revision --autogenerate + upgrade head ("topics" table)
```

Nothing else deviates from the base skill body — read `SKILL.md` steps 1–7 directly.
