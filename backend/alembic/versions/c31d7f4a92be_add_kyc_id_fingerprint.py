"""Store a keyed fingerprint of the verified identity number, never the number itself.

Revision ID: c31d7f4a92be
Revises: b72e91c4f0a6
"""
from alembic import op
import sqlalchemy as sa

revision = "c31d7f4a92be"
down_revision = "b72e91c4f0a6"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("kyc_records", sa.Column("id_fingerprint", sa.String(length=64), nullable=True))


def downgrade() -> None:
    op.drop_column("kyc_records", "id_fingerprint")
