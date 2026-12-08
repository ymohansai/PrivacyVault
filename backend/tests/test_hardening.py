import pytest
from click.testing import CliRunner

from app import create_app
from app.config import TestingConfig
from app.extensions import limiter
from app.extensions import db
from app.models import User
from tests.conftest import PASSWORD, Api


@pytest.fixture()
def limits_on(app):
    """Lower the rate limits for one test and restore them afterwards."""
    limiter.reset()
    yield app
    limiter.reset()
    app.config.update(LOGIN_RATE_LIMIT=TestingConfig.LOGIN_RATE_LIMIT, REGISTER_RATE_LIMIT=TestingConfig.REGISTER_RATE_LIMIT)


def test_login_rate_limited(limits_on):
    limits_on.config["LOGIN_RATE_LIMIT"] = "3 per minute"
    api = Api(limits_on.test_client())
    codes = [api.login(email="nobody@example.com").status_code for _ in range(5)]
    assert codes[:3] == [401, 401, 401]
    assert codes[3] == 429 and codes[4] == 429


def test_login_rate_limited_per_email_across_ips(limits_on):
    limits_on.config["LOGIN_RATE_LIMIT"] = "3 per minute"
    codes = []
    for i in range(5):  # five different client IPs hammering ONE account
        api = Api(limits_on.test_client())
        api.csrf()
        r = api.c.post("/api/v1/auth/login", json={"email": "victim@example.com", "password": "x"},
                       headers={"X-CSRFToken": api.csrf_token}, environ_overrides={"REMOTE_ADDR": f"10.0.0.{i}"})
        codes.append(r.status_code)
    assert codes[:3] == [401, 401, 401] and codes[3:] == [429, 429]


def test_register_rate_limited(limits_on):
    limits_on.config["REGISTER_RATE_LIMIT"] = "2 per hour"
    api = Api(limits_on.test_client())
    codes = [api.register(email=f"user{i}@example.com").status_code for i in range(3)]
    assert codes == [201, 201, 429]


def test_create_admin_cli(app):
    runner = app.test_cli_runner()
    result = runner.invoke(args=["create-admin", "--email", "admin@example.com", "--full-name", "Site Admin",
                                 "--password", PASSWORD])
    assert result.exit_code == 0, result.output
    with app.app_context():
        assert db.session.query(User).one().role == "ADMIN"


def test_cleanup_cli(app):
    assert app.test_cli_runner().invoke(args=["cleanup-sessions"]).exit_code == 0


def test_production_config_requires_strong_secret():
    with pytest.raises(RuntimeError):
        create_app("production", {"SECRET_KEY": "short", "SQLALCHEMY_DATABASE_URI": "sqlite://",
                                  "AUDIT_HMAC_SECRET": "a" * 40})


def test_production_requires_secure_cookies():
    with pytest.raises(RuntimeError):
        create_app("production", {"SECRET_KEY": "x" * 40, "SESSION_COOKIE_SECURE": False,
                                  "SQLALCHEMY_DATABASE_URI": "sqlite://", "AUDIT_HMAC_SECRET": "a" * 40})


def test_health(client):
    assert client.get("/api/v1/health").get_json() == {"data": {"status": "ok"}}
