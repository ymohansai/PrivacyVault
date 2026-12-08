import pytest

from tests.conftest import pdf_bytes, share


class TestSharing:
    def test_owner_shares_and_recipient_sees_it(self, alice, bob, doc):
        share(alice, doc, bob, "VIEW")
        items = bob.get("/shared").get_json()["data"]["items"]
        assert len(items) == 1 and items[0]["id"] == doc and items[0]["role"] == "VIEW"
        assert items[0]["owner"]["email"] == alice.email
        assert "sha256" not in items[0]["current_version"]            # recipients don't get owner-only fields

    def test_recipient_can_view_inline(self, alice, bob, doc):
        share(alice, doc, bob, "VIEW")
        r = bob.get(f"/documents/{doc}/view")
        assert r.status_code == 200 and r.data.startswith(b"%PDF-")
        assert r.headers["Content-Type"].startswith("application/pdf")
        assert "attachment" not in r.headers.get("Content-Disposition", "")
        assert r.headers["X-Content-Type-Options"] == "nosniff" and "no-store" in r.headers["Cache-Control"]

    def test_view_permission_cannot_download(self, alice, bob, doc):
        share(alice, doc, bob, "VIEW")
        r = bob.get(f"/documents/{doc}/download")
        assert r.status_code == 403 and b"%PDF" not in r.data

    def test_download_permission_can_download_exact_bytes(self, alice, bob):
        content = pdf_bytes("exact-bytes", pad=5000)
        doc = alice.upload(content).get_json()["data"]["id"]
        share(alice, doc, bob, "DOWNLOAD")
        r = bob.get(f"/documents/{doc}/download")
        assert r.status_code == 200 and r.data == content
        assert "attachment" in r.headers["Content-Disposition"]
        assert bob.get(f"/documents/{doc}/view").status_code == 200   # DOWNLOAD includes preview

    def test_non_owner_cannot_share(self, alice, bob, carol, doc):
        share(alice, doc, bob, "DOWNLOAD")
        r = bob.call("POST", f"/documents/{doc}/share", json={"email": carol.email, "permission": "VIEW"})
        assert r.status_code == 403
        assert carol.get("/shared").get_json()["data"]["meta"]["total"] == 0

    def test_duplicate_active_share_rejected(self, alice, bob, doc):
        share(alice, doc, bob, "VIEW")
        r = alice.call("POST", f"/documents/{doc}/share", json={"email": bob.email, "permission": "DOWNLOAD"})
        assert r.status_code == 409 and r.get_json()["error"]["code"] == "ALREADY_SHARED"

    def test_cannot_share_with_self_or_unknown_user(self, alice, doc):
        r = alice.call("POST", f"/documents/{doc}/share", json={"email": alice.email, "permission": "VIEW"})
        assert r.status_code == 422 and r.get_json()["error"]["code"] == "CANNOT_SHARE_WITH_SELF"
        r = alice.call("POST", f"/documents/{doc}/share", json={"email": "ghost@example.com", "permission": "VIEW"})
        assert r.status_code == 404

    def test_invalid_permission_value_rejected(self, alice, bob, doc):
        for bad in ("OWNER", "ADMIN", "view"):
            r = alice.call("POST", f"/documents/{doc}/share", json={"email": bob.email, "permission": bad})
            assert r.status_code == 422

    def test_owner_updates_permission_level(self, alice, bob, doc):
        share(alice, doc, bob, "VIEW")
        assert bob.get(f"/documents/{doc}/download").status_code == 403
        r = alice.call("PATCH", f"/documents/{doc}/permissions/{bob.uuid}", json={"permission": "DOWNLOAD"})
        assert r.status_code == 200 and r.get_json()["data"]["permission"] == "DOWNLOAD"
        assert bob.get(f"/documents/{doc}/download").status_code == 200

    def test_owner_lists_permissions_recipients_cannot(self, alice, bob, doc):
        share(alice, doc, bob, "VIEW")
        perms = alice.get(f"/documents/{doc}/permissions").get_json()["data"]["items"]
        assert perms[0]["recipient"]["email"] == bob.email
        assert bob.get(f"/documents/{doc}/permissions").status_code == 403
        assert "permissions" not in bob.get(f"/documents/{doc}").get_json()["data"]

    def test_unsupported_preview_type_returns_415(self, alice, bob):
        import io, zipfile
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("word/document.xml", "<x/>")
        doc = alice.upload(buf.getvalue(), filename="memo.docx").get_json()["data"]["id"]
        share(alice, doc, bob, "VIEW")
        assert bob.get(f"/documents/{doc}/view").status_code == 415
        assert bob.get(f"/documents/{doc}/download").status_code == 403
