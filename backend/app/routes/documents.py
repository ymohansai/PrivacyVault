import logging

from flask import Blueprint, current_app, request, send_file
from sqlalchemy import asc, desc, func, or_, select

from app.extensions import db, limiter
from app.models import Document, DocumentPermission, DocumentVersion, User
from app.schemas.documents import DeleteDocumentSchema, ListQuerySchema, MetadataSchema, PermissionUpdateSchema, ShareSchema
from app.security import policy
from app.security.auth import current_user, login_required
from app.security.passwords import verify_password
from app.services import audit, document_service, sharing_service
from app.services.files import ALLOWED, is_previewable, sanitize_filename, stage_upload
from app.services.integrity import fetch_verified
from app.services.serializers import document_dict, page_meta, permission_dict, version_dict
from app.services.storage import remove_quietly
from app.routes.helpers import day_end, day_start, like, load, load_query
from app.schemas.auth import normalise_email
from app.utils import ApiError, iso, ok, utcnow
from marshmallow import ValidationError

log = logging.getLogger("privacyvault.documents")
bp = Blueprint("documents", __name__, url_prefix="/api/v1")

DENY_ACCESS = "UNAUTHORIZED_DOCUMENT_ACCESS"
DENY_MODIFY = "UNAUTHORIZED_DOCUMENT_MODIFICATION"
DENY_DELETE = "UNAUTHORIZED_DOCUMENT_DELETION"
DENY_PERM = "UNAUTHORIZED_PERMISSION_CHANGE"


def _title_from(form, staged):
    title = (form.get("title") or "").strip() or staged.filename.rsplit(".", 1)[0]
    if len(title) > 255:
        raise ApiError(422, "VALIDATION_ERROR", "Some fields need attention.", {"title": ["Use at most 255 characters."]})
    return title


def _apply_filters(q, f, *, version, doc):
    if f["q"]:
        q = q.where(or_(doc.title.ilike(like(f["q"]), escape="\\"), version.original_filename.ilike(like(f["q"]), escape="\\")))
    if f["type"]:
        q = q.where(version.extension == f["type"])
    if f["date_from"]:
        q = q.where(doc.created_at >= day_start(f["date_from"]))
    if f["date_to"]:
        q = q.where(doc.created_at <= day_end(f["date_to"]))
    col = {"created_at": doc.created_at, "updated_at": doc.updated_at, "title": doc.title, "size": version.file_size}[f["sort"]]
    return q.order_by((asc if f["order"] == "asc" else desc)(col), desc(doc.id))


def _paginate(q, f):
    total = db.session.execute(select(func.count()).select_from(q.order_by(None).subquery())).scalar()
    rows = db.session.execute(q.limit(f["per_page"]).offset((f["page"] - 1) * f["per_page"])).all()
    return rows, page_meta(f["page"], f["per_page"], total)


# ---------------------------------------------------------------- list / upload
@bp.get("/documents")
@login_required
def list_documents():
    user, f = current_user(), load_query(ListQuerySchema)
    q = (select(Document).join(DocumentVersion, Document.current_version_id == DocumentVersion.id)
         .where(Document.owner_id == user.id, Document.is_deleted.is_(False)))
    rows, meta = _paginate(_apply_filters(q, f, version=DocumentVersion, doc=Document), f)
    return ok({"items": [document_dict(r[0], "OWNER") for r in rows], "meta": meta})


@bp.get("/documents/trash")
@login_required
def list_deleted_documents():
    user, f = current_user(), load_query(ListQuerySchema)
    cutoff = utcnow() - document_service.TRASH_RETENTION
    q = (select(Document, DocumentVersion)
         .join(DocumentVersion, Document.current_version_id == DocumentVersion.id)
         .where(
             Document.owner_id == user.id,
             Document.is_deleted.is_(True),
             Document.purged_at.is_(None),
             Document.deleted_at > cutoff,
         ))
    rows, meta = _paginate(_apply_filters(q, f, version=DocumentVersion, doc=Document), f)
    items = []
    for doc, _version in rows:
        item = document_dict(doc, "OWNER")
        item.update({
            "deleted_at": iso(doc.deleted_at),
            "restore_until": iso(doc.deleted_at + document_service.TRASH_RETENTION),
            "purged_at": None,
        })
        items.append(item)
    return ok({"items": items, "meta": meta})


