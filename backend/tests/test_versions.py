from tests.conftest import audit_actions, pdf_bytes, share
from sqlalchemy import select
from app.extensions import db
from app.models import DocumentVersion
from app.services.storage import get_storage


def _replace(alice, doc, tag):
    r = alice.upload(pdf_bytes(tag), path=f"/documents/{doc}", method="PUT")
    assert r.status_code == 200
    return r.get_json()["data"]["version"]


def test_owner_lists_versions_newest_first_with_checksums(alice, doc):
    _replace(alice, doc, "two")
    items = alice.get(f"/documents/{doc}/versions").get_json()["data"]["items"]
    assert [v["version_number"] for v in items] == [2, 1]
    assert items[0]["is_current"] and not items[1]["is_current"]
    assert all(len(v["sha256"]) == 64 and "storage_key" not in v for v in items)


def test_recipients_cannot_see_version_history(alice, bob, doc):
    share(alice, doc, bob, "DOWNLOAD")
    v1 = alice.get(f"/documents/{doc}/versions").get_json()["data"]["items"][0]["id"]
    assert bob.get(f"/documents/{doc}/versions").status_code == 403
    assert bob.get(f"/documents/{doc}/versions/{v1}").status_code == 403


def test_recipients_always_get_the_current_version_only(alice, bob, doc):
    share(alice, doc, bob, "DOWNLOAD")
    _replace(alice, doc, "current-one")
    assert b"current-one" in bob.get(f"/documents/{doc}/download").data


def test_restore_creates_new_version_and_keeps_history(app, alice, doc):
    original = alice.get(f"/documents/{doc}/download").data
    _replace(alice, doc, "changed")
    v1 = [v for v in alice.get(f"/documents/{doc}/versions").get_json()["data"]["items"] if v["version_number"] == 1][0]
    r = alice.call("POST", f"/documents/{doc}/versions/{v1['id']}/restore")
    assert r.status_code == 201
    restored = r.get_json()["data"]["version"]
    assert restored["version_number"] == 3 and restored["change_type"] == "RESTORE" and restored["sha256"] == v1["sha256"]
    assert alice.get(f"/documents/{doc}/download").data == original        # content is back
    items = alice.get(f"/documents/{doc}/versions").get_json()["data"]["items"]
    assert [v["version_number"] for v in items] == [3, 2, 1]               # nothing destroyed
    with app.app_context():
        keys = [k for (k,) in db.session.execute(select(DocumentVersion.storage_key))]
        assert len(set(keys)) == 3 and all(get_storage().exists(k) for k in keys)   # every version has its own object
    assert audit_actions(app, doc).count("DOCUMENT_VERSION_RESTORE:SUCCESS") == 1


def test_restoring_the_current_version_is_rejected(alice, doc):
    cur = alice.get(f"/documents/{doc}/versions").get_json()["data"]["items"][0]["id"]
    assert alice.call("POST", f"/documents/{doc}/versions/{cur}/restore").status_code == 409


def test_restore_verifies_source_integrity_first(app, alice, doc):
    _replace(alice, doc, "two")
    v1 = [v for v in alice.get(f"/documents/{doc}/versions").get_json()["data"]["items"] if v["version_number"] == 1][0]
    with app.app_context():
        key = db.session.execute(select(DocumentVersion.storage_key).where(DocumentVersion.version_number == 1)).scalar()
        path = get_storage()._path(key)
    open(path, "ab").write(b"tamper")
    r = alice.call("POST", f"/documents/{doc}/versions/{v1['id']}/restore")
    assert r.status_code == 409
    assert len(alice.get(f"/documents/{doc}/versions").get_json()["data"]["items"]) == 2   # no new version created
    assert audit_actions(app, doc)[-1] == "DOCUMENT_INTEGRITY_FAILURE:FAILURE"


def test_version_from_another_document_is_not_reachable(alice, doc):
    other = alice.upload(pdf_bytes("other")).get_json()["data"]["id"]
    foreign = alice.get(f"/documents/{other}/versions").get_json()["data"]["items"][0]["id"]
    assert alice.get(f"/documents/{doc}/versions/{foreign}").status_code == 404
    assert alice.call("POST", f"/documents/{doc}/versions/{foreign}/restore").status_code == 404


def test_concurrent_replacements_get_unique_version_numbers(app, alice, doc):
    import threading
    results = []

    def worker(i):
        c = app.test_client()
        c.set_cookie("pv_session", alice.c.get_cookie("pv_session").value)
        from tests.conftest import Api
        api = Api(c)
        api.csrf_token = alice.csrf_token
        results.append(api.upload(pdf_bytes(f"t{i}"), path=f"/documents/{doc}", method="PUT").status_code)

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(4)]
    [t.start() for t in threads]; [t.join() for t in threads]
    assert results.count(200) == 4
    nums = sorted(v["version_number"] for v in alice.get(f"/documents/{doc}/versions").get_json()["data"]["items"])
    assert nums == [1, 2, 3, 4, 5]
