"""Private object storage. Objects are write-once under random keys and never publicly addressable."""
import os
import re
import secrets
import shutil
import tempfile

from flask import current_app

KEY_RE = re.compile(r"^v1/[0-9a-f]{48}$")


def new_storage_key() -> str:
    return f"v1/{secrets.token_hex(24)}"


class StorageError(Exception):
    pass


class LocalStorage:
    """Development/test backend. The directory must be outside any web-served path."""

    def __init__(self, root: str):
        self.root = os.path.realpath(root)
        os.makedirs(self.root, mode=0o700, exist_ok=True)

    def _path(self, key: str) -> str:
        if not KEY_RE.match(key):  # path traversal prevention: only our own key format is accepted
            raise StorageError("invalid storage key")
        path = os.path.realpath(os.path.join(self.root, key))
        if os.path.commonpath([self.root, path]) != self.root:
            raise StorageError("invalid storage key")
        return path

    def put_file(self, key: str, src_path: str) -> None:
        dest = self._path(key)
        os.makedirs(os.path.dirname(dest), mode=0o700, exist_ok=True)
        if os.path.exists(dest):
            raise StorageError("object already exists; objects are never overwritten")
        tmp = dest + ".part"
        shutil.copyfile(src_path, tmp)
        os.replace(tmp, dest)

    def get_to_path(self, key: str, dest_path: str) -> None:
        src = self._path(key)
        if not os.path.exists(src):
            raise StorageError("object missing")
        shutil.copyfile(src, dest_path)

    def delete(self, key: str) -> None:
        try:
            os.remove(self._path(key))
        except FileNotFoundError:
            pass

    def exists(self, key: str) -> bool:
        return os.path.exists(self._path(key))


class S3Storage:
    """AWS S3 or Cloudflare R2 (set S3_ENDPOINT_URL). The bucket must have public access blocked."""

    def __init__(self, cfg):
        import boto3
        from botocore.config import Config

        self.bucket = cfg["S3_BUCKET"]
        self.client = boto3.client(
            "s3", endpoint_url=cfg.get("S3_ENDPOINT_URL"), region_name=cfg.get("S3_REGION"),
            aws_access_key_id=cfg["S3_ACCESS_KEY_ID"], aws_secret_access_key=cfg["S3_SECRET_ACCESS_KEY"],
            config=Config(signature_version="s3v4", retries={"max_attempts": 3}),
        )

    def _check(self, key):
        if not KEY_RE.match(key):
            raise StorageError("invalid storage key")

    def put_file(self, key, src_path):
        self._check(key)
        if self.exists(key):
            raise StorageError("object already exists; objects are never overwritten")
        self.client.upload_file(src_path, self.bucket, key)

    def get_to_path(self, key, dest_path):
        self._check(key)
        try:
            self.client.download_file(self.bucket, key, dest_path)
        except Exception as exc:
            raise StorageError("object missing or unreadable") from exc

    def delete(self, key):
        self._check(key)
        paginator = self.client.get_paginator("list_object_versions")
        versions = []
        for page in paginator.paginate(Bucket=self.bucket, Prefix=key):
            versions.extend(
                {"Key": item["Key"], "VersionId": item["VersionId"]}
                for item in page.get("Versions", []) + page.get("DeleteMarkers", [])
                if item["Key"] == key
            )
        for start in range(0, len(versions), 1000):
            result = self.client.delete_objects(Bucket=self.bucket, Delete={"Objects": versions[start:start + 1000]})
            if result.get("Errors"):
                raise StorageError("could not delete every object version")
        if not versions:
            self.client.delete_object(Bucket=self.bucket, Key=key)

    def exists(self, key):
        self._check(key)
        from botocore.exceptions import ClientError
        try:
            self.client.head_object(Bucket=self.bucket, Key=key)
            return True
        except ClientError:
            return False


def get_storage():
    cache = current_app.extensions.setdefault("tv_storage", {})
    if "backend" not in cache:
        cfg = current_app.config
        cache["backend"] = S3Storage(cfg) if cfg["STORAGE_BACKEND"] == "s3" else LocalStorage(cfg["LOCAL_STORAGE_PATH"])
    return cache["backend"]


def temp_path() -> str:
    fd, path = tempfile.mkstemp(prefix="tv_", suffix=".tmp")
    os.close(fd)
    os.chmod(path, 0o600)
    return path


def remove_quietly(path: str | None) -> None:
    if path:
        try:
            os.remove(path)
        except OSError:
            pass
