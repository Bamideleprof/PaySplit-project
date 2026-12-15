"""track salary dedicated account request state

Revision ID: 7522b3218b3d
Revises: 1e8a7d6b5eaa
"""
from alembic import op
import sqlalchemy as sa

revision = '7522b3218b3d'
down_revision = '1e8a7d6b5eaa'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "salary_accounts",
        sa.Column(
            "dedicated_account_requested",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )


def downgrade() -> None:
    op.drop_column("salary_accounts", "dedicated_account_requested")
