# Threat model

| Threat | Attack scenario | Mitigation | Test |
|---|---|---|---|
| Unauthorized modification | Recipient calls PUT/PATCH on the document with a script or Postman | `policy.require_owner` on every mutating route; 403; one `UNAUTHORIZED_*` audit event; no state change | `test_modification.py::test_recipient_gets_403_and_nothing_changes` |
| Unauthorized deletion | Recipient / stranger / admin sends DELETE | same; admin has no shortcut | `test_stranger_and_admin_cannot_modify_either` |
| Forged ownership | Body contains `owner_id`, `role: ADMIN`, `X-User-Id` | actor only from session; unknown body fields rejected (422) | `test_forged_owner_and_role_fields_are_rejected` |
| File replacement attack | Attacker swaps the stored object | per-version SHA-256; verify before serving; 409 + `DOCUMENT_INTEGRITY_FAILURE` | `test_tampered_file_is_detected_logged_and_never_served` |
| Checksum manipulation | Attacker edits file **and** checksum column | audit event stores the upload checksum under HMAC; `verify_chain` cross-checks every version's checksum against the audited value and flags a mismatch | `test_audit.py::test_rewriting_file_and_checksum_together_is_caught_by_the_audited_checksum` |
| Version tampering | Alter old version bytes before restore | restore verifies the source first; restore copies to a new key | `test_restore_verifies_source_integrity_first` |
| Interrupted replacement | Storage/audit fails mid-replace | new key, one transaction, cleanup, pointer unchanged | `test_failed_storage_keeps_previous_version`, `test_failure_after_storing_cleans_up_new_object_and_keeps_pointer` |
| IDOR | Change/guess UUIDs or use `/documents/1` | UUID-only API + authorization on every route | `test_idor_admin.py::TestIdor` |
| Session theft (XSS) | Script reads token | HttpOnly cookie; nothing in localStorage; CSP `default-src 'none'` on the API; React escapes output | `test_cookie_attributes`, frontend storage test |
| Session fixation / replay | Reuse pre-login or post-logout id | rotate on login; server row deleted on logout | `test_session_id_rotates_on_login`, `test_logout_invalidates_server_side` |
| Eternal sessions | Keep a cookie alive by activity | fixed `expires_at`, never extended; server-enforced | `test_sessions.py` |
| CSRF | Cross-site form posts | CSRF token + SameSite=Lax | `TestCsrfAndHeaders` |
| Permission bypass | VIEW user calls download | level checked per request | `test_view_permission_cannot_download` |
| Revocation bypass | Use old link / session after revoke | no caching, DB re-check right before sending; lock order prevents deadlock | `test_revocation.py` (incl. race test) |
| Audit tampering | Edit / delete / reorder / insert rows | HMAC chain + sequence + chain head + external anchors | `test_audit.py::TestTamperDetection` |
| Upload abuse | Executables, polyglots, huge files, path tricks | allow-list, size cap, signature check, sanitised names, random keys, optional ClamAV | `TestUpload` |
| Credential stuffing / enumeration | Mass login attempts | Argon2id, per-IP and per-email limits, uniform errors + timing equalisation | `test_hardening.py` |
| Privilege escalation | Self-promotion to admin | role only changed by admins; unknown fields rejected | `test_users_cannot_promote_themselves` |

**Residual risks (not eliminated):** an attacker with DB write access **and** the HMAC key can rewrite the chain (mitigate with off-host anchors and key
separation); a compromised application server can read files while serving them; screenshots of previews; a downloaded copy is out of control;
`ClamAV`/`S3` paths are unexercised; denial of service beyond basic rate limits is out of scope.
