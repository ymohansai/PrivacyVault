"""Recipients (and strangers, and admins) must never be able to modify an original document."""
import pytest
from sqlalchemy import func, select

from app.extensions import db
from app.models import AuditLog, Document, DocumentVersion
from app.services.storage import get_storage
from tests.conftest import audit_actions, pdf_bytes, share


def _state(app, doc_uuid):
    with app.app_context():
        d = db.session.execute(select(Document).where(Document.uuid == doc_uuid)).scalar_one()
        versions = db.session.execute(select(DocumentVersion).where(DocumentVersion.document_id == d.id)
                                      .order_by(DocumentVersion.version_number)).scalars().all()
        return {"title": d.title, "description": d.description, "deleted": d.is_deleted, "current": d.current_version_id,
                "versions": [(v.id, v.sha256, v.storage_key) for v in versions]}


def _attempts(client, doc):
    other = pdf_bytes("attack")
    yield "replace", client.upload(other, path=f"/documents/{doc}", method="PUT")
    yield "metadata", client.call("PATCH", f"/documents/{doc}/metadata", json={"title": "pwned"})
    yield "rename", client.call("PATCH", f"/documents/{doc}/metadata", json={"description": "pwned"})
    yield "delete", client.call("DELETE", f"/documents/{doc}", json={"password": "Str0ng!Passphrase-42"})


@pytest.mark.parametrize("permission", ["VIEW", "DOWNLOAD"])
def test_recipient_gets_403_and_nothing_changes(app, alice, bob, doc, permission):
    share(alice, doc, bob, permission)
    before = _state(app, doc)
    for name, r in _attempts(bob, doc):
        assert r.status_code == 403, name
        assert "pwned" not in r.get_data(as_text=True) and "Traceback" not in r.get_data(as_text=True)
    assert _state(app, doc) == before                      # title, file, current version, versions: all unchanged


def test_recipient_cannot_restore_versions_or_change_permissions(app, alice, bob, carol, doc):
    alice.upload(pdf_bytes("v2"), path=f"/documents/{doc}", method="PUT")
    share(alice, doc, bob, "DOWNLOAD")
    versions = alice.get(f"/documents/{doc}/versions").get_json()["data"]["items"]
    old = [v for v in versions if v["version_number"] == 1][0]["id"]
    before = _state(app, doc)
    assert bob.call("POST", f"/documents/{doc}/versions/{old}/restore").status_code == 403
    assert bob.call("POST", f"/documents/{doc}/share", json={"email": carol.email, "permission": "VIEW"}).status_code == 403
    assert bob.call("PATCH", f"/documents/{doc}/permissions/{bob.uuid}", json={"permission": "DOWNLOAD"}).status_code == 403
    assert bob.call("DELETE", f"/documents/{doc}/permissions/{bob.uuid}").status_code == 403
    assert _state(app, doc) == before


def test_stranger_and_admin_cannot_modify_either(app, alice, carol, admin, doc):
    before = _state(app, doc)
    for who in (carol, admin):                              # administrators get no ownership rights
        for name, r in _attempts(who, doc):
            assert r.status_code == 403, (who.email, name)
        assert who.get(f"/documents/{doc}/view").status_code == 403
        assert who.get(f"/documents/{doc}/download").status_code == 403
    assert _state(app, doc) == before


def test_forged_owner_and_role_fields_are_rejected(app, bob, alice, doc):
    share(alice, doc, bob, "VIEW")
    r = bob.call("PATCH", f"/documents/{doc}/metadata", json={"title": "x", "owner_id": 1, "role": "ADMIN"})
    assert r.status_code == 403                             # authorisation happens before body parsing
    r = alice.call("PATCH", f"/documents/{doc}/metadata", json={"title": "x", "owner_id": 2})
    assert r.status_code == 422                             # even the owner can't submit an owner field
    r = bob.call("PATCH", f"/documents/{doc}/metadata?owner_id=1&user_id=1", json={"title": "x"})
    assert r.status_code == 403
    assert alice.get(f"/documents/{doc}").get_json()["data"]["owner"]["email"] == alice.email


def test_each_denied_attempt_audited_exactly_once(app, alice, bob, doc):
    share(alice, doc, bob, "VIEW")
    n_before = len(audit_actions(app, doc))
    assert bob.upload(pdf_bytes("z"), path=f"/documents/{doc}", method="PUT").status_code == 403
    assert bob.call("DELETE", f"/documents/{doc}", json={"password": "Str0ng!Passphrase-42"}).status_code == 403
    assert bob.call("PATCH", f"/documents/{doc}/metadata", json={"title": "t"}).status_code == 403
    new = audit_actions(app, doc)[n_before:]
    assert new == ["UNAUTHORIZED_DOCUMENT_MODIFICATION:DENIED", "UNAUTHORIZED_DOCUMENT_DELETION:DENIED",
                   "UNAUTHORIZED_DOCUMENT_MODIFICATION:DENIED"]


