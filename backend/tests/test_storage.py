import pytest

from app.services.storage import S3Storage, StorageError


KEY = "v1/" + "a" * 48


class VersionPaginator:
    def __init__(self, pages):
        self.pages = pages

    def paginate(self, **kwargs):
        assert kwargs == {"Bucket": "private", "Prefix": KEY}
        return iter(self.pages)


class VersionedClient:
    def __init__(self, pages, delete_result=None):
        self.pages = pages
        self.delete_result = delete_result or {}
        self.deleted = []
        self.single_deletes = []

    def get_paginator(self, operation):
        assert operation == "list_object_versions"
        return VersionPaginator(self.pages)

    def delete_objects(self, **kwargs):
        self.deleted.extend(kwargs["Delete"]["Objects"])
        return self.delete_result

    def delete_object(self, **kwargs):
        self.single_deletes.append(kwargs)


def _storage(client):
    storage = S3Storage.__new__(S3Storage)
    storage.bucket = "private"
    storage.client = client
    return storage


def test_s3_purge_deletes_all_versions_and_delete_markers_for_exact_key():
    client = VersionedClient([
        {
            "Versions": [{"Key": KEY, "VersionId": "v1"}, {"Key": KEY + "x", "VersionId": "other"}],
            "DeleteMarkers": [{"Key": KEY, "VersionId": "marker"}],
        },
        {"Versions": [{"Key": KEY, "VersionId": "v2"}]},
    ])

    _storage(client).delete(KEY)

    assert client.deleted == [
        {"Key": KEY, "VersionId": "v1"},
        {"Key": KEY, "VersionId": "marker"},
        {"Key": KEY, "VersionId": "v2"},
    ]
    assert not client.single_deletes


def test_s3_purge_raises_when_version_deletion_reports_errors():
    client = VersionedClient(
        [{"Versions": [{"Key": KEY, "VersionId": "v1"}]}],
        delete_result={"Errors": [{"Key": KEY, "Code": "AccessDenied"}]},
    )

    with pytest.raises(StorageError):
        _storage(client).delete(KEY)
