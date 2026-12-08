import io

import pytest
from sqlalchemy import select

from app.extensions import db
from app.models import Document, DocumentVersion
from tests.conftest import pdf_bytes


class TestUpload:
    def test_successful_upload(self, alice, app):
        r = alice.upload(title="Q3 notes")
        assert r.status_code == 201
        d = r.get_json()["data"]
        assert d["title"] == "Q3 notes" and d["role"] == "OWNER"
        v = d["current_version"]
        assert v["version_number"] == 1 and len(v["sha256"]) == 64 and v["mime_type"] == "application/pdf"
        with app.app_context():
            ver = db.session.execute(select(DocumentVersion)).scalar_one()
            assert ver.sha256 == v["sha256"] and ver.storage_key.startswith("v1/")

    def test_public_responses_never_expose_internal_ids_or_storage_keys(self, alice, doc):
        body = alice.get(f"/documents/{doc}").get_data(as_text=True)
        assert "storage_key" not in body and "v1/" not in body
        d = alice.get(f"/documents/{doc}").get_json()["data"]
        assert "id" in d and isinstance(d["id"], str) and len(d["id"]) == 36
        assert "owner_id" not in d

    @pytest.mark.parametrize("name", ["evil.exe", "script.html", "page.svg", "noextension", "x.php"])
    def test_disallowed_types_rejected(self, alice, name):
        r = alice.upload(b"hello", filename=name)
        assert r.status_code == 422 and r.get_json()["error"]["code"] == "FILE_TYPE_NOT_ALLOWED"

    def test_oversized_file_rejected(self, alice, app):
        big = pdf_bytes("big", pad=app.config["MAX_UPLOAD_BYTES"])
        r = alice.upload(big)
        assert r.status_code in (413,) and r.get_json()["error"]["code"] in ("FILE_TOO_LARGE", "PAYLOAD_TOO_LARGE")

    def test_content_must_match_extension(self, alice):
        r = alice.upload(b"MZ\x90\x00 this is an executable", filename="invoice.pdf")
        assert r.status_code == 422 and r.get_json()["error"]["code"] == "FILE_CONTENT_MISMATCH"

    def test_empty_file_rejected(self, alice):
        assert alice.upload(b"", filename="a.pdf").status_code == 422

    def test_text_with_binary_content_rejected(self, alice):
        assert alice.upload(b"abc\x00\x01\x02", filename="a.txt").status_code == 422

    def test_office_file_must_be_a_real_zip_package(self, alice):
        assert alice.upload(b"not a zip", filename="a.docx").status_code == 422

    def test_filename_sanitised_and_path_traversal_neutralised(self, alice):
        r = alice.upload(filename="../../etc/pass<wd>.pdf")
        assert r.status_code == 201
        assert r.get_json()["data"]["current_version"]["filename"] == "passwd.pdf"

    def test_requires_authentication(self, client):
        assert client.get("/api/v1/documents").status_code == 401
        assert client.get("/api/v1/documents/00000000-0000-0000-0000-000000000000").status_code == 401

    def test_missing_file(self, alice):
        assert alice.call("POST", "/documents/upload", data={}, content_type="multipart/form-data").status_code == 422

    def test_malware_scanner_hook_blocks_infected_files(self, alice, monkeypatch):
        from app.services import files
        from app.utils import ApiError

        def infected(path):
            raise ApiError(422, "MALWARE_DETECTED", "rejected")

        monkeypatch.setattr(files, "scan_for_malware", infected)
        assert alice.upload().get_json()["error"]["code"] == "MALWARE_DETECTED"


class TestListing:
    def test_owner_lists_only_own_documents(self, alice, bob, doc):
        bob.upload(title="Bob's")
        items = alice.get("/documents").get_json()["data"]["items"]
        assert [i["title"] for i in items] == ["Board notes"]

    def test_search_filter_sort_paginate(self, alice):
        for i, (title, fname) in enumerate([("Alpha plan", "a.pdf"), ("Beta budget", "b.txt"), ("Gamma plan", "g.pdf")]):
            content = pdf_bytes(str(i)) if fname.endswith("pdf") else b"plain text"
            assert alice.upload(content, filename=fname, title=title).status_code == 201
        g = lambda qs: alice.get("/documents?" + qs).get_json()["data"]  # noqa: E731
        assert {i["title"] for i in g("q=plan")["items"]} == {"Alpha plan", "Gamma plan"}
        assert [i["title"] for i in g("type=txt")["items"]] == ["Beta budget"]
        assert [i["title"] for i in g("sort=title&order=asc")["items"]] == ["Alpha plan", "Beta budget", "Gamma plan"]
        page = g("per_page=2&page=2")
        assert len(page["items"]) == 1 and page["meta"]["total"] == 3 and page["meta"]["pages"] == 2
        assert g("date_from=2999-01-01")["meta"]["total"] == 0

    def test_search_treats_wildcards_literally(self, alice, doc):
        assert alice.get("/documents?q=%25").get_json()["data"]["meta"]["total"] == 0

    def test_invalid_query_rejected(self, alice):
        assert alice.get("/documents?per_page=9999").status_code == 422
        assert alice.get("/documents?sort=password").status_code == 422

    def test_deleted_documents_not_listed(self, alice, doc):
        assert alice.call("DELETE", f"/documents/{doc}", json={"password": "Str0ng!Passphrase-42"}).status_code == 200
        assert alice.get("/documents").get_json()["data"]["meta"]["total"] == 0
        assert alice.get(f"/documents/{doc}").status_code == 404
        trash = alice.get("/documents/trash").get_json()["data"]
        assert trash["meta"]["total"] == 1
        assert trash["items"][0]["id"] == doc and trash["items"][0]["restore_until"]
