# API Specifications

**Version:** 1.0.0

PREDEFINE REST API  — this documentation is predefined and automatically available once the boilerplate has been successfully initialized. It covers authentication (JWT-based), user management, groups, and permissions. Agents must not modify any existing code; they are only allowed to extend functionality by adding new code without altering the current structure.

> **NOTE:** Skip if `../apps/backend/` does not exist.
---

## Servers

| Environment | URL |
|---|---|
| Production | `https://api.example.com` |
| Development | `http://localhost:8020` |

---

## Authentication

All protected endpoints use **Bearer Token (JWT)**.

```
Authorization: Bearer <token>
```

| Security Scheme | Description |
|---|---|
| `JWTBearer` | Standard JWT for protected endpoints |
| `JWTRefresh` | JWT refresh for token refresh & validate |

> Tokens are also stored in HttpOnly cookies (`token`, `refresh_token`) as a fallback.

---

## Endpoint

### Monitoring

#### `GET /monitoring/threadpool`

Monitoring threadpool status.

**Response `200`**

```json
{
  "max_workers": 10,
  "current_threads": 10,
  "active_threads_estimate": 5,
  "queue_size_best_effort": 0
}
```

### Router module references

If you need to use these modules, you can access the documentation for the Auth, User, Group, and Permission routers directly from here:

- Auth router: [docs/api/auth.md](./api/auth.md)
- User router: [docs/api/user.md](./api/user.md)
- Group router: [docs/api/group.md](./api/group.md)
- Permission router: [docs/api/permission.md](./api/permission.md)
- Incident router: [docs/api/incident.md](./api/incident.md)

---

## Endpoint Registry

| Method | Route | Description | Auth |
|--------|-------|-------------|------|
| GET | `/monitoring/threadpool` | Threadpool monitoring stats | No |
| POST | `/auth/login` | Login user | No |
| POST | `/auth/register` | Register new user | No |
| POST | `/auth/verification` | Verify registration OTP | No |
| DELETE | `/auth/logout` | Logout user | JWTRefresh |
| GET | `/auth/validate` | Validate token | JWTRefresh |
| GET | `/auth/refresh` | Refresh access token | JWTRefresh |
| GET | `/auth/google` | Initiate Google OAuth | No |
| POST | `/auth/google/callback` | Google OAuth callback | No |
| POST | `/auth/google/token_exchange` | Exchange Google token | No |
| POST | `/auth/google/register` | Register via Google SSO | No |
| POST | `/auth/forgot-password/request` | Request forgot password OTP | No |
| POST | `/auth/forgot-password/verify` | Verify forgot password OTP | No |
| POST | `/auth/forgot-password/change` | Change password via OTP | No |
| POST | `/auth/verify-email/request` | Request email verification | No |
| GET | `/auth/verify-email` | Verify email via token | No |
| POST | `/auth/2fa/generate` | Generate 2FA QR/OTP | No |
| POST | `/auth/2fa/verify` | Verify 2FA OTP | No |
| POST | `/auth/2fa/resend` | Resend 2FA OTP | No |
| POST | `/user/add` | Add user | JWTBearer |
| PUT | `/user/update` | Update user | JWTBearer |
| DELETE | `/user/delete` | Delete user | JWTBearer |
| POST | `/user/get-all` | List users (paginated) | JWTBearer |
| GET | `/user/get-one` | User details by ID | JWTBearer |
| GET | `/user/{username}` | User details by username | JWTBearer |
| GET | `/user/check-email` | Check email uniqueness | JWTBearer |
| GET | `/user/check-username` | Check username uniqueness | JWTBearer |
| GET | `/user/check-phone` | Check phone uniqueness | JWTBearer |
| POST | `/user/reset-password` | Reset password (admin) | JWTBearer |
| PUT | `/user/settings/update-profile` | Update own profile | JWTBearer |
| POST | `/group/add` | Add group | JWTBearer |
| PUT | `/group/update` | Update group | JWTBearer |
| DELETE | `/group/delete` | Delete group | JWTBearer |
| POST | `/group/get-all` | List groups (paginated) | JWTBearer |
| GET | `/group/get-one` | Group details by ID | JWTBearer |
| POST | `/permission/add` | Add permission | JWTBearer |
| PUT | `/permission/update` | Update permission | JWTBearer |
| PUT | `/permission/update-partial` | Update partial permission | JWTBearer |
| DELETE | `/permission/delete` | Delete permission | JWTBearer |
| POST | `/permission/get-all` | List permissions (paginated) | JWTBearer |
| GET | `/permission/get-one` | Permission details by ID | JWTBearer |
| POST | `/incident/add` | Add incident | JWTBearer |
| PUT | `/incident/update` | Update incident | JWTBearer |
| DELETE | `/incident/delete` | Delete incident | JWTBearer |
| POST | `/incident/get-all` | List incidents (paginated, filtered) | JWTBearer |
| GET | `/incident/get-one` | Incident details by ID | JWTBearer |

