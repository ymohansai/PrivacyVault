from flask import Blueprint, current_app, request, send_file, session
from flask_wtf.csrf import generate_csrf
from marshmallow import ValidationError
from sqlalchemy.exc import SQLAlchemyError

from app.extensions import db, limiter
from app.services import audit
from app.schemas.auth import ChangePasswordSchema, LoginSchema, ProfileUpdateSchema, RegisterSchema
from app.security.auth import current_user, login_required
from app.security.passwords import hash_password, password_problems, verify_password
from app.services import auth_service
from app.services.files import stage_upload
from app.services.storage import StorageError, get_storage, new_storage_key, remove_quietly, temp_path
from app.utils import ApiError, iso, ok

bp = Blueprint("auth", __name__, url_prefix="/api/v1/auth")
MAX_PROFILE_PICTURE_BYTES = 2 * 1024 * 1024


def _json_body() -> dict:
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        raise ApiError(400, "INVALID_JSON", "Send a JSON object in the request body.")
    return body


def _load(schema_cls) -> dict:
    try:
        return schema_cls().load(_json_body())
    except ValidationError as err:
        raise ApiError(422, "VALIDATION_ERROR", "Some fields need attention.", err.messages)


def _login_limit():
    return current_app.config["LOGIN_RATE_LIMIT"]


def _register_limit():
    return current_app.config["REGISTER_RATE_LIMIT"]


def _email_key():
    return str((request.get_json(silent=True) or {}).get("email", "")).strip().lower()[:254] or "anonymous"


@bp.get("/csrf")
def csrf_token():
    return ok({"csrf_token": generate_csrf()})


@bp.post("/register")
@limiter.limit(_register_limit)
def register():
    data = _load(RegisterSchema)
    user = auth_service.register_user(data["email"], data["full_name"], data["password"])
    return ok({"user": user.to_public()}, 201)


@bp.post("/login")
@limiter.limit(_login_limit)
@limiter.limit(_login_limit, key_func=_email_key)
def login():
    data = _load(LoginSchema)
    user = auth_service.authenticate(data["email"], data["password"])
    audit.record("LOGIN", actor=user)
    db.session.commit()
    session.clear()                      # drop anything attached to the anonymous session
    session["user_id"] = user.id
    token = generate_csrf()              # fresh CSRF token bound to the new session
    session.rotate()                     # new session id + new fixed 24h deadline
    return ok({"user": user.to_public(), "csrf_token": token})


@bp.post("/logout")
@login_required
def logout():
    audit.record("LOGOUT", actor=current_user())
    db.session.commit()
    session.invalidate()
    return ok({"logged_out": True})


@bp.get("/me")
@login_required
def me():
    user = current_user()
    return ok({"user": {**user.to_public(), "theme": user.theme}, "session_expires_at": iso(session.expires_at)})


@bp.get("/profile")
@login_required
def profile():
    return ok(current_user().to_profile())


@bp.patch("/profile")
@login_required
def update_profile():
    user = current_user()
    data = _load(ProfileUpdateSchema)
    changed_fields = []
    for field, value in data.items():
        if field == "theme":
            value = value.upper()
        if getattr(user, field) != value:
            setattr(user, field, value)
            changed_fields.append(field)
    if changed_fields:
        audit.record("PROFILE_UPDATE", actor=user, metadata={"fields": sorted(changed_fields)})
    db.session.commit()
    return ok(user.to_profile())


@bp.post("/change-password")
@limiter.limit("5 per hour")
@login_required
def change_password():
    user = current_user()
    data = _load(ChangePasswordSchema)
    if not verify_password(user.password_hash, data["current_password"]):
        audit.record_denied("PASSWORD_CHANGE_FAILURE", actor=user)
        db.session.commit()
        raise ApiError(403, "INCORRECT_PASSWORD", "The current password is incorrect.")
    if data["current_password"] == data["new_password"]:
        raise ApiError(422, "VALIDATION_ERROR", "Choose a new password different from your current password.",
                       {"new_password": ["Use a different password."]})
    problems = password_problems(data["new_password"], user.email)
    if problems:
        raise ApiError(422, "VALIDATION_ERROR", "The new password does not meet the password requirements.",
                       {"new_password": problems})
    user.password_hash = hash_password(data["new_password"])
    audit.record("PASSWORD_CHANGE", actor=user)
    db.session.commit()
    return ok({"changed": True})


@bp.get("/profile/picture")
@login_required
def profile_picture():
    user = current_user()
    if not user.profile_picture_key or not user.profile_picture_mime:
        raise ApiError(404, "PROFILE_PICTURE_NOT_FOUND", "No profile picture has been uploaded.")
    path = temp_path()
    try:
        get_storage().get_to_path(user.profile_picture_key, path)
    except StorageError as exc:
        remove_quietly(path)
        raise ApiError(503, "STORAGE_ERROR", "The profile picture is temporarily unavailable.") from exc
    response = send_file(path, mimetype=user.profile_picture_mime, as_attachment=False, max_age=0)
    response.call_on_close(lambda: remove_quietly(path))
    response.headers["Cache-Control"] = "private, no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@bp.put("/profile/picture")
@limiter.limit("10 per hour")
@login_required
def upload_profile_picture():
    staged = stage_upload(request.files.get("file"))
    try:
        if staged.extension not in {"png", "jpg", "jpeg"}:
            raise ApiError(422, "PROFILE_PICTURE_TYPE_INVALID", "Choose a PNG or JPEG image.")
        if staged.size > MAX_PROFILE_PICTURE_BYTES:
            raise ApiError(413, "PROFILE_PICTURE_TOO_LARGE", "Profile pictures must be 2 MB or smaller.")
        user = current_user()
        storage = get_storage()
        key = new_storage_key()
        try:
            storage.put_file(key, staged.path)
        except StorageError as exc:
            raise ApiError(503, "STORAGE_ERROR", "The profile picture could not be saved.") from exc
    finally:
        staged.cleanup()

    previous_key = user.profile_picture_key
    user.profile_picture_key = key
    user.profile_picture_mime = staged.mime
    try:
        audit.record("PROFILE_UPDATE", actor=user, metadata={"fields": ["profile_picture"]})
        db.session.commit()
    except SQLAlchemyError as exc:
        db.session.rollback()
        try:
            storage.delete(key)
        except StorageError:
            current_app.logger.exception("could not clean up an unreferenced profile picture")
        raise ApiError(503, "PROFILE_UPDATE_FAILED", "The profile could not be updated.") from exc

    if previous_key:
        try:
            storage.delete(previous_key)
        except StorageError:
            current_app.logger.exception("could not remove the previous profile picture")
    return ok(user.to_profile())
