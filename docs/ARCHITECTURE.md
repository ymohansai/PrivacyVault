# Architecture

```
Browser (React SPA) ──HTTPS /api/v1──▶ Flask (Talisman · CORS · CSRF · rate limit)
                                          routes → services → models
                                          │            │
                                          ▼            ▼
                                   MySQL 8 (InnoDB)   Private object storage (S3/R2 or local dir)
```
Routes validate input and call services; services hold business rules; `security/` holds authentication, sessions,
passwords and the single authorization policy. No route contains its own ownership check.

## Request flow
1. Session cookie → `DatabaseSessionInterface` loads the row by SHA-256(session id); rejects `expires_at <= now`.
2. CSRF token (`X-CSRFToken`) verified on every non-GET request.
3. `@login_required` re-loads the user from the DB (role / active flag never come from the client).
4. Document routes call `policy.authorize(...)` / `require_owner(...)`: resolve UUID → compare internal IDs → deny with one audit event + HTTP 403.
5. Service performs the change and writes its audit event **in the same transaction**; one commit.

## Database
`users` · `user_sessions` · `documents` (→ `current_version_id`) · `document_versions` (unique `(document_id, version_number)`,
unique random `storage_key`) · `document_permissions` · `audit_logs` (unique `sequence`) · `audit_chain_state`.
Public APIs use UUIDs only. "One active grant per recipient" is enforced by a unique key over a nullable `active_key`
(NULL once revoked), because MySQL has no partial unique index. No cascade deletes touch audit history; documents are soft-deleted.
Isolation is `READ COMMITTED` so a request that waited on a lock sees the latest committed rows.

## Session lifecycle
anonymous (CSRF only) → **login**: clear, set `user_id`, rotate (new id, `expires_at = now + 24 h`) → no request ever changes
`expires_at` or re-issues the cookie → logout / expiry / deactivation delete the row. Cookie `Expires` equals the DB deadline.

## Permission flow
OWNER (owns the document) · DOWNLOAD (active grant) · VIEW (active grant) · none. VIEW → preview only. DOWNLOAD → preview + download.
Only OWNER may replace, edit metadata, delete, restore, share, change permissions, read versions and the document audit log. Delete requires current-password confirmation; it hides a document from shared recipients and keeps it recoverable for seven days. The hourly purge removes all stored object versions after that window while retaining metadata and the append-only audit chain.
Administrators have **no** shortcut in `policy.py`; admin endpoints return metadata only.

## Modification authorization flow
authenticate → load document by UUID (`SELECT … FOR UPDATE`) → `document.owner_id == current_user.id` else audit `UNAUTHORIZED_*` + 403 →
validate input → stage file → store under a NEW random key → one transaction (version row, pointer update, audit) → commit.
On any failure: roll back, delete the new object, previous version untouched.

## File integrity
On every view / download / integrity check / restore: copy the stored object to a private temp file, compute SHA-256 and size, compare with
the version row. Mismatch or missing object → `DOCUMENT_INTEGRITY_FAILURE` event (the owner/admin notification: visible in the owner's audit
history and on the admin dashboard) and HTTP 409; nothing is sent. Large files use chunked hashing on disk, never whole-file memory.
*The checksum lives in the database next to the file reference; an attacker with write access to both could change both.
The audit event recording each version's checksum at upload time (HMAC-chained) is the independent reference.*

## Revocation
Revocation commits `is_active = false` under an exclusive row lock. Every view/download re-reads the grant (no caching), and re-checks it
**after** integrity verification and immediately before releasing bytes, taking a shared lock so it waits for an in-flight revocation to commit.
Lock order is always **document row → permission row → audit chain row** (a real deadlock was found and fixed in testing).
*Already-streaming responses:* once headers are sent the bytes come from a local verified temp file and finish (≤ 25 MB). Strict mid-stream
termination would need a streaming proxy with a revocation channel; not implemented, and ordinary permission checks cannot provide it.

## Audit chain
`entry_hash = HMAC-SHA256(secret, prev_hash | canonical_json(uuid, sequence, actor, action, status, document, version, created_at, metadata))`.
Writers lock the single `audit_chain_state` row, so the chain is serial. Verification walks entries by `sequence` and detects edits, deletions,
reordering and forged inserts; the chain head in `audit_chain_state` and external anchors (`flask audit-anchor`) detect tail truncation and full rebuilds.
Successful view = authorised + integrity-verified + about to send; repeats by the same user for the same version within 30 s count once.