@bp.get("/shared")
@login_required
def shared_with_me():
    user, f = current_user(), load_query(ListQuerySchema)
    q = (select(Document, DocumentPermission.permission_type)
         .join(DocumentPermission, DocumentPermission.document_id == Document.id)
         .join(DocumentVersion, Document.current_version_id == DocumentVersion.id)
         .where(DocumentPermission.recipient_id == user.id, DocumentPermission.is_active.is_(True),
                Document.is_deleted.is_(False)))
    rows, meta = _paginate(_apply_filters(q, f, version=DocumentVersion, doc=Document), f)
    return ok({"items": [document_dict(d, perm) for d, perm in rows], "meta": meta})


@bp.get("/documents/summary")
@login_required
def document_summary():
    user = current_user()
    cutoff = utcnow() - document_service.TRASH_RETENTION
    shared_by_me = db.session.execute(
        select(func.count(func.distinct(DocumentPermission.document_id)))
        .join(Document, Document.id == DocumentPermission.document_id)
        .where(
            DocumentPermission.owner_id == user.id,
            DocumentPermission.is_active.is_(True),
            Document.is_deleted.is_(False),
        )
    ).scalar()
    trashed_documents = db.session.execute(
        select(func.count(Document.id)).where(
            Document.owner_id == user.id,
            Document.is_deleted.is_(True),
            Document.purged_at.is_(None),
            Document.deleted_at > cutoff,
        )
    ).scalar()
    return ok({"shared_by_me": shared_by_me, "trashed_documents": trashed_documents})


@bp.get("/documents/types")
@login_required
def allowed_types():
    return ok({"types": sorted(ALLOWED), "max_bytes": current_app.config["MAX_UPLOAD_BYTES"]})


@bp.post("/documents/upload")
@login_required
def upload():
    user = current_user()
    staged = stage_upload(request.files.get("file"))
    try:
        doc = document_service.create_document(user, _title_from(request.form, staged), staged,
                                               (request.form.get("description") or "").strip()[:2000] or None)
    finally:
        staged.cleanup()
    return ok(document_dict(doc, "OWNER"), 201)


# ---------------------------------------------------------------- detail / integrity
@bp.get("/documents/<document_uuid>")
@login_required
def get_document(document_uuid):
    doc, level = policy.authorize(current_user(), document_uuid, policy.VIEW, DENY_ACCESS)
    data = document_dict(doc, level)
    if level == policy.OWNER:
        data["permissions"] = [permission_dict(p) for p in db.session.execute(
            select(DocumentPermission).where(DocumentPermission.document_id == doc.id,
                                             DocumentPermission.is_active.is_(True))
            .order_by(DocumentPermission.created_at)).scalars()]
        data["version_count"] = db.session.execute(select(func.count()).select_from(DocumentVersion).where(
            DocumentVersion.document_id == doc.id)).scalar()
    return ok(data)


def _integrity_payload(version, status):
    return {"status": status, "version_number": version.version_number, "checked_at": iso(utcnow())}


@bp.get("/documents/<document_uuid>/integrity")
@login_required
def check_integrity(document_uuid):
    doc, _ = policy.authorize(current_user(), document_uuid, policy.VIEW, DENY_ACCESS)
    path = fetch_verified(doc.current_version, current_user())  # raises 409 + audits on failure
    remove_quietly(path)
    return ok(_integrity_payload(doc.current_version, "verified"))