---

## Response Format

### Success Response

```json
{
  "metaData": {
    "pagination": {
      "size": 10,
      "totalElements": 100,
      "totalPages": 10,
      "scrollId": ""
    },
    "status": true,
    "executionTime": 12,
    "responseCode": 200,
    "message": "Success"
  },
  "data": {},
  "additionalInfo": {},
  "copyright": "string"
}
```

### Error Response

```json
{
  "metaData": {
    "pagination": { "size": 0, "totalElements": 0, "totalPages": 0, "scrollId": "" },
    "status": false,
    "executionTime": 5,
    "responseCode": 400,
    "message": "Error description"
  },
  "data": null,
  "additionalInfo": {},
  "copyright": "string"
}
```

> `metaData.pagination` is only present on `get-all` (paginated) endpoints.

---

## Pagination & Filter Standard (FindDTO)

All `get-all` endpoints use `FindDTO` as the request body:

```json
{
  "search": "string",
  "search_by": [],
  "operator": "AND | OR",
  "orderBy": "createdAt",
  "order": "desc",
  "page": 1,
  "size": 10,
  "searchIgnoreSpecial": false,
  "filters": []
}
```

---

## General Schema

### BaseResponse

| Field | Type | Description |
|---|---|---|
| `metaData` | MetadataSuccess | Response metadata |
| `data` | object | Response data |
| `additionalInfo` | object | Additional info (optional) |
| `copyright` | string | Copyright text |

### MetadataSuccess

| Field | Type | Default |
|---|---|---|
| `status` | boolean | `true` |
| `executionTime` | integer | `0` |
| `responseCode` | integer | `200` |
| `message` | object | `"Success"` |
| `pagination` | Pagination | *(only on paginated responses)* |

### MetadataFailed

| Field | Type | Default |
|---|---|---|
| `status` | boolean | `false` |
| `executionTime` | integer | `0` |
| `responseCode` | integer | `400` |
| `message` | string | `"Failed"` |
| `pagination` | Pagination | *(always present)* |

### Pagination

| Field | Type | Description |
|---|---|---|
| `size` | integer | Items per page |
| `totalElements` | integer | Total items |
| `totalPages` | integer | Total pages |
| `scrollId` | string | Scroll pagination ID |

### FindDTO (base pagination & filter)

| Field | Type | Default | Description |
|---|---|---|---|
| `search` | string | `null` | Full-text search |
| `search_by` | string[] | `[]` | Fields to search in |
| `operator` | string | `null` | `AND` / `OR` |
| `orderBy` | string | `"createdAt"` | Sort field |
| `order` | string | `"desc"` | Sort direction |
| `page` | integer | `1` | Page number |
| `size` | integer | `10` | Items per page |
| `searchIgnoreSpecial` | boolean | `false` | Ignore special characters |
| `filters` | list | `[]` | Additional filters |

---