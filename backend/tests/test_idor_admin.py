import uuid

import pytest

from app.extensions import db
from app.models import User
from tests.conftest import PASSWORD, audit_actions, make_user, pdf_bytes, share


class TestIdor:
    def test_user_cannot_access_another_users_private_document(self, app, alice, carol, doc):
        for url in (f"/documents/{doc}", f"/documents/{doc}/view", f"/documents/{doc}/download",
                    f"/documents/{doc}/integrity", f"/documents/{doc}/versions", f"/documents/{doc}/permissions",
                    f"/audit/documents/{doc}"):
            assert carol.get(url).status_code == 403, url
        assert carol.get("/shared").get_json()["data"]["meta"]["total"] == 0
        assert carol.get("/documents").get_json()["data"]["meta"]["total"] == 0
        acts = audit_actions(app, doc)
        assert acts.count("UNAUTHORIZED_DOCUMENT_ACCESS:DENIED") == 7        # one event per attempt, none missing

    def test_guessing_or_changing_a_uuid_grants_nothing(self, alice, carol, doc):
        mangled = doc[:-1] + ("0" if doc[-1] != "0" else "1")
        assert carol.get(f"/documents/{mangled}").status_code == 404
        assert carol.get(f"/documents/{uuid.uuid4()}/view").status_code == 404
        assert carol.get("/documents/1").status_code == 404                  # internal sequential IDs are meaningless
        assert carol.get("/documents/1/view").status_code == 404

    def test_sharing_one_document_does_not_expose_others(self, alice, bob, doc):
        other = alice.upload(pdf_bytes("secret-two")).get_json()["data"]["id"]
        share(alice, doc, bob, "DOWNLOAD")
        assert bob.get(f"/documents/{other}/download").status_code == 403
        assert bob.get(f"/documents/{doc}/download").status_code == 200

    def test_direct_api_calls_get_the_same_enforcement(self, app, alice, bob, doc):
        """Hit the endpoints directly with a raw client, bypassing anything the UI would hide."""
        share(alice, doc, bob, "VIEW")
        raw = bob.c
        tok = bob.csrf_token
        r = raw.delete(f"/api/v1/documents/{doc}", headers={"X-CSRFToken": tok})
        assert r.status_code == 403
        r = raw.put(f"/api/v1/documents/{doc}", headers={"X-CSRFToken": tok},
                    data={"file": (__import__("io").BytesIO(pdf_bytes("x")), "x.pdf")}, content_type="multipart/form-data")
        assert r.status_code == 403
        r = raw.delete(f"/api/v1/documents/{doc}")                       # and without CSRF it never reaches the app
        assert r.status_code == 403 and r.get_json()["error"]["code"] == "CSRF_FAILED"


