from datetime import timedelta

from sqlalchemy import select

from app.extensions import db
from app.models import AuditLog, Document, DocumentVersion
from app.services import audit
from app.services.document_service import purge_expired_documents
from app.services.storage import get_storage
from tests.conftest import PASSWORD, set_clock_to, share


def _delete(owner, document_id, password=PASSWORD):
    return owner.call("DELETE", f"/documents/{document_id}", json={"password": password})


def test_delete_requires_owner_password_and_hides_file_from_shared_users(app, alice, bob, doc):
    share(alice, doc, bob, "VIEW")
    assert _delete(alice, doc, "wrong-password").status_code == 403
    assert alice.get(f"/documents/{doc}").status_code == 200

    deleted = _delete(alice, doc)
    assert deleted.status_code == 200
    assert deleted.get_json()["data"]["restore_until"]
    assert bob.get(f"/documents/{doc}").status_code == 404
    assert bob.get("/shared").get_json()["data"]["meta"]["total"] == 0

    with app.app_context():
        event = db.session.execute(
            select(AuditLog).where(AuditLog.action == "DOCUMENT_DELETE_PASSWORD_FAILURE")
        ).scalar_one()
        assert "wrong-password" not in event.event_metadata
        document = db.session.execute(select(Document).where(Document.uuid == doc)).scalar_one()
        assert document.is_deleted and document.purged_at is None


def test_owner_can_restore_within_seven_days_and_shared_access_returns(alice, bob, doc):
    share(alice, doc, bob, "DOWNLOAD")
    assert _delete(alice, doc).status_code == 200
    trash = alice.get("/documents/trash").get_json()["data"]["items"]
    assert len(trash) == 1 and trash[0]["id"] == doc
    assert bob.call("POST", f"/documents/{doc}/restore").status_code == 404

    assert alice.call("POST", f"/documents/{doc}/restore").status_code == 200
    assert alice.get("/documents/trash").get_json()["data"]["meta"]["total"] == 0
    assert bob.get(f"/documents/{doc}").status_code == 200
    actions = [item["action"] for item in alice.get("/audit/me").get_json()["data"]["items"]]
    assert "DOCUMENT_DELETE" in actions and "DOCUMENT_RESTORE" in actions


def test_expired_document_is_permanently_purged_and_audit_is_retained(app, alice, admin, doc):
    assert _delete(alice, doc).status_code == 200
    with app.app_context():
        document = db.session.execute(select(Document).where(Document.uuid == doc)).scalar_one()
        version = db.session.execute(
            select(DocumentVersion).where(DocumentVersion.document_id == document.id)
        ).scalar_one()
        key = version.storage_key
        set_clock_to(document.deleted_at + timedelta(days=8))
        assert purge_expired_documents() == 1
        assert not get_storage().exists(key)
        assert document.purged_at is not None
        assert audit.verify_chain()["valid"]

    alice.csrf_token = None
    admin.csrf_token = None
    assert alice.login(email=alice.email, password=PASSWORD).status_code == 200
    assert admin.login(email=admin.email, password=PASSWORD).status_code == 200
    assert alice.get("/documents/trash").get_json()["data"]["meta"]["total"] == 0
    assert alice.call("POST", f"/documents/{doc}/restore").status_code == 404
    admin_docs = admin.get("/admin/documents").get_json()["data"]["items"]
    assert next(item for item in admin_docs if item["id"] == doc)["purged"]
    audit_items = admin.get(f"/admin/documents/{doc}/audit").get_json()["data"]["items"]
    assert any(item["action"] == "DOCUMENT_PURGE" for item in audit_items)
