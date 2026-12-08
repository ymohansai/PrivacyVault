from app.services.files import is_previewable
from app.utils import iso


def user_brief(u):
    return {"id": u.uuid, "full_name": u.full_name, "email": u.email} if u else None


def version_dict(v, *, include_checksum=True):
    d = {
        "id": v.uuid, "version_number": v.version_number, "filename": v.original_filename, "extension": v.extension,
        "mime_type": v.mime_type, "size": v.file_size, "change_type": v.change_type, "created_at": iso(v.created_at),
        "created_by": user_brief(v.creator) if hasattr(v, "creator") else None, "previewable": is_previewable(v.extension),
    }
    if include_checksum:
        d["sha256"] = v.sha256
    return d


def document_dict(doc, role, *, owner_view=None):
    owner_view = role == "OWNER" if owner_view is None else owner_view
    cur = doc.current_version
    return {
        "id": doc.uuid, "title": doc.title, "description": doc.description, "role": role,
        "owner": user_brief(doc.owner), "created_at": iso(doc.created_at), "updated_at": iso(doc.updated_at),
        "current_version": version_dict(cur, include_checksum=owner_view) if cur else None,
    }


def permission_dict(p):
    return {"recipient": user_brief(p.recipient), "permission": p.permission_type, "created_at": iso(p.created_at)}


def page_meta(page, per_page, total):
    return {"page": page, "per_page": per_page, "total": total, "pages": max(1, -(-total // per_page))}
