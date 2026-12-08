from sqlalchemy import select

from app.extensions import db
from app.models import DocumentPermission, User
from app.security import policy
from app.services import audit
from app.utils import ApiError, utcnow


def _recipient_by_uuid(doc, recipient_uuid):
    user = db.session.execute(select(User).where(User.uuid == recipient_uuid)).scalar_one_or_none()
    perm = None
    if user:
        perm_id = db.session.execute(select(DocumentPermission.id).where(
            DocumentPermission.document_id == doc.id, DocumentPermission.recipient_id == user.id,
            DocumentPermission.is_active.is_(True))).scalar()
        if perm_id is not None:
            perm = policy.lock_permission_row(perm_id, exclusive=True)
    if perm is None:
        raise ApiError(404, "NOT_FOUND", "That person does not have active access to this document.")
    return user, perm


def share(owner, doc, email: str, permission: str):
    recipient = db.session.execute(select(User).where(User.email == email)).scalar_one_or_none()
    if recipient is None or not recipient.is_active:
        raise ApiError(404, "RECIPIENT_NOT_FOUND", "No registered user has that email address.")
    if recipient.id == owner.id:
        raise ApiError(422, "CANNOT_SHARE_WITH_SELF", "You already own this document.")
    exists = db.session.execute(select(DocumentPermission.id).where(
        DocumentPermission.document_id == doc.id, DocumentPermission.recipient_id == recipient.id,
        DocumentPermission.is_active.is_(True))).first()
    if exists:
        raise ApiError(409, "ALREADY_SHARED", "This document is already shared with that person. Change their permission instead.")
    perm = DocumentPermission(document_id=doc.id, owner_id=owner.id, recipient_id=recipient.id, permission_type=permission)
    db.session.add(perm)
    audit.record("DOCUMENT_SHARE", actor=owner, document=doc, version=doc.current_version,
                 metadata={"recipient": recipient.uuid, "permission": permission})
    db.session.commit()
    return perm


def update_permission(owner, doc, recipient_uuid: str, permission: str):
    recipient, perm = _recipient_by_uuid(doc, recipient_uuid)
    old = perm.permission_type
    if old != permission:
        perm.permission_type = permission
        audit.record("DOCUMENT_PERMISSION_UPDATE", actor=owner, document=doc, version=doc.current_version,
                     metadata={"recipient": recipient.uuid, "from": old, "to": permission})
    db.session.commit()
    return perm


def revoke(owner, doc, recipient_uuid: str):
    recipient, perm = _recipient_by_uuid(doc, recipient_uuid)
    perm.is_active, perm.active_key, perm.revoked_at = False, None, utcnow()
    audit.record("DOCUMENT_ACCESS_REVOKE", actor=owner, document=doc, version=doc.current_version,
                 metadata={"recipient": recipient.uuid, "permission": perm.permission_type})
    db.session.commit()
