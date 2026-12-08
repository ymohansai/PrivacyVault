"""SHA-256 verification. A file is copied to a private temp file, fully verified, and only then released."""
import logging

from app.extensions import db
from app.models import DocumentVersion
from app.services import audit
from app.services.files import sha256_of_file
from app.services.storage import StorageError, get_storage, remove_quietly, temp_path
from app.utils import ApiError

log = logging.getLogger("privacyvault.integrity")


def _fail(version: DocumentVersion, actor, reason: str):
    """Record the failure as a security event and raise. The event is the owner/admin notification:
    it appears in the owner's document audit history and on the administrator dashboard."""
    audit.record("DOCUMENT_INTEGRITY_FAILURE", actor=actor, document=version.document, version=version,
                 status=audit.FAILURE, metadata={"reason": reason, "version_number": version.version_number})
    db.session.commit()
    log.critical("integrity failure document=%s version=%s reason=%s", version.document.uuid, version.uuid, reason)
    raise ApiError(409, "INTEGRITY_FAILURE", "This file failed its integrity check and cannot be served.")


def fetch_verified(version: DocumentVersion, actor) -> str:
    """Return a temp-file path holding the verified bytes. The caller must delete it."""
    path = temp_path()
    try:
        try:
            get_storage().get_to_path(version.storage_key, path)
        except StorageError:
            _fail(version, actor, "stored object missing or unreadable")
        digest, size = sha256_of_file(path)
        if digest != version.sha256 or size != version.file_size:
            _fail(version, actor, "checksum mismatch")
    except BaseException:
        remove_quietly(path)
        raise
    return path
