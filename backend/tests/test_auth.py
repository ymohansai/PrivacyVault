import re

from app.extensions import db
from app.models import User, UserSession
from tests.conftest import PASSWORD


class TestRegistration:
    def test_success(self, api):
        r = api.register(email="Amelia.Reed@Example.com")
        assert r.status_code == 201
        user = r.get_json()["data"]["user"]
        assert user["email"] == "amelia.reed@example.com"      # normalised
        assert user["role"] == "USER"
        assert "password" not in user and "password_hash" not in user
        assert set(user) == {"id", "email", "full_name", "role", "is_active", "created_at"}  # no internal ID
        assert re.fullmatch(r"[0-9a-f-]{36}", user["id"])

    def test_password_is_argon2id(self, app, registered):
        with app.app_context():
            u = db.session.query(User).one()
            assert u.password_hash.startswith("$argon2id$")
            assert PASSWORD not in u.password_hash

    def test_duplicate_email(self, registered):
        assert registered.register().status_code == 409
        assert registered.register(email="AMELIA.REED@example.com").status_code == 409

    def test_weak_passwords_rejected(self, api):
        for bad in ["short1!A", "alllowercase123!", "ALLUPPERCASE123!", "NoDigitsHere!!!!", "NoSymbols12345Ab"]:
            r = api.register(password=bad)
            assert r.status_code == 422, bad
            assert "password" in r.get_json()["error"]["details"]

    def test_password_containing_email_name_rejected(self, api):
        r = api.register(password="Ameliareed-2026!!")
        assert r.status_code == 422

    def test_invalid_email(self, api):
        assert api.register(email="not-an-email").status_code == 422

    def test_cannot_self_assign_admin(self, api, app):
        r = api.register(role="ADMIN")
        assert r.status_code == 422                              # unknown field rejected
        with app.app_context():
            assert db.session.query(User).count() == 0

    def test_non_json_body_rejected(self, api):
        api.csrf()
        r = api.c.post("/api/v1/auth/register", data="x", headers={"X-CSRFToken": api.csrf_token})
        assert r.status_code == 400


class TestLogin:
    def test_success_and_me(self, registered):
        assert registered.me().status_code == 401
        r = registered.login()
        assert r.status_code == 200
        me = registered.me()
        assert me.status_code == 200
        assert me.get_json()["data"]["user"]["email"] == "amelia.reed@example.com"

    def test_invalid_credentials_are_indistinguishable(self, registered):
        wrong_pw = registered.login(password="Wrong-Password-1!")
        unknown = registered.login(email="nobody@example.com")
        assert wrong_pw.status_code == unknown.status_code == 401
        assert wrong_pw.get_json() == unknown.get_json()

    def test_deactivated_account_cannot_login(self, registered, app):
        with app.app_context():
            db.session.query(User).update({"is_active": False})
            db.session.commit()
        r = registered.login()
        assert r.status_code == 403 and r.get_json()["error"]["code"] == "ACCOUNT_DISABLED"

    def test_deactivation_kills_existing_session(self, registered, app):
        registered.login()
        with app.app_context():
            db.session.query(User).update({"is_active": False})
            db.session.commit()
        assert registered.me().status_code == 401

    def test_cookie_attributes(self, registered):
        r = registered.login()
        cookie = [h for h in r.headers.getlist("Set-Cookie") if h.startswith("pv_session=")][0]
        assert "HttpOnly" in cookie
        assert "SameSite=Lax" in cookie
        assert "Expires=" in cookie and "Path=/" in cookie
        body = r.get_data(as_text=True)
        assert "pv_session" not in body                           # session id is never in the body


class TestLogout:
    def test_logout_invalidates_server_side(self, registered, app):
        registered.login()
        stolen = registered.c.get_cookie("pv_session").value
        assert registered.logout().status_code == 200
        assert registered.me().status_code == 401
        # Replaying the old cookie must fail: the record is gone from the database.
        other = app.test_client()
        other.set_cookie("pv_session", stolen)
        assert other.get("/api/v1/auth/me").status_code == 401
        with app.app_context():
            assert db.session.query(UserSession).filter(UserSession.user_id.isnot(None)).count() == 0

    def test_logout_requires_authentication(self, api):
        assert api.logout().status_code == 401

    def test_login_again_creates_new_session(self, registered):
        registered.login()
        first = registered.c.get_cookie("pv_session").value
        registered.logout()
        registered.login()
        assert registered.c.get_cookie("pv_session").value != first


class TestCsrfAndHeaders:
    def test_post_without_csrf_token_rejected(self, api):
        r = api.post("/api/v1/auth/login", {"email": "a@example.com", "password": "x"}, csrf=False)
        assert r.status_code == 403 and r.get_json()["error"]["code"] == "CSRF_FAILED"

    def test_post_with_wrong_csrf_token_rejected(self, api):
        api.csrf()
        r = api.c.post("/api/v1/auth/login", json={"email": "a@example.com", "password": "x"},
                       headers={"X-CSRFToken": "forged"})
        assert r.status_code == 403

    def test_logout_without_csrf_rejected(self, registered):
        registered.login()
        assert registered.post("/api/v1/auth/logout", {}, csrf=False).status_code == 403
        assert registered.me().status_code == 200                # still signed in

    def test_security_headers_and_no_store(self, client):
        r = client.get("/api/v1/health")
        assert r.status_code == 200
        assert r.headers["X-Content-Type-Options"] == "nosniff"
        assert r.headers["X-Frame-Options"] == "DENY"
        assert "default-src 'none'" in r.headers["Content-Security-Policy"]
        assert r.headers["Cache-Control"] == "no-store"

    def test_errors_do_not_leak_internals(self, client):
        r = client.get("/api/v1/does-not-exist")
        assert r.status_code == 404
        assert "Traceback" not in r.get_data(as_text=True)
        assert r.get_json()["error"]["code"] == "NOT_FOUND"

    def test_cors_restricted_to_configured_origin(self, client):
        ok = client.get("/api/v1/health", headers={"Origin": "http://localhost:5173"})
        bad = client.get("/api/v1/health", headers={"Origin": "https://evil.example"})
        assert ok.headers.get("Access-Control-Allow-Origin") == "http://localhost:5173"
        assert "Access-Control-Allow-Origin" not in bad.headers