# ---------------------------------------------------------------- view / download
def _send(doc, level, *, download):
    user = current_user()
    version = doc.current_version
    path = fetch_verified(version, user)  # fully verified BEFORE any byte reaches the client
    try:
        # Re-check access right before releasing the bytes (shared lock waits for an in-flight revocation).
        level_now = policy.access_level(doc, user, lock=True)
        if level_now is None or policy.RANK[level_now] < policy.RANK[policy.DOWNLOAD if download else policy.VIEW]:
            audit.record_denied(DENY_ACCESS, actor=user, document=doc,
                                metadata={"reason": "access changed during verification", "method": "GET"})
            raise ApiError(403, "FORBIDDEN", "You do not have access to this document.")
        audit.record("DOCUMENT_DOWNLOAD" if download else "DOCUMENT_VIEW", actor=user, document=doc, version=version,
                     metadata={"version_number": version.version_number},
                     dedupe_seconds=current_app.config["AUDIT_VIEW_DEDUPE_SECONDS"])
        db.session.commit()
    except BaseException:
        remove_quietly(path)
        raise
    resp = send_file(path, mimetype=version.mime_type, as_attachment=download,
                     download_name=sanitize_filename(version.original_filename), max_age=0)
    resp.call_on_close(lambda: remove_quietly(path))
    resp.headers["Cache-Control"] = "private, no-store"
    resp.headers["X-Content-Type-Options"] = "nosniff"
    return resp


@bp.get("/documents/<document_uuid>/view")
@login_required
def view_document(document_uuid):
    doc, level = policy.authorize(current_user(), document_uuid, policy.VIEW, DENY_ACCESS)
    if not is_previewable(doc.current_version.extension):
        raise ApiError(415, "PREVIEW_NOT_AVAILABLE", "This file type can't be previewed in the browser.")
    return _send(doc, level, download=False)


@bp.get("/documents/<document_uuid>/download")
@login_required
def download_document(document_uuid):
    doc, level = policy.authorize(current_user(), document_uuid, policy.DOWNLOAD, DENY_ACCESS)
    return _send(doc, level, download=True)


# ---------------------------------------------------------------- owner-only modification
@bp.put("/documents/<document_uuid>")
@login_required
def replace_document(document_uuid):
    user = current_user()
    doc = policy.require_owner(user, document_uuid, DENY_MODIFY)
    staged = stage_upload(request.files.get("file"))
    try:
        version = document_service.replace_document(user, doc, staged)
    finally:
        staged.cleanup()
    return ok({"document": document_dict(doc, "OWNER"), "version": version_dict(version)})


@bp.patch("/documents/<document_uuid>/metadata")
@login_required
def update_metadata(document_uuid):
    user = current_user()
    doc = policy.require_owner(user, document_uuid, DENY_MODIFY)
    changes = load(MetadataSchema)
    if "title" in changes:
        changes["title"] = changes["title"].strip()
    if "description" in changes:
        changes["description"] = (changes["description"] or "").strip() or None
    return ok(document_dict(document_service.update_metadata(user, doc, changes), "OWNER"))


@bp.delete("/documents/<document_uuid>")
@limiter.limit("5 per minute")
@login_required
def delete_document(document_uuid):
    user = current_user()
    doc = policy.require_owner(user, document_uuid, DENY_DELETE)
    data = load(DeleteDocumentSchema)
    if not verify_password(user.password_hash, data["password"]):
        audit.record_denied("DOCUMENT_DELETE_PASSWORD_FAILURE", actor=user, document=doc)
        raise ApiError(403, "INCORRECT_PASSWORD", "The password is incorrect.")
    document_service.delete_document(user, doc)
    return ok({"deleted": True, "restore_until": iso(doc.deleted_at + document_service.TRASH_RETENTION)})


@bp.post("/documents/<document_uuid>/restore")
@login_required
def restore_deleted_document(document_uuid):
    user = current_user()
    doc = db.session.execute(
        select(Document).where(
            Document.uuid == document_uuid,
            Document.owner_id == user.id,
            Document.is_deleted.is_(True),
            Document.purged_at.is_(None),
        ).with_for_update()
    ).scalar_one_or_none()
    if doc is None:
        raise ApiError(404, "NOT_FOUND", "Deleted document not found.")
    if doc.deleted_at is None or utcnow() >= doc.deleted_at + document_service.TRASH_RETENTION:
        raise ApiError(410, "RESTORE_EXPIRED", "The 7-day restore period has expired.")
    restored = document_service.restore_deleted_document(user, doc)
    return ok(document_dict(restored, "OWNER"))


