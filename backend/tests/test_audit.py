import threading
from datetime import datetime, timedelta

import pytest
from sqlalchemy import text

from app.extensions import db
from app.models import AuditChainState, AuditLog, User
from app.services import audit
from tests.conftest import Api, audit_actions, make_user, pdf_bytes, set_clock_to, share


def verify(app):
    with app.app_context():
        return audit.verify_chain()


def _sql(app, statement, **params):
    with app.app_context():
        db.session.execute(text(statement), params)
        db.session.commit()


class TestEvents:
    def test_exactly_one_event_per_successful_action(self, app, alice, bob):
        alice.logout()
        alice.login(email=alice.email)
        doc = alice.upload(title="T").get_json()["data"]["id"]
        share(alice, doc, bob, "VIEW")
        alice.call("PATCH", f"/documents/{doc}/permissions/{bob.uuid}", json={"permission": "DOWNLOAD"})
        bob.get(f"/documents/{doc}/view")
        bob.get(f"/documents/{doc}/download")
        alice.upload(pdf_bytes("2"), path=f"/documents/{doc}", method="PUT")
        v1 = [v for v in alice.get(f"/documents/{doc}/versions").get_json()["data"]["items"] if v["version_number"] == 1][0]
        alice.call("POST", f"/documents/{doc}/versions/{v1['id']}/restore")
        alice.call("PATCH", f"/documents/{doc}/metadata", json={"title": "T2"})
        alice.call("DELETE", f"/documents/{doc}/permissions/{bob.uuid}")
        alice.call("DELETE", f"/documents/{doc}", json={"password": "Str0ng!Passphrase-42"})
        alice.logout()
        got = [a for a in audit_actions(app, doc)]
        assert got == [
            "DOCUMENT_UPLOAD:SUCCESS", "DOCUMENT_SHARE:SUCCESS", "DOCUMENT_PERMISSION_UPDATE:SUCCESS",
            "DOCUMENT_VIEW:SUCCESS", "DOCUMENT_DOWNLOAD:SUCCESS", "DOCUMENT_REPLACE:SUCCESS",
            "DOCUMENT_VERSION_RESTORE:SUCCESS", "DOCUMENT_METADATA_UPDATE:SUCCESS", "DOCUMENT_ACCESS_REVOKE:SUCCESS",
            "DOCUMENT_DELETE:SUCCESS"]
        allacts = audit_actions(app)
        assert allacts.count("LOGOUT:SUCCESS") == 2 and allacts.count("LOGIN:SUCCESS") >= 3

    def test_failed_requests_create_no_success_events(self, app, alice, doc):
        before = audit_actions(app)
        alice.upload(b"junk", filename="x.exe")
        alice.call("PATCH", f"/documents/{doc}/metadata", json={})
        alice.call("POST", f"/documents/{doc}/share", json={"email": "ghost@example.com", "permission": "VIEW"})
        assert audit_actions(app) == before

    def test_repeated_view_counts_once_within_window(self, app, alice, bob, doc):
        share(alice, doc, bob, "VIEW")
        for _ in range(5):                                  # e.g. a PDF viewer issuing repeated requests
            assert bob.get(f"/documents/{doc}/view").status_code == 200
        assert audit_actions(app, doc).count("DOCUMENT_VIEW:SUCCESS") == 1

    def test_view_counted_again_after_window(self, app, alice, doc):
        alice.get(f"/documents/{doc}/view")
        with app.app_context():
            app.config["AUDIT_VIEW_DEDUPE_SECONDS"] = 0
        try:
            alice.get(f"/documents/{doc}/view")
        finally:
            app.config["AUDIT_VIEW_DEDUPE_SECONDS"] = 30
        assert audit_actions(app, doc).count("DOCUMENT_VIEW:SUCCESS") == 2

    def test_denied_download_is_a_denied_event_not_a_download_event(self, app, alice, bob, doc):
        share(alice, doc, bob, "VIEW")
        bob.get(f"/documents/{doc}/download")
        acts = audit_actions(app, doc)
        assert "UNAUTHORIZED_DOCUMENT_ACCESS:DENIED" in acts and "DOCUMENT_DOWNLOAD:SUCCESS" not in acts

    def test_expired_session_access_attempt_is_audited_once(self, app, alice):
        from datetime import datetime
        # The fixture logged alice in "now"; jump past her 24h deadline.
        set_clock_to(datetime.utcnow() + timedelta(hours=25))
        r = alice.get("/documents")
        assert r.status_code == 401 and r.get_json()["error"]["code"] == "SESSION_EXPIRED"
        assert alice.get("/documents").get_json()["error"]["code"] == "AUTHENTICATION_REQUIRED"
        assert audit_actions(app).count("SESSION_EXPIRED_ACCESS_ATTEMPT:DENIED") == 1

    def test_no_secrets_in_audit_records(self, app, alice, doc):
        with app.app_context():
            blob = " ".join(f"{e.event_metadata}" for e in db.session.query(AuditLog))
        for needle in ("Str0ng", "argon2", "pv_session", "AUDIT_HMAC", "test-secret"):
            assert needle not in blob

    def test_metadata_keys_that_look_secret_are_dropped(self, app, alice):
        with app.app_context():
            user = db.session.query(User).first()
            e = audit.record("LOGIN", actor=user, metadata={"password": "hunter2", "ok": 1})
            db.session.commit()
            assert "hunter2" not in e.event_metadata and '"ok":1' in e.event_metadata


