"""Upload validation: size limit, allowed types, MIME + signature checks, filename sanitising, malware scan hook."""
import hashlib
import os
import re
import socket
import struct
import unicodedata
import zipfile

from flask import current_app

from app.services.storage import remove_quietly, temp_path
from app.utils import ApiError

CHUNK = 64 * 1024

# extension -> (canonical MIME, previewable inline in the browser)
ALLOWED = {
    "pdf": ("application/pdf", True),
    "png": ("image/png", True),
    "jpg": ("image/jpeg", True),
    "jpeg": ("image/jpeg", True),
    "txt": ("text/plain; charset=utf-8", True),
    "csv": ("text/csv; charset=utf-8", True),
    "docx": ("application/vnd.openxmlformats-officedocument.wordprocessingml.document", False),
    "xlsx": ("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", False),
    "pptx": ("application/vnd.openxmlformats-officedocument.presentationml.presentation", False),
}
OFFICE_MARKER = {"docx": "word/", "xlsx": "xl/", "pptx": "ppt/"}


def sanitize_filename(name: str) -> str:
    name = unicodedata.normalize("NFKC", name or "")
    name = name.replace("\\", "/").split("/")[-1]                       # drop any path component
    name = re.sub(r"[\x00-\x1f\x7f<>:\"|?*]", "", name).strip(" .")      # control chars + unsafe characters
    name = re.sub(r"\s+", " ", name)
    stem, dot, ext = name.rpartition(".")
    if not dot:
        stem, ext = name, ""
    stem = stem[:120] or "document"
    return f"{stem}.{ext.lower()[:10]}" if ext else stem


def extension_of(filename: str) -> str:
    return filename.rsplit(".", 1)[-1].lower() if "." in filename else ""


def is_previewable(extension: str) -> bool:
    return ALLOWED.get(extension, (None, False))[1]


def _signature_ok(ext: str, path: str) -> bool:
    with open(path, "rb") as fh:
        head = fh.read(8192)
    if ext == "pdf":
        return head.startswith(b"%PDF-")
    if ext == "png":
        return head.startswith(b"\x89PNG\r\n\x1a\n")
    if ext in ("jpg", "jpeg"):
        return head.startswith(b"\xff\xd8\xff")
    if ext in ("txt", "csv"):
        if b"\x00" in head:
            return False
        try:
            head.decode("utf-8")
        except UnicodeDecodeError as exc:
            if exc.start < len(head) - 4:  # tolerate a multi-byte char cut at the buffer edge
                return False
        return True
    if ext in OFFICE_MARKER:
        if not head.startswith(b"PK\x03\x04") or not zipfile.is_zipfile(path):
            return False
        with zipfile.ZipFile(path) as zf:  # names only: nothing is decompressed
            return any(n.startswith(OFFICE_MARKER[ext]) for n in zf.namelist()[:2000])
    return False


def scan_for_malware(path: str) -> None:
    """Optional ClamAV (clamd INSTREAM). Fails closed by default when configured but unreachable."""
    cfg = current_app.config
    if not cfg.get("CLAMAV_HOST"):
        return
    try:
        with socket.create_connection((cfg["CLAMAV_HOST"], cfg["CLAMAV_PORT"]), timeout=10) as s, open(path, "rb") as fh:
            s.sendall(b"zINSTREAM\0")
            while chunk := fh.read(CHUNK):
                s.sendall(struct.pack("!I", len(chunk)) + chunk)
            s.sendall(struct.pack("!I", 0))
            reply = s.recv(4096).decode(errors="replace")
    except OSError:
        if cfg["SCAN_FAIL_CLOSED"]:
            raise ApiError(503, "SCAN_UNAVAILABLE", "File scanning is unavailable. Try again later.")
        return
    if "FOUND" in reply:
        raise ApiError(422, "MALWARE_DETECTED", "This file was rejected by the malware scanner.")


class StagedUpload:
    """A validated upload copied to a private temp file, with size and SHA-256 computed while streaming."""

    def __init__(self, path, size, sha256, filename, extension, mime):
        self.path, self.size, self.sha256 = path, size, sha256
        self.filename, self.extension, self.mime = filename, extension, mime

    def cleanup(self):
        remove_quietly(self.path)


def stage_upload(file_storage) -> StagedUpload:
    if file_storage is None or not getattr(file_storage, "filename", ""):
        raise ApiError(422, "FILE_REQUIRED", "Choose a file to upload.")
    filename = sanitize_filename(file_storage.filename)
    ext = extension_of(filename)
    if ext not in ALLOWED:
        raise ApiError(422, "FILE_TYPE_NOT_ALLOWED", f"Allowed file types: {', '.join(sorted(ALLOWED))}.")
    limit = current_app.config["MAX_UPLOAD_BYTES"]
    path, size, digest = temp_path(), 0, hashlib.sha256()
    try:
        with open(path, "wb") as out:
            while chunk := file_storage.stream.read(CHUNK):
                size += len(chunk)
                if size > limit:
                    raise ApiError(413, "FILE_TOO_LARGE", f"Files can be at most {limit // (1024 * 1024)} MB.")
                digest.update(chunk)
                out.write(chunk)
        if size == 0:
            raise ApiError(422, "FILE_EMPTY", "The file is empty.")
        if not _signature_ok(ext, path):
            raise ApiError(422, "FILE_CONTENT_MISMATCH", "The file content does not match its extension.")
        scan_for_malware(path)
    except BaseException:
        remove_quietly(path)
        raise
    return StagedUpload(path, size, digest.hexdigest(), filename, ext, ALLOWED[ext][0])


def sha256_of_file(path: str) -> tuple[str, int]:
    digest, size = hashlib.sha256(), 0
    with open(path, "rb") as fh:
        while chunk := fh.read(CHUNK):
            digest.update(chunk)
            size += len(chunk)
    return digest.hexdigest(), size
