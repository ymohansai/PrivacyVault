from sqlalchemy import DateTime, ForeignKey, Index, String, Text

from app.extensions import db
from app.utils import utcnow


class UserSession(db.Model):
    """Server-side session. `expires_at` is written once and never updated."""

    __tablename__ = "user_sessions"
    __table_args__ = (
        Index("ix_user_sessions_expires_at", "expires_at"),
        {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"},
    )

    id = db.Column(db.Integer, primary_key=True)
    sid_hash = db.Column(String(64), unique=True, nullable=False)  # SHA-256 of the session id
    user_id = db.Column(db.Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True)
    data = db.Column(Text, nullable=False)
    created_at = db.Column(DateTime, nullable=False, default=utcnow)
    expires_at = db.Column(DateTime, nullable=False)
