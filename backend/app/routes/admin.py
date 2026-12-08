from flask import Blueprint
from sqlalchemy import delete, desc, func, or_, select

from app.extensions import db
from app.models import AuditLog, Document, DocumentPermission, DocumentVersion, User, UserSession
from app.models.user import ROLE_ADMIN
from app.routes.audit import entry_dict, filtered_query, page
from app.routes.helpers import like, load, load_query
from app.schemas.documents import AdminUsersQuerySchema, AdminUserUpdateSchema, AuditQuerySchema, ListQuerySchema
from app.security.auth import admin_required, current_user
from app.services import audit
from app.services.document_service import TRASH_RETENTION
from app.services.serializers import page_meta, user_brief
from app.utils import ApiError, iso, ok

bp = Blueprint("admin", __name__, url_prefix="/api/v1/admin")


def _count(q):
    return db.session.execute(select(func.count()).select_from(q.subquery())).scalar()


@bp.get("/dashboard")
@admin_required
def dashboard():
    count_action = lambda *a: _count(select(AuditLog.id).where(AuditLog.action.in_(a)))  # noqa: E731
    recent = lambda q: [entry_dict(e) for e in db.session.execute(q.order_by(desc(AuditLog.sequence)).limit(8)).scalars()]  # noqa: E731
    shared_docs = _count(select(DocumentPermission.document_id).where(DocumentPermission.is_active.is_(True)).distinct())
    chain = audit.verify_chain()
    return ok({
        "total_users": _count(select(User.id)),
        "active_users": _count(select(User.id).where(User.is_active.is_(True))),
        "total_documents": _count(select(Document.id).where(Document.is_deleted.is_(False))),
        "shared_documents": shared_docs,
        "revoked_permissions": _count(select(DocumentPermission.id).where(DocumentPermission.is_active.is_(False))),
        "unauthorized_modification_attempts": count_action("UNAUTHORIZED_DOCUMENT_MODIFICATION", "UNAUTHORIZED_DOCUMENT_DELETION",
                                                           "UNAUTHORIZED_PERMISSION_CHANGE"),
        "integrity_failures": count_action("DOCUMENT_INTEGRITY_FAILURE"),
        "audit_integrity": {k: chain[k] for k in ("valid", "checked", "first_invalid_sequence", "reason")},
        "recent_security_events": recent(select(AuditLog).where(AuditLog.status.in_(["DENIED", "FAILURE"]))),
        "recent_logins": recent(select(AuditLog).where(AuditLog.action == "LOGIN")),
    })


@bp.get("/users")
@admin_required
def users():
    f = load_query(AdminUsersQuerySchema)
    q = select(User)
    if f["q"]:
        q = q.where(or_(User.email.ilike(like(f["q"]), escape="\\"), User.full_name.ilike(like(f["q"]), escape="\\")))
    total = _count(q)
    rows = db.session.execute(q.order_by(User.created_at.desc(), User.id.desc()).limit(f["per_page"])
                              .offset((f["page"] - 1) * f["per_page"])).scalars().all()
    return ok({"items": [{**u.to_public(), "last_login_at": iso(u.last_login_at)} for u in rows],
               "meta": page_meta(f["page"], f["per_page"], total)})


@bp.get("/users/<user_uuid>")
@admin_required
def user_detail(user_uuid):
    user = db.session.execute(select(User).where(User.uuid == user_uuid)).scalar_one_or_none()
    if user is None:
        raise ApiError(404, "NOT_FOUND", "User not found.")
    return ok({**user.to_profile(), "last_login_at": iso(user.last_login_at)})


@bp.get("/users/<user_uuid>/activity")
@admin_required
def user_activity(user_uuid):
    user = db.session.execute(select(User).where(User.uuid == user_uuid)).scalar_one_or_none()
    if user is None:
        raise ApiError(404, "NOT_FOUND", "User not found.")
    f = load_query(AuditQuerySchema)
    return ok(page(f, filtered_query(f, select(AuditLog).where(AuditLog.actor_id == user.id))))


@bp.patch("/users/<user_uuid>")
@admin_required
def update_user(user_uuid):
    admin = current_user()
    data = load(AdminUserUpdateSchema)
    target = db.session.execute(select(User).where(User.uuid == user_uuid).with_for_update()).scalar_one_or_none()
    if target is None:
        raise ApiError(404, "NOT_FOUND", "User not found.")
    if target.role == ROLE_ADMIN:
        raise ApiError(409, "ADMIN_IMMUTABLE", "The administrator account cannot be changed.")
    if target.id == admin.id:
        raise ApiError(409, "CANNOT_MODIFY_SELF", "You can't change your own status.")
    changes = {}
    if "role" in data and data["role"] != target.role:
        changes["role"] = {"from": target.role, "to": data["role"]}
        target.role = data["role"]
    if "is_active" in data and data["is_active"] != target.is_active:
        changes["is_active"] = {"from": target.is_active, "to": data["is_active"]}
        target.is_active = data["is_active"]
        if not target.is_active:  # end every session of a deactivated user immediately
            db.session.execute(delete(UserSession).where(UserSession.user_id == target.id))
    if changes:
        audit.record("ADMIN_USER_UPDATE", actor=admin, metadata={"target": target.uuid, "changes": changes})
    db.session.commit()
    return ok(target.to_public())


@bp.get("/audit-logs")
@admin_required
def audit_logs():
    f = load_query(AuditQuerySchema)
    return ok(page(f, filtered_query(f, select(AuditLog))))


@bp.get("/documents/<document_uuid>/audit")
@admin_required
def document_audit(document_uuid):
    doc = db.session.execute(select(Document).where(Document.uuid == document_uuid)).scalar_one_or_none()
    if doc is None:
        raise ApiError(404, "NOT_FOUND", "Document not found.")
    f = load_query(AuditQuerySchema)
    return ok(page(f, filtered_query(f, select(AuditLog).where(AuditLog.document_id == doc.id))))


@bp.get("/security-events")
@admin_required
def security_events():
    f = load_query(AuditQuerySchema)
    base = select(AuditLog).where(AuditLog.status.in_(["DENIED", "FAILURE"]))
    return ok(page(f, filtered_query(f, base)))


@bp.get("/integrity-failures")
@admin_required
def integrity_failures():
    f = load_query(AuditQuerySchema)
    return ok(page(f, filtered_query(f, select(AuditLog).where(AuditLog.action == "DOCUMENT_INTEGRITY_FAILURE"))))


@bp.get("/documents")
@admin_required
def all_documents():
    """Metadata only. There is no admin endpoint that returns file content."""
    f = load_query(ListQuerySchema)
    q = (select(Document, DocumentVersion).join(DocumentVersion, Document.current_version_id == DocumentVersion.id))
    if f["q"]:
        q = q.where(Document.title.ilike(like(f["q"]), escape="\\"))
    total = _count(q)
    rows = db.session.execute(q.order_by(Document.created_at.desc()).limit(f["per_page"])
                              .offset((f["page"] - 1) * f["per_page"])).all()
    return ok({"items": [{
        "id": d.uuid, "title": d.title, "owner": user_brief(d.owner), "extension": v.extension, "size": v.file_size,
        "version_number": v.version_number, "created_at": iso(d.created_at), "deleted": d.is_deleted,
        "deleted_at": iso(d.deleted_at), "restore_until": iso(d.deleted_at + TRASH_RETENTION) if d.deleted_at else None,
        "purged": d.purged_at is not None, "purged_at": iso(d.purged_at),
    } for d, v in rows], "meta": page_meta(f["page"], f["per_page"], total)})
