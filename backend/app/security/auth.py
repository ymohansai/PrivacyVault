"""Authentication helpers. The acting user ALWAYS comes from the server-side session."""
from functools import wraps

from flask import g, session

from app.extensions import db
from app.models.user import ROLE_ADMIN, User
from app.utils import ApiError, utcnow


def current_user() -> User | None:
    return g.get("current_user")


def _load_user() -> User | None:
    user_id = session.get("user_id")
    if not user_id:
        return None
    expires_at = getattr(session, "expires_at", None)
    if expires_at is None or expires_at <= utcnow():  # defence in depth
        session.invalidate()
        return None
    user = db.session.get(User, user_id)
    if user is None or not user.is_active:  # deactivation takes effect on the next request
        session.invalidate()
        return None
    return user


def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        user = _load_user()
        if user is None:
            if g.get("session_expired"):
                from flask import request
                from app.services import audit
                uid = g.get("expired_user_id")
                if uid:  # one event per attempt, attributed to the owner of the expired session
                    audit.record_denied("SESSION_EXPIRED_ACCESS_ATTEMPT", actor=db.session.get(User, uid),
                                        metadata={"method": request.method, "path": request.path})
                raise ApiError(401, "SESSION_EXPIRED", "Your session has expired. Sign in again.")
            raise ApiError(401, "AUTHENTICATION_REQUIRED", "Sign in to continue.")
        g.current_user = user
        return fn(*args, **kwargs)

    return wrapper


def admin_required(fn):
    @login_required
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if g.current_user.role != ROLE_ADMIN:  # role comes from the DB, never from the client
            raise ApiError(403, "FORBIDDEN", "You do not have permission to do this.")
        return fn(*args, **kwargs)

    return wrapper
