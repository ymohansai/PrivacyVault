"""Server-side sessions with a FIXED absolute lifetime.

Why not Flask-Session? Its SQLAlchemy backend re-computes the stored expiry on every
save (a sliding window) and creates its own table outside Alembic. This interface:

* stores sessions in the Alembic-managed `user_sessions` table;
* writes `expires_at` exactly once, when a session is created or rotated at login;
* never re-sends or extends the cookie unless the session is created/rotated;
* sets the cookie `Expires` to the same absolute instant;
* enforces expiry on the server, deleting expired rows when they are encountered;
* stores only a SHA-256 hash of the session id, so a database leak cannot be replayed.
"""
import hashlib
import json
import secrets
from datetime import timezone

from flask import g
from flask.sessions import SessionInterface, SessionMixin
from itsdangerous import BadSignature, URLSafeSerializer
from sqlalchemy import delete, select
from werkzeug.datastructures import CallbackDict

from app.extensions import db
from app.models.session import UserSession
from app.utils import utcnow


class PrivacyVaultSession(CallbackDict, SessionMixin):
    def __init__(self, initial=None, sid=None, expires_at=None, is_new=False):
        def on_update(self):
            self.modified = True

        super().__init__(initial, on_update)
        self.sid = sid
        self.expires_at = expires_at
        self.is_new = is_new
        self.modified = False
        self.rotate_requested = False
        self.invalidated = False

    def rotate(self):
        """Issue a new session id AND a new 24h deadline (call right after authentication)."""
        self.rotate_requested = True
        self.modified = True

    def invalidate(self):
        """Destroy the session server-side and clear the cookie."""
        self.clear()
        self.invalidated = True
        self.modified = True


def _hash_sid(sid: str) -> str:
    return hashlib.sha256(sid.encode()).hexdigest()


def cleanup_expired_sessions() -> int:
    result = db.session.execute(delete(UserSession).where(UserSession.expires_at <= utcnow()))
    db.session.commit()
    return result.rowcount or 0


class DatabaseSessionInterface(SessionInterface):
    salt = "privacyvault.session-id"

    def _signer(self, app):
        return URLSafeSerializer(app.secret_key, salt=self.salt)

    def _cookie_kwargs(self, app):
        return dict(
            domain=self.get_cookie_domain(app),
            path=self.get_cookie_path(app),
            secure=self.get_cookie_secure(app),
            httponly=self.get_cookie_httponly(app),
            samesite=self.get_cookie_samesite(app),
        )

    def open_session(self, app, request):
        raw = request.cookies.get(app.config["SESSION_COOKIE_NAME"])
        if raw:
            try:
                sid = self._signer(app).loads(raw)
            except BadSignature:
                sid = None
            if sid:
                record = db.session.execute(
                    select(UserSession).where(UserSession.sid_hash == _hash_sid(sid))
                ).scalar_one_or_none()
                if record is not None:
                    if record.expires_at <= utcnow():  # server-side absolute expiry
                        g.expired_user_id = record.user_id
                        db.session.delete(record)
                        db.session.commit()
                        g.session_expired = True
                    else:
                        try:
                            data = json.loads(record.data)
                        except ValueError:
                            data = {}
                        return PrivacyVaultSession(data, sid=sid, expires_at=record.expires_at)
        return PrivacyVaultSession(is_new=True)

    def save_session(self, app, session, response):
        name = app.config["SESSION_COOKIE_NAME"]
        kwargs = self._cookie_kwargs(app)

        if session.invalidated:
            if not session.is_new and session.sid:
                db.session.execute(delete(UserSession).where(UserSession.sid_hash == _hash_sid(session.sid)))
                db.session.commit()
            response.delete_cookie(name, **kwargs)
            response.vary.add("Cookie")
            return

        if not session.modified:
            return  # untouched session => no write, no cookie, NO deadline extension

        if not session and not session.is_new:  # emptied (not invalidated): destroy it
            db.session.execute(delete(UserSession).where(UserSession.sid_hash == _hash_sid(session.sid)))
            db.session.commit()
            response.delete_cookie(name, **kwargs)
            return
        if not session:
            return

        payload = json.dumps(dict(session), separators=(",", ":"))
        user_id = session.get("user_id")
        issue_new = session.is_new or session.rotate_requested

        if issue_new:
            if not session.is_new and session.sid:  # rotation: kill the previous id
                db.session.execute(delete(UserSession).where(UserSession.sid_hash == _hash_sid(session.sid)))
            session.sid = secrets.token_urlsafe(32)
            session.expires_at = utcnow() + app.config["SESSION_LIFETIME"]
            db.session.add(UserSession(sid_hash=_hash_sid(session.sid), user_id=user_id,
                                       data=payload, expires_at=session.expires_at))
        else:
            record = db.session.execute(
                select(UserSession).where(UserSession.sid_hash == _hash_sid(session.sid))
            ).scalar_one_or_none()
            if record is None:
                return
            record.data, record.user_id = payload, user_id  # expires_at deliberately untouched
        db.session.commit()

        if issue_new:  # the cookie is only (re)issued when a new session is created
            expires = session.expires_at.replace(tzinfo=timezone.utc)
            response.set_cookie(name, self._signer(app).dumps(session.sid), expires=expires, **kwargs)
            response.vary.add("Cookie")
