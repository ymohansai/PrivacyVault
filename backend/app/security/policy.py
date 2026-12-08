"""Central authorization. Every document route goes through here; ownership is compared on the server using the
authenticated user's internal ID. There is deliberately NO administrator shortcut: admins get no document access."""
from flask import request
from sqlalchemy import select

from app.extensions import db
from app.models import Document, DocumentPermission, User
from app.services import audit
from app.utils import ApiError

OWNER, DOWNLOAD, VIEW = "OWNER", "DOWNLOAD", "VIEW"
RANK = {VIEW: 1, DOWNLOAD: 2, OWNER: 3}


def load_document(document_uuid: str, *, lock: bool = False, include_deleted: bool = False) -> Document:
    q = select(Document).where(Document.uuid == document_uuid)
    if not include_deleted:
        q = q.where(Document.is_deleted.is_(False))
    if lock:
        q = q.with_for_update()
    doc = db.session.execute(q).scalar_one_or_none()
    if doc is None:
        raise ApiError(404, "NOT_FOUND", "Document not found.")
    return doc


def active_permission(doc: Document, user: User, *, lock: bool = False) -> DocumentPermission | None:
    q = select(DocumentPermission.id).where(
        DocumentPermission.document_id == doc.id, DocumentPermission.recipient_id == user.id,
        DocumentPermission.is_active.is_(True),
    )
    perm_id = db.session.execute(q).scalar()          # non-locking lookup (fresh read, nothing cached)
    if perm_id is None:
        return None
    return lock_permission_row(perm_id, shared=lock) if lock else db.session.get(
        DocumentPermission, perm_id, populate_existing=True)


def lock_permission_row(perm_id: int, *, shared: bool = False, exclusive: bool = False):
    """Lock ONE permission row by primary key. Readers take a shared lock, revocation an exclusive one.
    Locking by primary key (never by secondary index) keeps lock order identical and avoids index deadlocks.
    Returns None if the grant was revoked meanwhile."""
    q = select(DocumentPermission).where(DocumentPermission.id == perm_id, DocumentPermission.is_active.is_(True))
    q = q.with_for_update() if exclusive else q.with_for_update(read=True)
    return db.session.execute(q.execution_options(populate_existing=True)).scalar_one_or_none()


def access_level(doc: Document, user: User, *, lock: bool = False) -> str | None:
    if doc.owner_id == user.id:
        return OWNER
    if lock:
        # LOCK ORDER (everywhere): document row -> permission row -> audit chain row.
        # Revocation holds the document row exclusively, so a reader taking the document row first (shared)
        # simply waits for the revocation to commit instead of deadlocking on the permission row.
        db.session.execute(select(Document.id).where(Document.id == doc.id).with_for_update(read=True))
    perm = active_permission(doc, user, lock=lock)  # fresh DB read on every call: no caching
    return perm.permission_type if perm else None


def authorize(user: User, document_uuid: str, minimum: str, denied_action: str, *,
              lock_document: bool = False, lock_permission: bool = False,
              include_deleted: bool = False) -> tuple[Document, str]:
    """Resolve the document and require `minimum`. On failure: audit one DENIED event, then HTTP 403."""
    doc = load_document(document_uuid, lock=lock_document, include_deleted=include_deleted)
    level = access_level(doc, user, lock=lock_permission)
    if level is None or RANK[level] < RANK[minimum]:
        audit.record_denied(denied_action, actor=user, document=doc, metadata={
            "required": minimum, "held": level or "NONE", "method": request.method,
        })
        msg = {OWNER: "Only the document owner can do this.", DOWNLOAD: "Your permission does not allow downloads."}.get(
            minimum, "You do not have access to this document.")
        raise ApiError(403, "FORBIDDEN", msg)
    return doc, level


def require_owner(user: User, document_uuid: str, denied_action: str, *, lock_document: bool = True,
                  include_deleted: bool = False) -> Document:
    return authorize(user, document_uuid, OWNER, denied_action, lock_document=lock_document,
                     include_deleted=include_deleted)[0]