class TestAccessToAuditLogs:
    def test_my_activity_hides_profile_password_and_expired_session_events(self, app, alice):
        hidden_actions = {
            "SESSION_EXPIRED_ACCESS_ATTEMPT", "PROFILE_UPDATE", "PASSWORD_CHANGE", "PASSWORD_CHANGE_FAILURE",
        }
        with app.app_context():
            user = db.session.query(User).filter_by(uuid=alice.uuid).one()
            for action in hidden_actions:
                status = audit.FAILURE if action == "PASSWORD_CHANGE_FAILURE" else audit.SUCCESS
                audit.record(action, actor=user, status=status)
            db.session.commit()

        activity = alice.get("/audit/me").get_json()["data"]
        assert not hidden_actions.intersection(event["action"] for event in activity["items"])
        assert alice.get("/audit/me?action=PASSWORD_CHANGE").get_json()["data"]["meta"]["total"] == 0

    def test_owner_sees_document_history_with_integrity_status(self, alice, doc):
        alice.get(f"/documents/{doc}/view")
        data = alice.get(f"/audit/documents/{doc}").get_json()["data"]
        assert {e["action"] for e in data["items"]} == {"DOCUMENT_UPLOAD", "DOCUMENT_VIEW"}
        e = data["items"][0]
        assert e["integrity"] == "valid" and e["actor"]["email"] == alice.email and "sequence" not in e
        assert e["document"]["id"] == doc and e["status"] == "SUCCESS"

    def test_share_recipient_is_identified_in_owner_and_admin_audit_logs(self, alice, bob, admin, doc):
        share(alice, doc, bob, "VIEW")
        recipient = bob.me().get_json()["data"]["user"]

        owner_entry = alice.get(f"/audit/documents/{doc}?action=DOCUMENT_SHARE").get_json()["data"]["items"][0]
        admin_entry = admin.get("/admin/audit-logs?action=DOCUMENT_SHARE").get_json()["data"]["items"][0]
        for entry in (owner_entry, admin_entry):
            assert entry["metadata"]["recipient"] == bob.uuid
            assert entry["metadata"]["recipient_name"] == recipient["full_name"]
            assert entry["metadata"]["recipient_email"] == bob.email

    def test_filters_and_pagination(self, alice, doc):
        alice.call("PATCH", f"/documents/{doc}/metadata", json={"title": "X"})
        g = lambda qs: alice.get(f"/audit/documents/{doc}?{qs}").get_json()["data"]  # noqa: E731
        assert [e["action"] for e in g("action=DOCUMENT_METADATA_UPDATE")["items"]] == ["DOCUMENT_METADATA_UPDATE"]
        assert g("per_page=1")["meta"]["pages"] == 2
        assert g("q=alice")["meta"]["total"] == 2
        assert g("date_from=2999-01-01")["meta"]["total"] == 0

    def test_recipient_with_view_permission_gets_no_audit_access(self, alice, bob, doc):
        share(alice, doc, bob, "DOWNLOAD")
        assert bob.get(f"/audit/documents/{doc}").status_code == 403

    def test_strangers_and_unauthenticated_denied(self, carol, client, doc):
        assert carol.get(f"/audit/documents/{doc}").status_code == 403
        assert client.get(f"/api/v1/audit/documents/{doc}").status_code == 401

    def test_verify_endpoint_is_admin_only(self, alice, admin):
        assert alice.get("/audit/verify").status_code == 403
        assert admin.get("/audit/verify").status_code == 200

    @pytest.mark.parametrize("method", ["PUT", "PATCH", "DELETE", "POST"])
    def test_no_api_can_edit_or_delete_audit_entries(self, alice, admin, doc, method):
        for who in (alice, admin):
            for path in (f"/audit/documents/{doc}", "/audit/verify", "/admin/audit-logs", "/audit/some-entry-id"):
                r = who.call(method, path, json={})
                assert r.status_code in (404, 405)


