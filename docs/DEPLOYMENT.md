# Deployment guide (not yet performed)

**Do not claim it is live until you have run the checklist at the bottom against the real URLs.**

## Topology
`app.example.com` (static React build) and `api.example.com` (Flask) on the **same registrable domain**, so the `SameSite=Lax` session cookie is first-party.
(Different sites, e.g. `*.vercel.app` + `*.onrender.com`, will not carry the cookie. Use custom domains or put the API behind the same host path.)

## 1. Database
Managed MySQL 8, `utf8mb4`. Create the schema user with only that schema's privileges. Enable automated backups + point-in-time recovery.

## 2. Private storage
Create an **S3 or Cloudflare R2 bucket with public access blocked** and no public domain. Create an access key scoped to that bucket.
Enable **versioning** if available. The storage identity needs `s3:ListBucketVersions`, `s3:DeleteObjectVersion`, and `s3:DeleteObject` on the private bucket for permanent purges. Do not configure object-lock retention that prevents deletion after the 7-day recovery window. Set `STORAGE_BACKEND=s3`, `S3_BUCKET`, `S3_ACCESS_KEY_ID`, `S3_SECRET_ACCESS_KEY`, and `S3_ENDPOINT_URL` (R2).

## 3. Backend (Gunicorn; never `flask run`)
```
FLASK_ENV=production  SECRET_KEY=<64 hex>  AUDIT_HMAC_SECRET=<different 64 hex>
DATABASE_URL=mysql+pymysql://…?charset=utf8mb4   FRONTEND_ORIGINS=https://app.example.com
SESSION_COOKIE_SECURE=true  TRUSTED_PROXY_COUNT=1  RATELIMIT_STORAGE_URI=redis://…
SENTRY_DSN=… (optional; pip install sentry-sdk)
```
Release step: `flask db upgrade`. Start: `gunicorn -c gunicorn.conf.py run:app` (the Dockerfile does this). Health check: `GET /api/v1/health`.
Create the first and only admin once: `flask create-admin`. The command refuses to create another admin; the admin role and account status cannot be changed through the application. Terminate TLS at the platform; HSTS and secure cookies are enforced in production config.

## 4. Frontend
`cd frontend && VITE_API_URL=https://api.example.com/api/v1 npm run build` → deploy `dist/` (Vercel / Netlify / Cloudflare Pages; `vercel.json` and `_redirects` provide SPA fallback).

## 5. Scheduled jobs
- `flask cleanup-sessions` hourly (expired sessions are also purged opportunistically).
- `flask purge-expired-documents` hourly; permanently removes file objects 7 days after owner deletion. The Docker app profile includes this worker.
- `flask audit-anchor` hourly; copy the line **off the database host** (object-lock bucket / log service). `flask audit-verify` daily (exit code 1 = tampering → alert).

## 6. Backups, retention, monitoring
DB: daily snapshot + PITR, test a restore. Storage: bucket versioning; owners may restore deleted documents for 7 days. The purge job then permanently removes their file objects while retaining document metadata and audit history.
Audit rows are never deleted by the app. Logs are JSON on stdout; ship them and alert on `integrity failure` and `database lock conflict`.

## Go-live verification checklist
- [ ] `curl https://api…/api/v1/health` → ok;  response headers show HSTS, `nosniff`, CSP
- [ ] Register, sign in: cookie is `Secure; HttpOnly; SameSite=Lax` and expires in 24 h
- [ ] Upload → object appears in the bucket under `v1/<random>`; bucket URL is **not** publicly readable
- [ ] Share VIEW → recipient previews, download is 403; revoke → next request 403
- [ ] Tamper with a stored object in a staging bucket → 409 and an integrity event
- [ ] `flask audit-verify` passes; `/api/v1/audit/verify` passes as admin
- [ ] Rate limiting works across workers (Redis); restore-from-backup rehearsed
