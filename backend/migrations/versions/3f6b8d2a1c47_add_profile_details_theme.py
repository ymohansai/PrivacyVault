"""Add optional profile details, profile picture storage metadata, and theme preference.

Revision ID: 3f6b8d2a1c47
Revises: 8d42f1a0c6b7
"""
from alembic import op
import sqlalchemy as sa


revision = "3f6b8d2a1c47"
down_revision = "8d42f1a0c6b7"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("users", schema=None) as batch_op:
        batch_op.add_column(sa.Column("phone_number", sa.String(length=32), nullable=True))
        batch_op.add_column(sa.Column("gender", sa.String(length=24), nullable=True))
        batch_op.add_column(sa.Column("location", sa.String(length=120), nullable=True))
        batch_op.add_column(sa.Column("date_of_birth", sa.Date(), nullable=True))
        batch_op.add_column(sa.Column("profile_picture_key", sa.String(length=128), nullable=True))
        batch_op.add_column(sa.Column("profile_picture_mime", sa.String(length=32), nullable=True))
        batch_op.add_column(sa.Column("theme", sa.String(length=5), server_default="LIGHT", nullable=False))


def downgrade():
    with op.batch_alter_table("users", schema=None) as batch_op:
        batch_op.drop_column("theme")
        batch_op.drop_column("profile_picture_mime")
        batch_op.drop_column("profile_picture_key")
        batch_op.drop_column("date_of_birth")
        batch_op.drop_column("location")
        batch_op.drop_column("gender")
        batch_op.drop_column("phone_number")
