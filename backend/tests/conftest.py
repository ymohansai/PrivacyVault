"""Test fixtures. The schema is built by running the REAL Alembic migrations on a MySQL-compatible server."""
import io
import os
import shutil
from datetime import datetime, timedelta

import pytest
from flask_migrate import upgrade
from sqlalchemy import text

from app import create_app
from app.extensions import db, limiter
from app import utils

PASSWORD = "Str0ng!Passphrase-42"


@pytest.fixture(scope="session")
def app():
    app = create_app("testing")
    with app.app_context():
        db.session.execute(text("SET FOREIGN_KEY_CHECKS=0"))
        for (name,) in db.session.execute(text("SHOW TABLES")).all():
            db.session.execute(text(f"DROP TABLE IF EXISTS `{name}`"))
        db.session.execute(text("SET FOREIGN_KEY_CHECKS=1"))
        db.session.commit()
        upgrade(directory="migrations")
    yield app


@pytest.fixture(autouse=True)
def clean_db(app):
    yield
    with app.app_context():
        db.session.remove()
        db.session.execute(text("SET FOREIGN_KEY_CHECKS=0"))
        for t in ("user_sessions", "audit_logs", "audit_chain_state", "document_permissions",
                  "documents", "document_versions", "users"):
            db.session.execute(text(f"TRUNCATE TABLE `{t}`"))
        db.session.execute(text("SET FOREIGN_KEY_CHECKS=1"))
        db.session.commit()
    utils.set_clock(None)
    limiter.reset()
    shutil.rmtree(app.config["LOCAL_STORAGE_PATH"], ignore_errors=True)
    app.extensions.pop("tv_storage", None)
    if os.path.exists(app.config["AUDIT_ANCHOR_PATH"]):
        os.remove(app.config["AUDIT_ANCHOR_PATH"])


@pytest.fixture()
def client(app):
    return app.test_client()


class Api:
    """Tiny helper that behaves like the React client: fetches and sends CSRF tokens."""

    def __init__(self, client):
        self.c = client
        self.csrf_token = None

    def csrf(self):
        r = self.c.get("/api/v1/auth/csrf")
        self.csrf_token = r.get_json()["data"]["csrf_token"]
        return self.csrf_token

    def post(self, path, json=None, csrf=True, **kw):
        headers = {"X-CSRFToken": self.csrf_token or self.csrf()} if csrf else {}
        return self.c.post(path, json=json, headers=headers, **kw)

    def register(self, email="amelia.reed@example.com", password=PASSWORD, full_name="Amelia Reed", **extra):
        return self.post("/api/v1/auth/register",
                         {"email": email, "password": password, "full_name": full_name, **extra})

    def login(self, email="amelia.reed@example.com", password=PASSWORD):
        r = self.post("/api/v1/auth/login", {"email": email, "password": password})
        if r.status_code == 200:
            self.csrf_token = r.get_json()["data"]["csrf_token"]
        return r

    def logout(self):
        r = self.post("/api/v1/auth/logout", {})
        self.csrf_token = None  # the session (and its CSRF token) no longer exists
        return r

    def me(self):
        return self.c.get("/api/v1/auth/me")

    # --- generic helpers used by document tests ---
    def call(self, method, path, **kw):
        headers = {"X-CSRFToken": self.csrf_token or self.csrf()} if method != "GET" else {}
        return getattr(self.c, method.lower())("/api/v1" + path, headers=headers, **kw)

    def get(self, path, **kw):
        return self.call("GET", path, **kw)

    def upload(self, content=None, filename="board-notes.pdf", title=None, path="/documents/upload", method="POST"):
        content = content if content is not None else pdf_bytes("one")
        data = {"file": (io.BytesIO(content), filename)}
        if title:
            data["title"] = title
        return self.call(method, path, data=data, content_type="multipart/form-data")


@pytest.fixture()
def api(client):
    return Api(client)


@pytest.fixture()
def registered(api):
    assert api.register().status_code == 201
    return api


def set_clock_to(dt: datetime):
    utils.set_clock(lambda: dt)


def pdf_bytes(tag="x", pad=0):
    return b"%PDF-1.4\n% " + tag.encode() + b"\n" + b"0" * pad + b"\n%%EOF"


def make_user(app, name, *, role="USER"):
    """Register + sign in a brand-new user on its own cookie jar."""
    from app.extensions import db
    from app.models import User

    api = Api(app.test_client())
    api.email = f"{name}@example.com"
    assert api.register(email=api.email, full_name=name.title() + " Tester", password=PASSWORD).status_code == 201
    if role != "USER":
        with app.app_context():
            db.session.query(User).filter_by(email=api.email).update({"role": role})
            db.session.commit()
    assert api.login(email=api.email, password=PASSWORD).status_code == 200
    api.uuid = api.me().get_json()["data"]["user"]["id"]
    return api


@pytest.fixture()
def alice(app):
    return make_user(app, "alice.owner")


@pytest.fixture()
def bob(app):
    return make_user(app, "bob.viewer")


@pytest.fixture()
def carol(app):
    return make_user(app, "carol.stranger")


@pytest.fixture()
def admin(app):
    return make_user(app, "root.admin", role="ADMIN")


@pytest.fixture()
def doc(alice):
    """A document owned by alice (returns its public UUID)."""
    r = alice.upload(title="Board notes")
    assert r.status_code == 201, r.get_json()
    return r.get_json()["data"]["id"]


def share(owner, doc_id, recipient, permission):
    r = owner.call("POST", f"/documents/{doc_id}/share", json={"email": recipient.email, "permission": permission})
    assert r.status_code == 201, r.get_json()
    return r


def audit_actions(app, document_uuid=None):
    from app.extensions import db
    from app.models import AuditLog, Document

    with app.app_context():
        q = db.session.query(AuditLog.action, AuditLog.status)
        if document_uuid:
            d = db.session.query(Document).filter_by(uuid=document_uuid).one()
            q = q.filter(AuditLog.document_id == d.id)
        return [f"{a}:{s}" for a, s in q.order_by(AuditLog.sequence).all()]