# ---------------------------------------------------------------- versions (owner only)
def _owned_version(doc, version_uuid) -> DocumentVersion:
    v = db.session.execute(select(DocumentVersion).where(
        DocumentVersion.uuid == version_uuid, DocumentVersion.document_id == doc.id)).scalar_one_or_none()
    if v is None:
        raise ApiError(404, "NOT_FOUND", "Version not found.")
    return v


@bp.get("/documents/<document_uuid>/versions")
@login_required
def list_versions(document_uuid):
    doc = policy.require_owner(current_user(), document_uuid, DENY_ACCESS, lock_document=False)
    versions = db.session.execute(select(DocumentVersion).where(DocumentVersion.document_id == doc.id)
                                  .order_by(desc(DocumentVersion.version_number))).scalars().all()
    return ok({"items": [{**version_dict(v), "is_current": v.id == doc.current_version_id,
                          "integrity": "not_checked"} for v in versions]})


@bp.get("/documents/<document_uuid>/versions/<version_uuid>")
@login_required
def get_version(document_uuid, version_uuid):
    user = current_user()
    doc = policy.require_owner(user, document_uuid, DENY_ACCESS, lock_document=False)
    v = _owned_version(doc, version_uuid)
    remove_quietly(fetch_verified(v, user))  # 409 + audit on failure
    return ok({**version_dict(v), "is_current": v.id == doc.current_version_id, "integrity": "verified"})


@bp.post("/documents/<document_uuid>/versions/<version_uuid>/restore")
@login_required
def restore(document_uuid, version_uuid):
    user = current_user()
    doc = policy.require_owner(user, document_uuid, DENY_MODIFY)
    source = _owned_version(doc, version_uuid)
    if source.id == doc.current_version_id:
        raise ApiError(409, "ALREADY_CURRENT", "That version is already the current version.")
    version = document_service.restore_version(user, doc, source)
    return ok({"document": document_dict(doc, "OWNER"), "version": version_dict(version)}, 201)


# ---------------------------------------------------------------- sharing (owner only)
@bp.post("/documents/<document_uuid>/share")
@login_required
def share(document_uuid):
    user = current_user()
    doc = policy.require_owner(user, document_uuid, DENY_PERM)
    data = load(ShareSchema)
    try:
        email = normalise_email(data["email"])
    except ValidationError:
        raise ApiError(422, "VALIDATION_ERROR", "Some fields need attention.", {"email": ["Enter a valid email address."]})
    perm = sharing_service.share(user, doc, email, data["permission"])
    return ok(permission_dict(perm), 201)


@bp.get("/documents/<document_uuid>/permissions")
@login_required
def list_permissions(document_uuid):
    doc = policy.require_owner(current_user(), document_uuid, DENY_ACCESS, lock_document=False)
    perms = db.session.execute(select(DocumentPermission).where(
        DocumentPermission.document_id == doc.id, DocumentPermission.is_active.is_(True))
        .order_by(DocumentPermission.created_at)).scalars().all()
    return ok({"items": [permission_dict(p) for p in perms]})


@bp.patch("/documents/<document_uuid>/permissions/<recipient_uuid>")
@login_required
def update_permission(document_uuid, recipient_uuid):
    user = current_user()
    doc = policy.require_owner(user, document_uuid, DENY_PERM)
    data = load(PermissionUpdateSchema)
    return ok(permission_dict(sharing_service.update_permission(user, doc, recipient_uuid, data["permission"])))


@bp.delete("/documents/<document_uuid>/permissions/<recipient_uuid>")
@login_required
def revoke_permission(document_uuid, recipient_uuid):
    user = current_user()
    doc = policy.require_owner(user, document_uuid, DENY_PERM)
    sharing_service.revoke(user, doc, recipient_uuid)
    return ok({"revoked": True})
