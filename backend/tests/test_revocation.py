import threading

from tests.conftest import Api, audit_actions, share


def test_revocation_takes_effect_on_the_very_next_request(app, alice, bob, doc):
    share(alice, doc, bob, "DOWNLOAD")
    assert bob.get(f"/documents/{doc}/view").status_code == 200
    assert bob.get(f"/documents/{doc}/download").status_code == 200
    assert alice.call("DELETE", f"/documents/{doc}/permissions/{bob.uuid}").status_code == 200
    for url in (f"/documents/{doc}", f"/documents/{doc}/view", f"/documents/{doc}/download"):
        assert bob.get(url).status_code == 403                 # same UUID, same session, same URL: now refused
    assert bob.get("/shared").get_json()["data"]["meta"]["total"] == 0
    assert "DOCUMENT_ACCESS_REVOKE:SUCCESS" in audit_actions(app, doc)


def test_old_document_uuid_does_not_bypass_revocation(alice, bob, doc):
    share(alice, doc, bob, "VIEW")
    bob.get(f"/documents/{doc}/view")
    alice.call("DELETE", f"/documents/{doc}/permissions/{bob.uuid}")
    assert bob.get(f"/documents/{doc}/view").status_code == 403


def test_non_owner_cannot_revoke(app, alice, bob, carol, doc):
    share(alice, doc, bob, "VIEW")
    share(alice, doc, carol, "VIEW")
    assert bob.call("DELETE", f"/documents/{doc}/permissions/{carol.uuid}").status_code == 403
    assert carol.get(f"/documents/{doc}/view").status_code == 200
    assert "UNAUTHORIZED_PERMISSION_CHANGE:DENIED" in audit_actions(app, doc)


def test_revoking_unknown_recipient_returns_404(alice, carol, doc):
    assert alice.call("DELETE", f"/documents/{doc}/permissions/{carol.uuid}").status_code == 404


def test_can_share_again_after_revocation(alice, bob, doc):
    share(alice, doc, bob, "VIEW")
    alice.call("DELETE", f"/documents/{doc}/permissions/{bob.uuid}")
    share(alice, doc, bob, "DOWNLOAD")
    assert bob.get(f"/documents/{doc}/download").status_code == 200


def test_concurrent_revocation_and_access_never_serves_after_revoke_commit(app, alice, bob, doc):
    """Race many reads against a revocation: once revoke has returned, no later read may succeed."""
    share(alice, doc, bob, "VIEW")
    revoked = threading.Event()
    late_successes, errors = [], []

    def reader():
        c = app.test_client()
        c.set_cookie("pv_session", bob.c.get_cookie("pv_session").value)
        api = Api(c)
        for _ in range(15):
            was_revoked = revoked.is_set()                     # captured BEFORE the request starts
            code = api.get(f"/documents/{doc}/view").status_code
            if was_revoked and code == 200:
                late_successes.append(code)
            if code not in (200, 403):
                errors.append(code)

    threads = [threading.Thread(target=reader) for _ in range(3)]
    [t.start() for t in threads]
    resp = alice.call("DELETE", f"/documents/{doc}/permissions/{bob.uuid}")
    assert resp.status_code == 200, resp.get_json()
    revoked.set()
    [t.join() for t in threads]
    assert late_successes == [] and errors == []
