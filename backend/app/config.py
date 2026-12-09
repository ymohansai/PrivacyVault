"""Configuration. Secrets come from environment variables only."""
import os
from datetime import timedelta

from dotenv import load_dotenv

load_dotenv()


def _bool(name: str, default: bool = False) -> bool:
    return os.environ.get(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


class BaseConfig:
    SECRET_KEY = os.environ.get("SECRET_KEY")
    SQLALCHEMY_DATABASE_URI = os.environ.get("DATABASE_URL")
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    # READ COMMITTED: after waiting on a row lock a request must see the latest committed data
    # (otherwise REPEATABLE READ would hand it a stale snapshot, e.g. a duplicate version number).
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True, "pool_recycle": 280, "isolation_level": "READ COMMITTED"}

    # --- Sessions: fixed absolute lifetime, never extended by activity ---
    SESSION_LIFETIME = timedelta(hours=24)
    SESSION_COOKIE_NAME = "pv_session"
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "None"
    SESSION_COOKIE_SECURE = _bool("SESSION_COOKIE_SECURE", False)
    SESSION_CLEANUP_PROBABILITY = 0.01  # chance per request of purging expired rows

    # --- CSRF (Flask-WTF). Token lives as long as the session. ---
    # --- CSRF (Flask-WTF) ---
    WTF_CSRF_TIME_LIMIT = None
    WTF_CSRF_HEADERS = ["X-CSRFToken"]
    WTF_CSRF_SSL_STRICT = False

    # --- CORS / proxy / transport ---
    FRONTEND_ORIGINS = [o.strip() for o in os.environ.get("FRONTEND_ORIGINS", "http://localhost:5173").split(",") if o.strip()]
    FORCE_HTTPS = False
    TRUSTED_PROXY_COUNT = int(os.environ.get("TRUSTED_PROXY_COUNT", "0"))

    # --- Rate limiting ---
    RATELIMIT_STORAGE_URI = os.environ.get("RATELIMIT_STORAGE_URI", "memory://")
    RATELIMIT_ENABLED = True
    LOGIN_RATE_LIMIT = "5 per minute;50 per hour"
    REGISTER_RATE_LIMIT = "10 per hour"

    # --- Argon2id (OWASP-aligned defaults) ---
    ARGON2_TIME_COST = 3
    ARGON2_MEMORY_COST = 65536  # KiB
    ARGON2_PARALLELISM = 4

    PASSWORD_MIN_LENGTH = 12

    # --- Audit chain (HMAC secret is separate from SECRET_KEY and never stored in the database) ---
    AUDIT_HMAC_SECRET = os.environ.get("AUDIT_HMAC_SECRET")
    AUDIT_ANCHOR_PATH = os.environ.get("AUDIT_ANCHOR_PATH", "audit_anchors.jsonl")
    AUDIT_VIEW_DEDUPE_SECONDS = 30  # a repeated view/download by the same user of the same version counts once

    # --- Uploads and private storage ---
    MAX_UPLOAD_BYTES = int(os.environ.get("MAX_UPLOAD_BYTES", 25 * 1024 * 1024))
    MAX_CONTENT_LENGTH = MAX_UPLOAD_BYTES + 1024 * 1024
    STORAGE_BACKEND = os.environ.get("STORAGE_BACKEND", "local")  # local | s3 (S3 or Cloudflare R2)
    LOCAL_STORAGE_PATH = os.environ.get("LOCAL_STORAGE_PATH", "private_storage")
    S3_BUCKET = os.environ.get("S3_BUCKET")
    S3_ENDPOINT_URL = os.environ.get("S3_ENDPOINT_URL")  # set for Cloudflare R2
    S3_REGION = os.environ.get("S3_REGION", "auto")
    S3_ACCESS_KEY_ID = os.environ.get("S3_ACCESS_KEY_ID")
    S3_SECRET_ACCESS_KEY = os.environ.get("S3_SECRET_ACCESS_KEY")
    CLAMAV_HOST = os.environ.get("CLAMAV_HOST")  # optional malware scanning via clamd
    CLAMAV_PORT = int(os.environ.get("CLAMAV_PORT", "3310"))
    SCAN_FAIL_CLOSED = _bool("SCAN_FAIL_CLOSED", True)
    SENTRY_DSN = os.environ.get("SENTRY_DSN")


class DevelopmentConfig(BaseConfig):
    DEBUG = False  # keep the interactive debugger off even in development


class TestingConfig(BaseConfig):
    TESTING = True
    SECRET_KEY = "test-secret-key-not-for-production-0123456789"
    AUDIT_HMAC_SECRET = "test-audit-hmac-secret-not-for-production-0123456789"
    AUDIT_ANCHOR_PATH = "/tmp/privacyvault_test_anchors.jsonl"
    LOCAL_STORAGE_PATH = "/tmp/privacyvault_test_storage"
    MAX_UPLOAD_BYTES = 1024 * 1024
    MAX_CONTENT_LENGTH = MAX_UPLOAD_BYTES + 64 * 1024
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "TEST_DATABASE_URL",
        "mysql+pymysql://privacyvault:privacyvault_dev_pw@localhost/privacyvault_test?charset=utf8mb4",
    )
    LOGIN_RATE_LIMIT = "100000 per minute"      # effectively off, but the limiter stays initialised
    REGISTER_RATE_LIMIT = "100000 per minute"
    SESSION_CLEANUP_PROBABILITY = 0.0
    ARGON2_TIME_COST = 1
    ARGON2_MEMORY_COST = 8192
    ARGON2_PARALLELISM = 1
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True, "isolation_level": "READ COMMITTED"}


class ProductionConfig(BaseConfig):
    SESSION_COOKIE_SECURE = True
    FORCE_HTTPS = True


config_by_name = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}


def validate_config(cfg) -> None:
    """Fail fast on unsafe configuration."""
    if not cfg.get("SQLALCHEMY_DATABASE_URI"):
        raise RuntimeError("DATABASE_URL is not set.")
    secret = cfg.get("SECRET_KEY") or ""
    if len(secret) < 32:
        raise RuntimeError("SECRET_KEY must be set and at least 32 characters long.")
    if len(cfg.get("AUDIT_HMAC_SECRET") or "") < 32:
        raise RuntimeError("AUDIT_HMAC_SECRET must be set and at least 32 characters long.")
    if cfg.get("STORAGE_BACKEND") == "s3" and not (cfg.get("S3_BUCKET") and cfg.get("S3_ACCESS_KEY_ID") and cfg.get("S3_SECRET_ACCESS_KEY")):
        raise RuntimeError("S3_BUCKET, S3_ACCESS_KEY_ID and S3_SECRET_ACCESS_KEY are required for S3/R2 storage.")
    if cfg.get("ENV_NAME") == "production" and not cfg.get("SESSION_COOKIE_SECURE"):
        raise RuntimeError("SESSION_COOKIE_SECURE must be true in production.")
