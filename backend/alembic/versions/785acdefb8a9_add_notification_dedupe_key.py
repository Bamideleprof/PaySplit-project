"""add notification dedupe key

Revision ID: 785acdefb8a9
Revises: 7522b3218b3d
"""

from alembic import op
import sqlalchemy as sa

revision = "785acdefb8a9"
down_revision = "7522b3218b3d"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("notifications") as batch_op:
        batch_op.add_column(
            sa.Column("dedupe_key", sa.String(length=150), nullable=True),
        )
        batch_op.create_unique_constraint(
            "uq_notifications_dedupe_key",
            ["dedupe_key"],
        )


def downgrade() -> None:
    with op.batch_alter_table("notifications") as batch_op:
        batch_op.drop_constraint(
            "uq_notifications_dedupe_key",
            type_="unique",
        )
        batch_op.drop_column("dedupe_key")
