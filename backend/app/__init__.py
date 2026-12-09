import importlib
import logging
import os
import random

from flask import Flask, request
from flask_cors import CORS
from flask_wtf.csrf import CSRFError
from marshmallow import ValidationError
from sqlalchemy.exc import OperationalError
from werkzeug.exceptions import HTTPException
from werkzeug.middleware.proxy_fix import ProxyFix

from app.cli import register_audit_cli, register_cli
from app.config import config_by_name, validate_config
from app.extensions import csrf, db, limiter, migrate, talisman
from app.security.sessions import DatabaseSessionInterface, cleanup_expired_sessions
from app.utils import ApiError, error_response

log = logging.getLogger("privacyvault")


def create_app(config_name: str | None = None, overrides: dict | None = None) -> Flask:
    config_name = config_name or os.environ.get("FLASK_ENV", "development")
    app = Flask(__name__)
    app.config.from_object(config_by_name[config_name])
    app.config["ENV_NAME"] = config_name
    if overrides:
        app.config.update(overrides)
    validate_config(app.config)
    _configure_logging(app)

    if app.config["TRUSTED_PROXY_COUNT"]:
        n = app.config["TRUSTED_PROXY_COUNT"]
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=n, x_proto=n, x_host=n)

    db.init_app(app)
    importlib.import_module("app.models")  # register tables with Alembic
    migrate.init_app(app, db)
    csrf.init_app(app)
    limiter.init_app(app)
    talisman.init_app(
        app,
        force_https=app.config["FORCE_HTTPS"],
        session_cookie_secure=app.config["SESSION_COOKIE_SECURE"],
        session_cookie_samesite=app.config["SESSION_COOKIE_SAMESITE"],
        content_security_policy={"default-src": "'none'", "frame-ancestors": "'none'"},
        frame_options="DENY",
        referrer_policy="no-referrer",
    )
    CORS(app, resources={r"/api/*": {"origins": app.config["FRONTEND_ORIGINS"]}},
         supports_credentials=True, allow_headers=["Content-Type", "X-CSRFToken"],
         methods=["GET", "POST", "PUT", "PATCH", "DELETE"], max_age=600)

    app.session_interface = DatabaseSessionInterface()

    from app.routes import admin, audit, auth, documents, health
    for module in (auth, health, documents, audit, admin):
        app.register_blueprint(module.bp)
    register_cli(app)
    register_audit_cli(app)
    _register_hooks(app)
    _register_error_handlers(app)
    return app


def _register_hooks(app):
    @app.before_request
    def _check_api_origin():
        if (
            request.path.startswith("/api/")
            and request.method not in {"GET", "HEAD", "OPTIONS"}
        ):
            origin = request.headers.get("Origin", "").rstrip("/")
            allowed_origins = {
                item.rstrip("/")
                for item in app.config["FRONTEND_ORIGINS"]
            }

            if not origin or origin not in allowed_origins:
                raise ApiError(
                    403,
                    "ORIGIN_FORBIDDEN",
                    "Request origin is not allowed."
                )

    @app.after_request
    def _api_headers(response):
        if request.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        p = app.config["SESSION_CLEANUP_PROBABILITY"]
        if p and random.random() < p:
            try:
                cleanup_expired_sessions()
            except Exception:  # cleanup must never break a request
                db.session.rollback()
                log.exception("session cleanup failed")
        return response

    @app.teardown_request
    def _rollback_on_error(exc):
        if exc is not None:
            db.session.rollback()


def _register_error_handlers(app):
    @app.errorhandler(ApiError)
    def _api_error(e):
        return error_response(e.status, e.code, e.message, e.details)

    @app.errorhandler(CSRFError)
    def _csrf(e):
        return error_response(403, "CSRF_FAILED", "Security token missing or invalid. Refresh and try again.")

    @app.errorhandler(ValidationError)
    def _validation(e):
        return error_response(422, "VALIDATION_ERROR", "Some fields need attention.", e.messages)

    @app.errorhandler(HTTPException)
    def _http(e):
        codes = {400: "BAD_REQUEST", 401: "AUTHENTICATION_REQUIRED", 403: "FORBIDDEN", 404: "NOT_FOUND",
                 405: "METHOD_NOT_ALLOWED", 413: "PAYLOAD_TOO_LARGE", 429: "RATE_LIMITED"}
        message = "Too many requests. Try again shortly." if e.code == 429 else (e.name or "Error")
        return error_response(e.code or 500, codes.get(e.code, "HTTP_ERROR"), message)

    @app.errorhandler(OperationalError)
    def _db_error(e):
        db.session.rollback()
        code = getattr(getattr(e, "orig", None), "args", [None])[0]
        if code in (1213, 1205):  # deadlock / lock wait timeout: safe for the client to retry
            log.warning("database lock conflict (%s)", code)
            return error_response(503, "TEMPORARY_CONFLICT", "The system was busy. Please try again.")
        return _unexpected(e)

    @app.errorhandler(Exception)
    def _unexpected(e):
        db.session.rollback()
        log.exception("unhandled error")  # details stay server-side
        if app.config.get("TESTING"):
            import sys, traceback
            traceback.print_exc(file=sys.stderr)
        return error_response(500, "INTERNAL_ERROR", "Something went wrong on our side.")


def _configure_logging(app):
    """Structured (JSON) logs to stdout, plus optional Sentry error monitoring."""
    import json as _json

    class JsonFormatter(logging.Formatter):
        def format(self, record):
            entry = {"time": self.formatTime(record, "%Y-%m-%dT%H:%M:%S"), "level": record.levelname,
                     "logger": record.name, "message": record.getMessage()}
            if record.exc_info:
                entry["exception"] = self.formatException(record.exc_info)
            return _json.dumps(entry)

    if not app.config.get("TESTING"):
        handler = logging.StreamHandler()
        handler.setFormatter(JsonFormatter())
        root = logging.getLogger()
        root.handlers[:] = [handler]
        root.setLevel(logging.INFO)
    if app.config.get("SENTRY_DSN"):
        try:
            import sentry_sdk
            sentry_sdk.init(dsn=app.config["SENTRY_DSN"], send_default_pii=False)
        except ImportError:
            log.warning("SENTRY_DSN is set but sentry-sdk is not installed")
