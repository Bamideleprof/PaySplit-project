"""Make webhook event uniqueness provider-specific."""

from alembic import op
from sqlalchemy import text

revision = "b7c4d2e9a1f0"
down_revision = "9f21558f6acb"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_unique_constraint(
        "uq_webhook_events_provider_event_id",
        "webhook_events",
        ["provider", "event_id"],
    )

    op.drop_constraint(
        "webhook_events_event_id_key",
        "webhook_events",
        type_="unique",
    )


def downgrade() -> None:
    bind = op.get_bind()

    duplicates = bind.execute(
        text(
            """
            SELECT event_id
            FROM webhook_events
            GROUP BY event_id
            HAVING COUNT(*) > 1
            LIMIT 1
            """
        )
    ).first()

    if duplicates:
        raise RuntimeError(
            "Cannot downgrade webhook uniqueness: duplicate event_id "
            "values exist across providers. Resolve duplicates first."
        )

    op.create_unique_constraint(
        "webhook_events_event_id_key",
        "webhook_events",
        ["event_id"],
    )

    op.drop_constraint(
        "uq_webhook_events_provider_event_id",
        "webhook_events",
        type_="unique",
    )
