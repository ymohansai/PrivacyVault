from flask import Blueprint
from sqlalchemy import text

from app.extensions import db, limiter
from app.utils import error_response, ok

bp = Blueprint("health", __name__, url_prefix="/api/v1")


@bp.get("/health")
@limiter.exempt
def health():
    try:
        db.session.execute(text("SELECT 1"))
    except Exception:
        return error_response(503, "DATABASE_UNAVAILABLE", "Database is not reachable.")
    return ok({"status": "ok"})