class TestTamperDetection:
    def _history(self, alice, bob, doc):
        share(alice, doc, bob, "VIEW")
        bob.get(f"/documents/{doc}/view")
        alice.call("PATCH", f"/documents/{doc}/metadata", json={"title": "Renamed"})

    def test_intact_chain_verifies(self, app, alice, bob, doc):
        self._history(alice, bob, doc)
        r = verify(app)
        assert r["valid"] and r["checked"] >= 6 and r["first_invalid_sequence"] is None

    def test_modified_entry_detected(self, app, alice, bob, doc):
        self._history(alice, bob, doc)
        _sql(app, "UPDATE audit_logs SET metadata = :m WHERE sequence = 4", m='{"forged":1}')
        r = verify(app)
        assert not r["valid"] and r["first_invalid_sequence"] == 4 and "modified" in r["reason"]

    def test_modified_action_or_actor_detected(self, app, alice, bob, doc):
        self._history(alice, bob, doc)
        _sql(app, "UPDATE audit_logs SET action = 'DOCUMENT_VIEW' WHERE sequence = 4")
        assert not verify(app)["valid"]

    def test_deleted_middle_entry_detected(self, app, alice, bob, doc):
        self._history(alice, bob, doc)
        _sql(app, "DELETE FROM audit_logs WHERE sequence = 3")
        r = verify(app)
        assert not r["valid"] and r["first_invalid_sequence"] == 3

    def test_deleted_newest_entry_detected_via_chain_state(self, app, alice, bob, doc):
        self._history(alice, bob, doc)
        _sql(app, "DELETE FROM audit_logs ORDER BY sequence DESC LIMIT 1")
        r = verify(app)
        assert not r["valid"] and "removed" in r["reason"]

    def test_reordered_entries_detected(self, app, alice, bob, doc):
        self._history(alice, bob, doc)
        _sql(app, "UPDATE audit_logs SET sequence = 1000 WHERE sequence = 3")
        _sql(app, "UPDATE audit_logs SET sequence = 3 WHERE sequence = 4")
        _sql(app, "UPDATE audit_logs SET sequence = 4 WHERE sequence = 1000")
        assert not verify(app)["valid"]

    def test_inserted_forged_entry_detected(self, app, alice, doc):
        with app.app_context():
            last = db.session.query(AuditLog).order_by(AuditLog.sequence.desc()).first()
            forged = AuditLog(sequence=last.sequence + 1, actor_id=last.actor_id, action="DOCUMENT_DELETE", status="SUCCESS",
                              event_metadata="{}", created_at=last.created_at, prev_hash=last.entry_hash,
                              entry_hash="f" * 64)
            db.session.add(forged)
            db.session.commit()
        r = verify(app)
        assert not r["valid"]                                  # the attacker lacks the HMAC secret

    def test_entry_level_status_flags_a_tampered_row(self, app, alice, doc):
        _sql(app, "UPDATE audit_logs SET metadata = :m WHERE action = 'DOCUMENT_UPLOAD'", m='{"x":1}')
        items = alice.get(f"/audit/documents/{doc}").get_json()["data"]["items"]
        assert [e["integrity"] for e in items if e["action"] == "DOCUMENT_UPLOAD"] == ["invalid"]

    def test_external_anchor_detects_history_rewrite(self, app, alice, bob, doc):
        self._history(alice, bob, doc)
        with app.app_context():
            anchor = audit.write_anchor()
        assert verify(app)["anchors"] == {"checked": 1, "ok": True}
        # Attacker with DB write access AND the key rebuilds the chain consistently, changing history...
        with app.app_context():
            row = db.session.query(AuditLog).filter_by(sequence=anchor["sequence"]).one()
            row.entry_hash = "a" * 64
            chain = db.session.get(AuditChainState, "main")
            chain.latest_hash = "a" * 64
            db.session.commit()
        r = verify(app)
        assert not r["valid"]                                  # ...but the external anchor still disagrees

    def test_rewriting_file_and_checksum_together_is_caught_by_the_audited_checksum(self, app, alice, doc):
        """Attacker swaps the stored object AND the checksum column: the file now 'verifies', but the HMAC-chained
        upload event still records the original checksum, so chain verification flags it."""
        from app.models import DocumentVersion
        from app.services.storage import get_storage
        import hashlib
        evil = b"%PDF-1.4 evil replacement"
        with app.app_context():
            v = db.session.query(DocumentVersion).one()
            open(get_storage()._path(v.storage_key), "wb").write(evil)
            v.sha256, v.file_size = hashlib.sha256(evil).hexdigest(), len(evil)
            db.session.commit()
        assert alice.get(f"/documents/{doc}/integrity").status_code == 200      # per-file check alone is fooled
        r = verify(app)
        assert not r["valid"] and "checksum" in r["reason"]

    def test_anchor_cli(self, app, alice):
        out = app.test_cli_runner().invoke(args=["audit-anchor"])
        assert out.exit_code == 0 and '"sequence"' in out.output
        assert app.test_cli_runner().invoke(args=["audit-verify"]).exit_code == 0


def test_concurrent_audit_writes_preserve_chain_integrity(app, alice):
    def worker(n):
        with app.app_context():
            user = db.session.query(User).first()
            for i in range(5):
                audit.record("LOGIN", actor=user, metadata={"worker": n, "i": i})
                db.session.commit()

    threads = [threading.Thread(target=worker, args=(n,)) for n in range(8)]
    [t.start() for t in threads]; [t.join() for t in threads]
    r = verify(app)
    assert r["valid"], r
    with app.app_context():
        seqs = [s for (s,) in db.session.query(AuditLog.sequence).order_by(AuditLog.sequence)]
    assert seqs == list(range(1, len(seqs) + 1)) and len(seqs) >= 41     # contiguous, no duplicates