class TestAdmin:
    def test_document_summary_counts_shares_and_recoverable_trash(self, alice, bob, doc):
        share(alice, doc, bob, "VIEW")
        before = alice.get("/documents/summary").get_json()["data"]
        assert before == {"shared_by_me": 1, "trashed_documents": 0}

        assert alice.call("DELETE", f"/documents/{doc}", json={"password": PASSWORD}).status_code == 200
        after = alice.get("/documents/summary").get_json()["data"]
        assert after == {"shared_by_me": 0, "trashed_documents": 1}

    def test_dashboard_shows_real_counts_and_is_admin_only(self, app, alice, bob, admin, doc):
        share(alice, doc, bob, "VIEW")
        alice.call("DELETE", f"/documents/{doc}/permissions/{bob.uuid}")
        bob.call("DELETE", f"/documents/{doc}")                              # unauthorized attempt
        assert alice.get("/admin/dashboard").status_code == 403
        d = admin.get("/admin/dashboard").get_json()["data"]
        assert d["total_users"] == 3 and d["active_users"] == 3 and d["total_documents"] == 1
        assert d["shared_documents"] == 0 and d["revoked_permissions"] == 1
        assert d["unauthorized_modification_attempts"] == 1 and d["integrity_failures"] == 0
        assert d["audit_integrity"]["valid"] is True
        assert any(e["action"] == "UNAUTHORIZED_DOCUMENT_DELETION" for e in d["recent_security_events"])
        assert any(e["action"] == "LOGIN" for e in d["recent_logins"])

    def test_dashboard_reports_integrity_failures_and_broken_chain(self, app, alice, admin, doc):
        from app.models import DocumentVersion
        from app.services.storage import get_storage
        with app.app_context():
            key = db.session.query(DocumentVersion.storage_key).scalar()
            open(get_storage()._path(key), "ab").write(b"x")
        alice.get(f"/documents/{doc}/view")
        assert admin.get("/admin/integrity-failures").get_json()["data"]["meta"]["total"] == 1
        assert admin.get("/admin/dashboard").get_json()["data"]["integrity_failures"] == 1
        from sqlalchemy import text
        with app.app_context():
            db.session.execute(text("UPDATE audit_logs SET status='DENIED' WHERE action='DOCUMENT_UPLOAD'")); db.session.commit()
        assert admin.get("/admin/dashboard").get_json()["data"]["audit_integrity"]["valid"] is False

    def test_users_listing_search_and_no_role_changes(self, app, alice, admin):
        items = admin.get("/admin/users?q=alice").get_json()["data"]["items"]
        assert [u["email"] for u in items] == [alice.email]
        r = admin.call("PATCH", f"/admin/users/{alice.uuid}", json={"role": "ADMIN"})
        assert r.status_code == 422
        assert alice.get("/admin/dashboard").status_code == 403
        assert not any(action.startswith("ADMIN_USER_UPDATE:") for action in audit_actions(app))

    def test_admin_can_view_user_details_and_actor_activity(self, alice, admin):
        details = admin.get(f"/admin/users/{alice.uuid}")
        assert details.status_code == 200
        assert details.get_json()["data"]["email"] == alice.email
        assert "password_hash" not in details.get_json()["data"]

        activity = admin.get(f"/admin/users/{alice.uuid}/activity").get_json()["data"]
        assert any(event["action"] == "LOGIN" for event in activity["items"])
        assert all(event["actor"]["email"] == alice.email for event in activity["items"])
        assert alice.get(f"/admin/users/{alice.uuid}").status_code == 403

    def test_users_cannot_promote_themselves(self, alice):
        assert alice.call("PATCH", f"/admin/users/{alice.uuid}", json={"role": "ADMIN"}).status_code == 403
        assert alice.get("/admin/dashboard").status_code == 403

    def test_admin_account_cannot_be_modified(self, app, admin):
        response = admin.call("PATCH", f"/admin/users/{admin.uuid}", json={"is_active": False})
        assert response.status_code == 409
        assert response.get_json()["error"]["code"] == "ADMIN_IMMUTABLE"
        with app.app_context():
            assert db.session.query(User).filter_by(uuid=admin.uuid).one().is_active is True

    def test_deactivation_ends_sessions_and_blocks_login(self, alice, admin):
        assert alice.get("/documents").status_code == 200
        assert admin.call("PATCH", f"/admin/users/{alice.uuid}", json={"is_active": False}).status_code == 200
        assert alice.get("/documents").status_code == 401
        alice.csrf_token = None                                  # her session (and CSRF token) no longer exist
        r = alice.login(email=alice.email)
        assert r.status_code == 403 and r.get_json()["error"]["code"] == "ACCOUNT_DISABLED"
        admin.call("PATCH", f"/admin/users/{alice.uuid}", json={"is_active": True})
        assert alice.login(email=alice.email).status_code == 200

    def test_admin_user_audit_details_resolve_the_target_and_status(self, app, alice, admin):
        assert admin.call("PATCH", f"/admin/users/{alice.uuid}", json={"is_active": False}).status_code == 200
        event = admin.get("/admin/audit-logs?action=ADMIN_USER_UPDATE").get_json()["data"]["items"][0]
        deactivated_filter = admin.get("/admin/audit-logs?action=ADMIN_USER_DEACTIVATED").get_json()["data"]

        with app.app_context():
            target = db.session.query(User).filter_by(uuid=alice.uuid).one()
            assert event["metadata"] == {
                "user_name": target.full_name,
                "user_email": target.email,
                "account_status": "Deactivated",
            }
        assert deactivated_filter["meta"]["total"] == 1
        assert deactivated_filter["items"][0]["metadata"]["account_status"] == "Deactivated"
        assert admin.get("/admin/audit-logs?action=ADMIN_USER_REACTIVATED").get_json()["data"]["meta"]["total"] == 0

        assert admin.call("PATCH", f"/admin/users/{alice.uuid}", json={"is_active": True}).status_code == 200
        reactivation = admin.get("/admin/audit-logs?action=ADMIN_USER_UPDATE").get_json()["data"]["items"][0]
        assert reactivation["metadata"]["account_status"] == "Reactivated"
        reactivated_filter = admin.get("/admin/audit-logs?action=ADMIN_USER_REACTIVATED").get_json()["data"]
        assert reactivated_filter["meta"]["total"] == 1
        assert reactivated_filter["items"][0]["metadata"]["account_status"] == "Reactivated"

    def test_invalid_admin_payloads(self, admin, alice):
        assert admin.call("PATCH", f"/admin/users/{alice.uuid}", json={"role": "SUPERUSER"}).status_code == 422
        assert admin.call("PATCH", f"/admin/users/{alice.uuid}", json={"password_hash": "x"}).status_code == 422
        assert admin.call("PATCH", f"/admin/users/{uuid.uuid4()}", json={"role": "USER"}).status_code == 422

    def test_only_one_admin_can_be_created(self, app, admin):
        from app.services.auth_service import register_user
        from app.utils import ApiError

        with app.app_context(), pytest.raises(ApiError) as error:
            register_user("another.admin@example.com", "Another Admin", "a-strong-password", role="ADMIN")
        assert error.value.code == "ADMIN_ALREADY_EXISTS"

    def test_admin_document_list_is_metadata_only(self, alice, admin, doc):
        body = admin.get("/admin/documents")
        item = body.get_json()["data"]["items"][0]
        assert item["title"] == "Board notes" and "storage_key" not in item and "sha256" not in item
        assert admin.get(f"/documents/{doc}/download").status_code == 403

    def test_audit_logs_and_security_events_views(self, alice, bob, admin, doc):
        bob.get(f"/documents/{doc}/view")                                  # denied
        logs = admin.get("/admin/audit-logs?per_page=5").get_json()["data"]
        assert logs["meta"]["total"] >= 4
        sec = admin.get("/admin/security-events").get_json()["data"]["items"]
        assert sec and all(e["status"] in ("DENIED", "FAILURE") for e in sec)
        assert admin.get("/admin/security-events?action=NOPE").get_json()["data"]["meta"]["total"] == 0
        for url in ("/admin/audit-logs", "/admin/security-events", "/admin/integrity-failures", "/admin/users", "/admin/documents"):
            assert alice.get(url).status_code == 403
