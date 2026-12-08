"""Fixed 24-hour absolute session lifetime, rotation and cleanup."""
from datetime import datetime, timedelta

from app.extensions import db
from app.models import UserSession
from app.security.sessions import cleanup_expired_sessions
from tests.conftest import set_clock_to

T0 = datetime(2030, 1, 1, 8, 0, 0)


def _login(api):
    set_clock_to(T0)
    api.csrf_token = None  # any anonymous session created before the clock jump is stale
    r = api.login()
    assert r.status_code == 200
    return r


def _active_expiry(app):
    with app.app_context():
        return db.session.query(UserSession).filter(UserSession.user_id.isnot(None)).one().expires_at


def test_expiry_is_exactly_24_hours_after_login(registered, app):
    _login(registered)
    assert _active_expiry(app) == T0 + timedelta(hours=24)


def test_cookie_expires_header_matches_absolute_deadline(registered):
    r = _login(registered)
    cookie = [h for h in r.headers.getlist("Set-Cookie") if h.startswith("pv_session=")][0]
    expires = datetime.strptime(re.search(r"Expires=([^;]+)", cookie).group(1), "%a, %d %b %Y %H:%M:%S GMT")
    assert expires == T0 + timedelta(hours=24)


def test_activity_never_extends_the_deadline(registered, app):
    _login(registered)
    deadline = T0 + timedelta(hours=24)
    for hours in (1, 6, 12, 23):
        set_clock_to(T0 + timedelta(hours=hours))
        assert registered.me().status_code == 200
        registered.csrf()                          # a session write, still must not slide the window
        assert _active_expiry(app) == deadline
    set_clock_to(T0 + timedelta(hours=23, minutes=59, seconds=59))
    assert registered.me().status_code == 200


def test_requests_do_not_reissue_the_cookie(registered):
    _login(registered)
    set_clock_to(T0 + timedelta(hours=2))
    r = registered.me()
    assert not any(h.startswith("pv_session=") for h in r.headers.getlist("Set-Cookie"))


def test_server_rejects_session_after_24_hours(registered, app):
    _login(registered)
    set_clock_to(T0 + timedelta(hours=24, seconds=1))
    r = registered.me()
    assert r.status_code == 401 and r.get_json()["error"]["code"] == "SESSION_EXPIRED"
    with app.app_context():                        # expired row removed when encountered
        assert db.session.query(UserSession).filter(UserSession.user_id.isnot(None)).count() == 0


def test_exact_deadline_is_expired(registered):
    _login(registered)
    set_clock_to(T0 + timedelta(hours=24))
    assert registered.me().status_code == 401


def test_expired_cookie_still_sent_by_browser_is_rejected(registered, app):
    """Even if a client ignores cookie Expires, the server must refuse the session."""
    _login(registered)
    value = registered.c.get_cookie("pv_session").value
    set_clock_to(T0 + timedelta(days=3))
    other = app.test_client()
    other.set_cookie("pv_session", value)
    assert other.get("/api/v1/auth/me").status_code == 401


def test_forged_cookie_is_ignored(app):
    c = app.test_client()
    c.set_cookie("pv_session", "forged-value")
    assert c.get("/api/v1/auth/me").status_code == 401


def test_session_id_rotates_on_login(registered, app):
    registered.csrf()                                         # creates an anonymous session
    anonymous = registered.c.get_cookie("pv_session").value
    _login(registered)
    authenticated = registered.c.get_cookie("pv_session").value
    assert authenticated != anonymous
    # Session fixation: the pre-login id must not become an authenticated session.
    attacker = app.test_client()
    attacker.set_cookie("pv_session", anonymous)
    assert attacker.get("/api/v1/auth/me").status_code == 401
    with app.app_context():
        assert db.session.query(UserSession).filter(UserSession.user_id.isnot(None)).count() == 1


def test_new_login_gets_a_fresh_24_hours(registered, app):
    _login(registered)
    registered.logout()
    later = T0 + timedelta(hours=10)
    set_clock_to(later)
    assert registered.login().status_code == 200
    assert _active_expiry(app) == later + timedelta(hours=24)


def test_session_ids_are_stored_hashed(registered, app):
    _login(registered)
    with app.app_context():
        stored = db.session.query(UserSession).filter(UserSession.user_id.isnot(None)).one().sid_hash
    assert len(stored) == 64 and stored not in registered.c.get_cookie("pv_session").value


def test_cleanup_removes_only_expired_sessions(registered, app):
    _login(registered)
    set_clock_to(T0 + timedelta(hours=25))
    other = app.test_client()
    other.get("/api/v1/auth/csrf")                            # a brand-new, unexpired anonymous session
    with app.app_context():
        before = db.session.query(UserSession).count()
        removed = cleanup_expired_sessions()
        after = db.session.query(UserSession).count()
    assert removed >= 1 and after == before - removed and after >= 1


def test_no_tokens_in_response_bodies_or_storage_hints(registered):
    r = _login(registered)
    assert "session" not in r.get_data(as_text=True).lower().replace("csrf", "")


import re  # noqa: E402  (used above)


def test_session_data_write_keeps_deadline_and_cookie(registered, app):
    """Exercise the 'update existing session' path: data changes, deadline and cookie do not."""
    _login(registered)
    set_clock_to(T0 + timedelta(hours=10))
    with registered.c.session_transaction() as sess:
        sess["note"] = "changed"
    with app.app_context():
        rec = db.session.query(UserSession).filter(UserSession.user_id.isnot(None)).one()
        assert '"note":"changed"' in rec.data
        assert rec.expires_at == T0 + timedelta(hours=24)
    assert registered.me().status_code == 200
