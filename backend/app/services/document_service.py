"""Document lifecycle. Every mutation: authorise -> validate -> store under a NEW key -> one DB transaction
(version row, current-version pointer, audit event) -> commit. Any failure removes the new object and leaves the
previous version untouched."""
import logging
from datetime import timedelta

from sqlalchemy import func, select

from app.extensions import db
from app.models import Document, DocumentVersion
from app.services import audit
from app.services.files import StagedUpload
from app.services.integrity import fetch_verified
from app.services.storage import get_storage, new_storage_key, remove_quietly
from app.utils import ApiError, utcnow

log = logging.getLogger("privacyvault.documents")
TRASH_RETENTION = timedelta(days=7)


def _store(staged_path: str) -> str:
    key = new_storage_key()
    try:
        get_storage().put_file(key, staged_path)
    except Exception as exc:
        log.exception("storage put failed")
        raise ApiError(503, "STORAGE_ERROR", "The file could not be stored. Nothing was changed.") from exc
    return key


def _discard(key: str):
    try:
        get_storage().delete(key)
    except Exception:
        log.exception("could not clean up object %s", key)


def create_document(user, title: str, staged: StagedUpload, description: str | None = None) -> Document:
    key = _store(staged.path)
    try:
        doc = Document(owner_id=user.id, title=title, description=description)
        db.session.add(doc)
        db.session.flush()
        version = DocumentVersion(
            document_id=doc.id, version_number=1, original_filename=staged.filename, extension=staged.extension,
            mime_type=staged.mime, file_size=staged.size, storage_key=key, sha256=staged.sha256,
            created_by=user.id, change_type="UPLOAD",
        )
        db.session.add(version)
        db.session.flush()
        doc.current_version_id = version.id
        audit.record("DOCUMENT_UPLOAD", actor=user, document=doc, version=version,
                     metadata={"filename": staged.filename, "size": staged.size, "sha256": staged.sha256})
        db.session.commit()
    except BaseException:
        db.session.rollback()
        _discard(key)
        raise
    return doc


def _next_version_number(doc: Document) -> int:
    return (db.session.execute(select(func.max(DocumentVersion.version_number)).where(
        DocumentVersion.document_id == doc.id)).scalar() or 0) + 1


def _add_version(user, doc, *, key, filename, ext, mime, size, sha256, change_type, action, extra_meta):
    """Create an immutable version row and switch the current pointer. Caller holds the document row lock."""
    version = DocumentVersion(
        document_id=doc.id, version_number=_next_version_number(doc), original_filename=filename, extension=ext,
        mime_type=mime, file_size=size, storage_key=key, sha256=sha256, created_by=user.id, change_type=change_type,
    )
    db.session.add(version)
    db.session.flush()
    previous = doc.current_version
    doc.current_version_id = version.id
    doc.updated_at = utcnow()
    audit.record(action, actor=user, document=doc, version=version, metadata={
        "filename": filename, "size": size, "sha256": sha256, "version_number": version.version_number,
        "previous_version_number": previous.version_number if previous else None, **extra_meta})
    return version


def replace_document(user, doc: Document, staged: StagedUpload):
    key = _store(staged.path)  # 1. new random key; the old object is never touched
    try:
        version = _add_version(user, doc, key=key, filename=staged.filename, ext=staged.extension, mime=staged.mime,
                               size=staged.size, sha256=staged.sha256, change_type="REPLACE",
                               action="DOCUMENT_REPLACE", extra_meta={})
        db.session.commit()
    except BaseException:
        db.session.rollback()  # pointer unchanged
        _discard(key)
        raise
    return version


def restore_version(user, doc: Document, source: DocumentVersion):
    """Restoring COPIES the old bytes to a new key and creates a NEW version; nothing is destroyed."""
    verified = fetch_verified(source, user)  # integrity-checks the source before anything is written
    key = None
    try:
        key = _store(verified)
        version = _add_version(user, doc, key=key, filename=source.original_filename, ext=source.extension,
                               mime=source.mime_type, size=source.file_size, sha256=source.sha256,
                               change_type="RESTORE", action="DOCUMENT_VERSION_RESTORE",
                               extra_meta={"restored_from_version": source.version_number})
        db.session.commit()
    except BaseException:
        db.session.rollback()
        if key:
            _discard(key)
        raise
    finally:
        remove_quietly(verified)
    return version


def update_metadata(user, doc: Document, changes: dict):
    before = {k: getattr(doc, k) for k in changes}
    changed = {k: v for k, v in changes.items() if before[k] != v}
    if changed:
        for k, v in changed.items():
            setattr(doc, k, v)
        doc.updated_at = utcnow()
        audit.record("DOCUMENT_METADATA_UPDATE", actor=user, document=doc, version=doc.current_version,
                     metadata={"fields": sorted(changed), **({"old_title": before["title"], "new_title": changed["title"]}
                                                             if "title" in changed else {})})
    db.session.commit()
    return doc


def delete_document(user, doc: Document):
    """Move the document to the owner's recoverable trash for seven days."""
    doc.is_deleted, doc.deleted_at = True, utcnow()
    audit.record("DOCUMENT_DELETE", actor=user, document=doc, version=doc.current_version, metadata={"title": doc.title})
    db.session.commit()


def restore_deleted_document(user, doc: Document):
    restore_until = doc.deleted_at + TRASH_RETENTION
    if utcnow() >= restore_until:
        raise ApiError(410, "RESTORE_EXPIRED", "The 7-day restore period has expired.")
    doc.is_deleted, doc.deleted_at = False, None
    doc.updated_at = utcnow()
    audit.record("DOCUMENT_RESTORE", actor=user, document=doc, version=doc.current_version,
                 metadata={"title": doc.title})
    db.session.commit()
    return doc


def purge_expired_documents(*, now=None, limit=100):
    """Permanently remove expired file bytes while retaining document and audit metadata."""
    now = now or utcnow()
    cutoff = now - TRASH_RETENTION
    ids = db.session.execute(
        select(Document.id)
        .where(
            Document.is_deleted.is_(True),
            Document.deleted_at <= cutoff,
            Document.purged_at.is_(None),
        )
        .order_by(Document.deleted_at, Document.id)
        .limit(limit)
    ).scalars().all()
    purged = 0

    for document_id in ids:
        doc = db.session.execute(
            select(Document).where(Document.id == document_id).with_for_update(skip_locked=True)
        ).scalar_one_or_none()
        if (doc is None or not doc.is_deleted or doc.purged_at is not None
                or doc.deleted_at is None or doc.deleted_at > cutoff):
            db.session.rollback()
            continue

        versions = db.session.execute(
            select(DocumentVersion).where(DocumentVersion.document_id == doc.id)
        ).scalars().all()
        try:
            for version in versions:
                get_storage().delete(version.storage_key)
            doc.purged_at = now
            audit.record("DOCUMENT_PURGE", actor=None, document=doc, version=doc.current_version,
                         metadata={"title": doc.title, "versions_purged": len(versions)})
            db.session.commit()
            purged += 1
        except Exception:
            db.session.rollback()
            log.exception("could not permanently purge expired document %s", doc.uuid)

    return purged
