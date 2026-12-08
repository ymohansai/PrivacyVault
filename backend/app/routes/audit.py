import json

from flask import Blueprint
from sqlalchemy import desc, false, func, or_, select, true

from app.extensions import db
from app.models import AuditLog, User
from app.schemas.documents import AuditQuerySchema
from app.security import policy
from app.security.auth import admin_required, current_user, login_required
from app.services import audit
from app.services.serializers import page_meta, user_brief
from app.routes.helpers import day_end, day_start, like, load_query
from app.utils import iso, ok

bp = Blueprint("audit", __name__, url_prefix="/api/v1")

_USER_STATUS_FILTERS = {
    "ADMIN_USER_DEACTIVATED": "deactivated",
    "ADMIN_USER_REACTIVATED": "reactivated",
}
_MY_ACTIVITY_EXCLUDED_ACTIONS = (
    "SESSION_EXPIRED_ACCESS_ATTEMPT", "PROFILE_UPDATE", "PASSWORD_CHANGE", "PASSWORD_CHANGE_FAILURE",
)


def entry_dict(e: AuditLog) -> dict:
    metadata = json.loads(e.event_metadata or "{}")
    if e.action == "ADMIN_USER_UPDATE":
        target_uuid = metadata.pop("target", None)
        target = db.session.execute(
            select(User.full_name, User.email).where(User.uuid == target_uuid)
        ).one_or_none() if isinstance(target_uuid, str) else None
        metadata["user_name"] = target.full_name if target else "Unknown user"
        if target:
            metadata["user_email"] = target.email

        changes = metadata.pop("changes", {})
        active_change = changes.get("is_active", {})
        if "to" in active_change:
            if active_change["to"] is False:
                metadata["account_status"] = "Deactivated"
            elif active_change.get("from") is False:
                metadata["account_status"] = "Reactivated"
            else:
                metadata["account_status"] = "Activated"
        elif "role" in changes:
            role_change = changes["role"]
            metadata["role_change"] = f'{role_change["from"]} to {role_change["to"]}'

    recipient_uuid = metadata.get("recipient")
    if (
        e.action in {"DOCUMENT_SHARE", "DOCUMENT_PERMISSION_UPDATE", "DOCUMENT_ACCESS_REVOKE"}
        and isinstance(recipient_uuid, str)
    ):
        recipient = db.session.execute(
            select(User.full_name, User.email).where(User.uuid == recipient_uuid)
        ).one_or_none()
        if recipient:
            metadata["recipient_name"] = recipient.full_name
            metadata["recipient_email"] = recipient.email

    return {
        "id": e.uuid, "action": e.action, "status": e.status, "created_at": iso(e.created_at),
        "actor": user_brief(e.actor),
        "document": {"id": e.document.uuid, "title": e.document.title} if e.document else None,
        "version_number": e.version.version_number if e.version else None,
        "metadata": metadata,
        # Per-entry check: recompute the HMAC of this entry from its own stored link and fields.
        "integrity": "valid" if audit.entry_hash_matches(e) else "invalid",
    }


def filtered_query(f, base):
    q = base
    if f["action"]:
        status_filter = _USER_STATUS_FILTERS.get(f["action"])
        if status_filter:
            active_from = func.json_extract(AuditLog.event_metadata, "$.changes.is_active.from")
            active_to = func.json_extract(AuditLog.event_metadata, "$.changes.is_active.to")
            q = q.where(AuditLog.action == "ADMIN_USER_UPDATE")
            if status_filter == "deactivated":
                q = q.where(active_to == false())
            else:
                q = q.where(active_from == false(), active_to == true())
        else:
            q = q.where(AuditLog.action == f["action"])
    if f["status"]:
        q = q.where(AuditLog.status == f["status"])
    if f["date_from"]:
        q = q.where(AuditLog.created_at >= day_start(f["date_from"]))
    if f["date_to"]:
        q = q.where(AuditLog.created_at <= day_end(f["date_to"]))
    if f["q"]:
        actor_ids = select(User.id).where(or_(User.email.ilike(like(f["q"]), escape="\\"),
                                              User.full_name.ilike(like(f["q"]), escape="\\")))
        q = q.where(or_(AuditLog.action.ilike(like(f["q"]), escape="\\"), AuditLog.actor_id.in_(actor_ids)))
    return q


def page(f, q):
    total = db.session.execute(select(func.count()).select_from(q.order_by(None).subquery())).scalar()
    rows = db.session.execute(q.order_by(desc(AuditLog.sequence)).limit(f["per_page"])
                              .offset((f["page"] - 1) * f["per_page"])).scalars().all()
    return {"items": [entry_dict(e) for e in rows], "meta": page_meta(f["page"], f["per_page"], total)}


@bp.get("/audit/documents/<document_uuid>")
@login_required
def document_audit(document_uuid):
    """Owners only. Recipients never get audit access just because they can view a document."""
    doc = policy.require_owner(current_user(), document_uuid, "UNAUTHORIZED_DOCUMENT_ACCESS",
                               lock_document=False, include_deleted=True)
    f = load_query(AuditQuerySchema)
    return ok(page(f, filtered_query(f, select(AuditLog).where(AuditLog.document_id == doc.id))))


@bp.get("/audit/me")
@login_required
def my_activity():
    f = load_query(AuditQuerySchema)
    base = select(AuditLog).where(
        AuditLog.actor_id == current_user().id,
        ~AuditLog.action.in_(_MY_ACTIVITY_EXCLUDED_ACTIONS),
    )
    return ok(page(f, filtered_query(f, base)))


@bp.get("/audit/verify")
@admin_required
def verify():
    return ok(audit.verify_chain())