def test_owner_can_replace_creating_a_new_immutable_version(app, alice, doc):
    before = _state(app, doc)
    new_bytes = pdf_bytes("replacement", pad=100)
    r = alice.upload(new_bytes, filename="board-notes-v2.pdf", path=f"/documents/{doc}", method="PUT")
    assert r.status_code == 200
    after = _state(app, doc)
    assert len(after["versions"]) == 2 and after["versions"][0] == before["versions"][0]      # v1 untouched
    assert after["current"] != before["current"]
    v2 = r.get_json()["data"]["version"]
    assert v2["version_number"] == 2 and len(v2["sha256"]) == 64 and v2["sha256"] != before["versions"][0][1]
    assert after["versions"][1][2] != before["versions"][0][2]                                  # a NEW random storage key
    with app.app_context():                                  # old object still exists, byte for byte
        assert get_storage().exists(before["versions"][0][2])
    assert "DOCUMENT_REPLACE:SUCCESS" in audit_actions(app, doc)


def test_owner_can_edit_metadata_and_delete(app, alice, doc):
    r = alice.call("PATCH", f"/documents/{doc}/metadata", json={"title": "  Renamed ", "description": "Notes"})
    assert r.status_code == 200 and r.get_json()["data"]["title"] == "Renamed"
    assert alice.call("DELETE", f"/documents/{doc}", json={"password": "Str0ng!Passphrase-42"}).status_code == 200
    acts = audit_actions(app, doc)
    assert acts[-2:] == ["DOCUMENT_METADATA_UPDATE:SUCCESS", "DOCUMENT_DELETE:SUCCESS"]
    with app.app_context():                                  # file bytes remain available during the recovery period
        assert db.session.execute(select(func.count()).select_from(DocumentVersion)).scalar() == 1


def test_failed_storage_keeps_previous_version(app, alice, doc, monkeypatch):
    before = _state(app, doc)
    from app.services import storage
    monkeypatch.setattr(storage.LocalStorage, "put_file", lambda *a, **k: (_ for _ in ()).throw(OSError("disk full")))
    r = alice.upload(pdf_bytes("fail"), path=f"/documents/{doc}", method="PUT")
    assert r.status_code == 503 and r.get_json()["error"]["code"] == "STORAGE_ERROR"
    assert _state(app, doc) == before


def test_failure_after_storing_cleans_up_new_object_and_keeps_pointer(app, alice, doc, monkeypatch):
    before = _state(app, doc)
    from app.services import audit
    monkeypatch.setattr(audit, "record", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("audit down")))
    r = alice.upload(pdf_bytes("fail2"), path=f"/documents/{doc}", method="PUT")
    assert r.status_code == 500 and "audit down" not in r.get_data(as_text=True)
    assert _state(app, doc) == before
    import os
    with app.app_context():
        root = get_storage().root
        leftovers = [f for _, _, fs in os.walk(root) for f in fs]
    assert len(leftovers) == 1                              # only the original object remains


def test_tampered_file_is_detected_logged_and_never_served(app, alice, bob, doc):
    share(alice, doc, bob, "DOWNLOAD")
    key = _state(app, doc)["versions"][0][2]
    with app.app_context():
        path = get_storage()._path(key)
    with open(path, "ab") as fh:
        fh.write(b"EVIL")                                    # attacker alters the stored object
    for url in (f"/documents/{doc}/view", f"/documents/{doc}/download"):
        r = bob.get(url)
        assert r.status_code == 409 and r.get_json()["error"]["code"] == "INTEGRITY_FAILURE"
        assert b"EVIL" not in r.data and b"%PDF" not in r.data
    assert alice.get(f"/documents/{doc}/integrity").status_code == 409
    acts = audit_actions(app, doc)
    assert acts.count("DOCUMENT_INTEGRITY_FAILURE:FAILURE") == 3
    assert not any(a.startswith("DOCUMENT_VIEW") or a.startswith("DOCUMENT_DOWNLOAD") for a in acts)


def test_missing_object_is_an_integrity_failure(app, alice, doc):
    key = _state(app, doc)["versions"][0][2]
    with app.app_context():
        get_storage().delete(key)
    assert alice.get(f"/documents/{doc}/view").status_code == 409


def test_untampered_file_verifies(alice, doc):
    r = alice.get(f"/documents/{doc}/integrity")
    assert r.status_code == 200 and r.get_json()["data"]["status"] == "verified"
