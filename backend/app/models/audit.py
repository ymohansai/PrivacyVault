"""Audit tables. Schema only in Phase 1; the HMAC chain service arrives in Phase 5."""
import uuid

from sqlalchemy import BigInteger, DateTime, ForeignKey, Index, String, Text

from app.extensions import db
from app.utils import utcnow

_OPTS = {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"}


class AuditLog(db.Model):
    __tablename__ = "audit_logs"
    __table_args__ = (
        Index("ix_audit_document_created", "document_id", "created_at"),
        Index("ix_audit_actor_created", "actor_id", "created_at"),
        Index("ix_audit_action_created", "action", "created_at"),
        _OPTS,
    )

    id = db.Column(BigInteger().with_variant(db.Integer, "sqlite"), primary_key=True, autoincrement=True)
    uuid = db.Column(String(36), unique=True, nullable=False, default=lambda: str(uuid.uuid4()))
    sequence = db.Column(BigInteger, unique=True, nullable=False)       # position in the hash chain
    actor_id = db.Column(db.Integer, ForeignKey("users.id", ondelete="RESTRICT"), nullable=True)
    document_id = db.Column(db.Integer, ForeignKey("documents.id", ondelete="RESTRICT"), nullable=True)
    version_id = db.Column(db.Integer, ForeignKey("document_versions.id", ondelete="RESTRICT"), nullable=True)
    action = db.Column(String(64), nullable=False)
    status = db.Column(String(16), nullable=False, default="SUCCESS")   # SUCCESS | DENIED
    event_metadata = db.Column("metadata", Text, nullable=False)        # canonical JSON string
    created_at = db.Column(DateTime, nullable=False, default=utcnow)
    prev_hash = db.Column(String(64), nullable=False)
    entry_hash = db.Column(String(64), nullable=False, unique=True)

    actor = db.relationship("User", foreign_keys=[actor_id], viewonly=True)
    document = db.relationship("Document", foreign_keys=[document_id], viewonly=True)
    version = db.relationship("DocumentVersion", foreign_keys=[version_id], viewonly=True)


class AuditChainState(db.Model):
    __tablename__ = "audit_chain_state"
    __table_args__ = (_OPTS,)

    chain_id = db.Column(String(32), primary_key=True)
    latest_sequence = db.Column(BigInteger, nullable=False, default=0)
    latest_hash = db.Column(String(64), nullable=False)
    updated_at = db.Column(DateTime, nullable=False, default=utcnow, onupdate=utcnow)
