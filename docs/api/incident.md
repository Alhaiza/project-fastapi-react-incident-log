# API Incident Specifications

**Version:** 1.0.0

REST API for Vibe Codebase — cover the Tactical Incident & Operations Log.

---

## Incident :lock:

> All incident endpoints require `JWTBearer` when `BE_JWT_ACTIVE=true`.
> `id` is an integer (`bigint` identity), not a UUID. Every POST/PUT body rejects unknown fields (`422`).

### `POST /incident/add`

Add a new incident.

**Request Body** — `IncidentCreateDTO`

| Field | Type | Required | Rule |
|---|---|---|---|
| `title` | string | yes | trimmed, 3–200 chars |
| `code` | any | no | ignored if sent; server always auto-generates `INC-<YYYY>-<SEQ>` |
| `description` | string | no | blank becomes `null` |
| `severity` | enum | no | `LOW` \| `MEDIUM` \| `HIGH` \| `CRITICAL` (default `MEDIUM`) |
| `status` | enum | no | `OPEN` \| `INVESTIGATING` \| `RESOLVED` \| `CLOSED` (default `OPEN`) |
| `assigneeName` | string | no | max 100 |
| `dueAt` | datetime | no | naive values are treated as UTC |
| `sourceSystem` | string | no | max 100 |
| `affectedService` | string | no | max 100 |
| `environment` | enum | no | `PRODUCTION` \| `STAGING` \| `DEVELOPMENT` \| `null` |
| `externalReference` | string | no | max 128 |
| `resolutionNotes` | string | no | blank becomes `null` |

**Response `200`**

```json
{
  "metaData": { "status": true, "executionTime": 12, "responseCode": 200, "message": "Success" },
  "data": {
    "id": 1,
    "code": "INC-2026-001",
    "title": "Primary PostgreSQL Replication Lag",
    "description": null,
    "severity": "CRITICAL",
    "status": "OPEN",
    "assigneeName": "Ops Lead",
    "dueAt": "2026-12-31T10:00:00+00:00",
    "sourceSystem": "prometheus",
    "affectedService": "postgres-primary",
    "environment": "PRODUCTION",
    "externalReference": "PD-9001",
    "resolutionNotes": null,
    "createdAt": "2026-12-29T05:39:22.174715+00:00",
    "updatedAt": "2026-12-29T05:39:22.174715+00:00"
  }
}
```

**Responses**

| Status | Description |
|---|---|
| `200` | Incident added successfully with server-generated `INC-<YYYY>-<SEQ>` code |
| `400` | Database constraint violation |
| `422` | Validation error (extra unknown field, invalid enum, or invalid `title` length) |

---

### `PUT /incident/update`

Partial update by `id`. Only the fields sent are changed; send `null` to clear an optional field.

**Request Body** — `IncidentUpdateDTO`

| Field | Type | Required |
|---|---|---|
| `id` | integer (`> 0`) | yes |
| *(all `IncidentCreateDTO` fields)* | | no |

`title`, `severity`, and `status` cannot be `null`. `code` is immutable and ignored if included in the request payload.

```json
{ "id": 1, "status": "RESOLVED", "assigneeName": null, "resolutionNotes": "Replication restored." }
```

**Response `200`** — same shape as `/incident/add` with the updated record.

| Status | Description |
|---|---|
| `200` | Incident updated (`code` remains unchanged) |
| `400` | `"Incident not found"` |
| `422` | Validation error |

---

### `DELETE /incident/delete`

**Query Parameters**

| Parameter | Type | Required |
|---|---|---|
| `id` | integer (`> 0`) | yes |

**Response `200`**

```json
{
  "metaData": { "status": true, "executionTime": 3, "responseCode": 200, "message": "Success" },
  "data": { "id": 1, "deleted": true }
}
```

| Status | Description |
|---|---|
| `200` | Incident deleted |
| `400` | `"Incident not found"` |
| `422` | `id` missing, `0`, or not an integer |

---

### `POST /incident/get-all`

List incidents with pagination, search, filter, and sort.

**Request Body** — `IncidentFindDTO` (extends `FindDTO`, all fields optional)

| Field | Type | Default | Rule |
|---|---|---|---|
| `search` | string | `null` | max 200 |
| `search_by` | string[] | `code, title, assigneeName, affectedService` | allowlist below |
| `operator` | `and` \| `or` | `null` | multi-word search |
| `orderBy` | string | `createdAt` | allowlist below |
| `order` | `asc` \| `desc` | `desc` | |
| `page` | integer | `1` | `>= 1` |
| `size` | integer | `10` | `1`–`100` |
| `filters` | object[] | `[]` | `field` must be in allowlist |
| `severity` | enum | `null` | exact match |
| `status` | enum | `null` | exact match |
| `environment` | enum | `null` | exact match |
| `affectedService` | string | `null` | contains, max 100 |

Allowlist (`orderBy`, `search_by`, `filters[].field`): `id`, `code`, `title`, `severity`, `status`, `assigneeName`, `affectedService`, `environment`, `dueAt`, `createdAt`, `updatedAt`.

**Response `200`**

```json
{
  "metaData": {
    "status": true,
    "executionTime": 7,
    "responseCode": 200,
    "message": "Success",
    "pagination": { "size": 10, "totalElements": 2, "totalPages": 1, "scrollId": "" }
  },
  "data": [ { "id": 1, "code": "INC-2026-001", "title": "..." } ]
}
```

A `page` beyond the last page returns `200` with `data: []`.

| Status | Description |
|---|---|
| `200` | List returned |
| `400` | Unsupported field in `filters` |
| `422` | Invalid `orderBy`, `search_by`, `size`, or enum value |

---

### `GET /incident/get-one`

**Query Parameters**

| Parameter | Type | Required |
|---|---|---|
| `id` | integer (`> 0`) | yes |

**Response `200`** — `data` is the incident object shown in `/incident/add`.

| Status | Description |
|---|---|
| `200` | Incident returned |
| `400` | `"Incident not found"` |
| `422` | Invalid `id` |

---

## Error Envelope

`400` (domain errors) is returned as `{"detail": {"metaData": {"status": false, "responseCode": 400, "message": "..."}, "data": null}}`.
`422` follows the FastAPI shape `{"detail": [{"loc": [...], "msg": "...", "type": "..."}]}`.
`401` (no token) and `403` (invalid token) apply when `BE_JWT_ACTIVE=true`.

---

## Schema

### Incident

| Field | Type | Description |
|---|---|---|
| `id` | integer | Primary key (`bigint` identity) |
| `code` | string | Unique incident code |
| `title` | string | Short title |
| `description` | string \| null | Chronology / analysis |
| `severity` | enum | `LOW` `MEDIUM` `HIGH` `CRITICAL` |
| `status` | enum | `OPEN` `INVESTIGATING` `RESOLVED` `CLOSED` |
| `assigneeName` | string \| null | Owner |
| `dueAt` | datetime \| null | Deadline (ISO-8601 UTC) |
| `sourceSystem` | string \| null | Originating system |
| `affectedService` | string \| null | Impacted service |
| `environment` | enum \| null | `PRODUCTION` `STAGING` `DEVELOPMENT` |
| `externalReference` | string \| null | External ticket reference |
| `resolutionNotes` | string \| null | Resolution notes |
| `createdAt` | datetime | Created at |
| `updatedAt` | datetime | Updated at |

> :lock: = Endpoint requires Bearer Token (JWT) when `BE_JWT_ACTIVE=true`
