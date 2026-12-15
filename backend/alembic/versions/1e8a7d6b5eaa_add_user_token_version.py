
"""Add token version to users for session revocation."""

from alembic import op
import sqlalchemy as sa

revision = "1e8a7d6b5eaa"
down_revision = "b7c4d2e9a1f0"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column(
            "token_version",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),
    )


def downgrade() -> None:
    op.drop_column("users", "token_version")
