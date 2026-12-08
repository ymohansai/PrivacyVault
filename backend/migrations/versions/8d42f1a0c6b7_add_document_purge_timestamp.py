"""Add permanent-purge timestamp for soft-deleted documents.

Revision ID: 8d42f1a0c6b7
Revises: ff1c729c7ec1
"""
from alembic import op
import sqlalchemy as sa


revision = "8d42f1a0c6b7"
down_revision = "ff1c729c7ec1"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("documents", schema=None) as batch_op:
        batch_op.add_column(sa.Column("purged_at", sa.DateTime(), nullable=True))
        batch_op.create_index("ix_documents_deleted_purge", ["is_deleted", "deleted_at", "purged_at"], unique=False)


def downgrade():
    with op.batch_alter_table("documents", schema=None) as batch_op:
        batch_op.drop_index("ix_documents_deleted_purge")
        batch_op.drop_column("purged_at")
