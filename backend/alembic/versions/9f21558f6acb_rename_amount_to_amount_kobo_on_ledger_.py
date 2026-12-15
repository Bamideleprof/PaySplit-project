"""Compatibility revision for the amount_kobo schema.

The column rename was already applied before this migration was removed.
This revision is retained to preserve the Alembic migration history.
"""

revision = "9f21558f6acb"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
