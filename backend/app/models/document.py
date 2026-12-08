"""Document tables. Schema only in Phase 1; behaviour arrives in Phases 2-4."""
import uuid

from sqlalchemy import (BigInteger, Boolean, CheckConstraint, DateTime, ForeignKey,
                        Index, SmallInteger, String, UniqueConstraint)

from app.extensions import db
from app.utils import utcnow

PERMISSION_VIEW = "VIEW"
PERMISSION_DOWNLOAD = "DOWNLOAD"
_OPTS = {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"}


def _uuid() -> str:
    return str(uuid.uuid4())


class Document(db.Model):
    __tablename__ = "documents"
    __table_args__ = (Index("ix_documents_owner_deleted", "owner_id", "is_deleted"), _OPTS)

    id = db.Column(db.Integer, primary_key=True)
    uuid = db.Column(String(36), unique=True, nullable=False, default=_uuid)
    owner_id = db.Column(db.Integer, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    title = db.Column(String(255), nullable=False)
    description = db.Column(db.Text, nullable=True)
    current_version_id = db.Column(
        db.Integer,
        ForeignKey("document_versions.id", use_alter=True, name="fk_documents_current_version", ondelete="RESTRICT"),
        nullable=True,
    )
    created_at = db.Column(DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(DateTime, nullable=False, default=utcnow, onupdate=utcnow)
    is_deleted = db.Column(Boolean, nullable=False, default=False, server_default=db.false())
    deleted_at = db.Column(DateTime, nullable=True)
    purged_at = db.Column(DateTime, nullable=True)

    owner = db.relationship("User", foreign_keys=[owner_id])
    versions = db.relationship("DocumentVersion", foreign_keys="DocumentVersion.document_id", back_populates="document")
    current_version = db.relationship("DocumentVersion", foreign_keys=[current_version_id], post_update=True)


class DocumentVersion(db.Model):
    __tablename__ = "document_versions"
    __table_args__ = (UniqueConstraint("document_id", "version_number", name="uq_version_per_document"), _OPTS)

    id = db.Column(db.Integer, primary_key=True)
    uuid = db.Column(String(36), unique=True, nullable=False, default=_uuid)
    document_id = db.Column(db.Integer, ForeignKey("documents.id", ondelete="RESTRICT"), nullable=False, index=True)
    version_number = db.Column(SmallInteger, nullable=False)
    original_filename = db.Column(String(255), nullable=False)
    extension = db.Column(String(10), nullable=False)
    mime_type = db.Column(String(127), nullable=False)
    file_size = db.Column(BigInteger, nullable=False)
    storage_key = db.Column(String(128), unique=True, nullable=False)   # random; never exposed
    sha256 = db.Column(String(64), nullable=False)
    created_by = db.Column(db.Integer, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    created_at = db.Column(DateTime, nullable=False, default=utcnow)
    change_type = db.Column(String(20), nullable=False, default="UPLOAD")  # UPLOAD | REPLACE | RESTORE

    document = db.relationship("Document", foreign_keys=[document_id], back_populates="versions")
    creator = db.relationship("User", foreign_keys=[created_by])


class DocumentPermission(db.Model):
    __tablename__ = "document_permissions"
    __table_args__ = (
        # MySQL has no partial unique index: `active_key` is 1 while active and NULL once revoked,
        # and NULLs never collide, so only ONE active grant per (document, recipient) can exist.
        UniqueConstraint("document_id", "recipient_id", "active_key", name="uq_one_active_permission"),
        CheckConstraint("permission_type IN ('VIEW','DOWNLOAD')", name="ck_permission_type"),
        Index("ix_permissions_recipient_active", "recipient_id", "is_active"),
        _OPTS,
    )

    id = db.Column(db.Integer, primary_key=True)
    document_id = db.Column(db.Integer, ForeignKey("documents.id", ondelete="RESTRICT"), nullable=False)
    owner_id = db.Column(db.Integer, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    recipient_id = db.Column(db.Integer, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    permission_type = db.Column(String(10), nullable=False)
    is_active = db.Column(Boolean, nullable=False, default=True, server_default=db.true())
    active_key = db.Column(SmallInteger, nullable=True, default=1)
    created_at = db.Column(DateTime, nullable=False, default=utcnow)
    revoked_at = db.Column(DateTime, nullable=True)

    document = db.relationship("Document", foreign_keys=[document_id])
    recipient = db.relationship("User", foreign_keys=[recipient_id])
