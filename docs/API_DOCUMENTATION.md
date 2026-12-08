# API reference — base `/api/v1`

JSON in/out (uploads are `multipart/form-data`). Success: `{"data": …}`. Error: `{"error": {"code","message","details?"}}`.
Every non-GET needs header `X-CSRFToken` (from `GET /auth/csrf`). Cookie `pv_session` carries the session. All IDs are UUIDs.
Lists accept `page`, `per_page` (≤100) and return `{items, meta:{page,per_page,total,pages}}`.

| Method & path | Who | Notes |
|---|---|---|
| GET `/auth/csrf` | anyone | `{csrf_token}` |
| POST `/auth/register` | anyone | `{email, full_name, password}` → 201; 409 `EMAIL_EXISTS`; 422 (unknown fields such as `role` rejected) |
| POST `/auth/login` | anyone | → `{user, csrf_token}`; 401 `INVALID_CREDENTIALS`; 403 `ACCOUNT_DISABLED`; 429 |
| POST `/auth/logout` · GET `/auth/me` | session | `/me` → `{user, session_expires_at}`; 401 `SESSION_EXPIRED` / `AUTHENTICATION_REQUIRED` |
| GET / PATCH `/auth/profile` | session | optional phone, gender, location, date of birth, and account theme; name, email, and role are not editable |
| PUT / GET `/auth/profile/picture` | session | private PNG/JPEG profile picture, max 2 MB |
| POST `/auth/change-password` | session | `{current_password, new_password}`; current password required; 403 `INCORRECT_PASSWORD` |
| GET `/documents` | session | owned; `q, type, date_from, date_to, sort(created_at\|updated_at\|title\|size), order` |
| GET `/shared` | session | documents shared with me (same filters) |
| GET `/documents/types` | session | allowed extensions and size limit |
| POST `/documents/upload` | session | form: `file`, `title?`, `description?` → 201 |
| GET `/documents/{id}` | VIEW+ | owner also gets `permissions`, `version_count`, `sha256` |
| GET `/documents/{id}/integrity` | VIEW+ | 200 `verified` or 409 `INTEGRITY_FAILURE` |
| GET `/documents/{id}/view` | VIEW+ | inline; 415 `PREVIEW_NOT_AVAILABLE` for office types |
| GET `/documents/{id}/download` | DOWNLOAD+ | attachment; VIEW → 403 |
| PUT `/documents/{id}` | **owner** | form `file` → new version |
| PATCH `/documents/{id}/metadata` | **owner** | `{title?, description?}`; other fields → 422 |
| DELETE `/documents/{id}` | **owner** | `{password}`; password-confirmed soft delete, recoverable for 7 days |
| GET `/documents/trash` | session | owned deleted documents within the recovery period, with `restore_until` |
| POST `/documents/{id}/restore` | **owner** | restore from trash before the 7-day deadline |
| GET `/documents/{id}/versions` · `/versions/{vid}` | **owner** | the second verifies integrity |
| POST `/documents/{id}/versions/{vid}/restore` | **owner** | → 201 new version; 409 `ALREADY_CURRENT` |
| POST `/documents/{id}/share` | **owner** | `{email, permission: VIEW\|DOWNLOAD}`; 404 `RECIPIENT_NOT_FOUND`; 409 `ALREADY_SHARED`; 422 `CANNOT_SHARE_WITH_SELF` |
| GET `/documents/{id}/permissions` | **owner** | |
| GET `/documents/summary` | session | current user's shared-document and recoverable-trash counts |
| PATCH / DELETE `/documents/{id}/permissions/{recipient_uuid}` | **owner** | change level / revoke |
| GET `/audit/documents/{id}` | **owner** | `q, action, status, date_from, date_to`; each entry has `integrity: valid\|invalid` |
| GET `/audit/me` | session | signed-in user's activity history |
| GET `/admin/documents/{id}/audit` | admin | document history, including deleted documents; metadata only |
| GET `/audit/verify` | admin | whole-chain verification |
| GET `/admin/dashboard` · `/admin/users` · `/admin/documents` | admin | metadata only |
| GET `/admin/users/{id}` · `/admin/users/{id}/activity` | admin | selected user's profile and actor activity history; metadata only |
| PATCH `/admin/users/{id}` | admin | `{is_active?}`; the permanent admin account cannot be changed (409 `ADMIN_IMMUTABLE`); audited |
| GET `/admin/audit-logs` · `/admin/security-events` · `/admin/integrity-failures` | admin | |
| GET `/health` | anyone | DB ping |

**Status codes:** 401 not signed in · 403 not allowed / incorrect deletion password (or CSRF failure `CSRF_FAILED`) · 404 unknown / deleted document · 409 conflict or integrity failure ·
410 restore period expired · 413 file too large · 415 no preview · 422 validation (`details` per field) · 429 rate limited · 503 `STORAGE_ERROR` / `TEMPORARY_CONFLICT` (safe to retry).
A document that exists but that you may not use returns **403**, not 404 (UUIDs are random 122-bit values).
No endpoint exists to edit or delete audit entries (PUT/PATCH/DELETE/POST on `/audit/*` return 404/405).
