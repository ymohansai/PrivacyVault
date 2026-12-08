# Development log (real events only; nothing fabricated)

**Prompts:** (1) the PrivacyVault master prompt (7 phases, Phase 1 first) plus a professional scrolling landing page with a 4-slide carousel;
(2) "I want the full project zip, not phase-wise."

## AI decisions that deserve human review
- Replaced Flask-Session with a custom DB session interface (Flask-Session's SQL backend slides expiry and creates tables outside migrations).
- 403 (not 404) for existing-but-forbidden documents, consistent with the spec's "recipients receive 403".
- Admins have no document access at all (no recovery procedure was built).

## Mistakes found and fixed (all caught by tests or browser checks)
| # | Mistake | How found |
|---|---|---|
| 1 | `import app.models` inside `create_app` shadowed `app` | first test run |
| 2 | Generated Alembic migrations had a circular FK created too early, undroppable indexes on downgrade, and a nameless unique constraint | migration cycle tests |
| 3 | A `before_request` hook reset the "session expired" flag | `test_server_rejects_session_after_24_hours` |
| 4 | Password policy missed e-mail names containing dots | test |
| 5 | Global rate limiter polluted later tests | test ordering failures |
| 6 | Duplicate version numbers under concurrent replace (REPEATABLE READ snapshot) | concurrency test → switched to READ COMMITTED |
| 7 | **InnoDB deadlock** between revoke (document→permission locks) and view (permission→document via FK check) | intermittent failure of the revoke race test; fixed with a fixed lock order and PK-based locking |
| 8 | Browser uploads sent JSON instead of multipart (axios converts FormData under a JSON default header) — **unit tests with mocks could not see it** | live Playwright run; regression unit test added |
| 9 | Mobile horizontal overflow (grid min-content; absolutely-positioned `sr-only` text escaping a scroll container) | browser check |
| 10 | Carousel could not select the last slide | browser check |
| 11 | Admin "unauthorized" page defaulted to a filter that hid real events | browser check |
Several failures were test mistakes rather than app bugs (stale CSRF token after logout, SQL `:1` bind syntax, wrong expected event counts).

## Test outcomes (executed in the build sandbox)
- Backend: **145 passed**, repeated 20+ times with no flakes after fix #7.
- Frontend: **18 passed**; production build succeeds.
- Live browser scenario (Playwright, gunicorn + MariaDB + built frontend): **23/23** checks — register, upload, share VIEW, recipient preview, direct-API 403s,
  upgrade to DOWNLOAD and download, replace, verify, restore, revoke, audit pages, admin dashboard / chain verification, non-admin redirect, mobile overflow.
- Not executed: real MySQL 8, S3/R2, ClamAV, Postman, any live deployment.
