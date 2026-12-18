"""add admin payin tracking

Revision ID: a41d9c72e630
Revises: 785acdefb8a9
"""

from alembic import op
import sqlalchemy as sa


revision = "a41d9c72e630"
down_revision = "785acdefb8a9"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "admin_payins",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "admin_id",
            sa.Integer(),
            sa.ForeignKey("users.id"),
            nullable=False,
        ),
        sa.Column(
            "user_id",
            sa.Integer(),
            sa.ForeignKey("users.id"),
            nullable=False,
        ),
        sa.Column("amount_kobo", sa.BigInteger(), nullable=False),
        sa.Column(
            "status",
            sa.String(length=20),
            server_default="pending",
            nullable=False,
        ),
        sa.Column(
            "transaction_id",
            sa.Integer(),
            sa.ForeignKey("transactions.id"),
            nullable=True,
        ),
        sa.Column("provider_reference", sa.String(length=60), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("confirmed_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint(
            "transaction_id",
            name="uq_admin_payins_transaction_id",
        ),
    )

    op.create_index("ix_admin_payins_admin_id", "admin_payins", ["admin_id"])
    op.create_index("ix_admin_payins_user_id", "admin_payins", ["user_id"])
    op.create_index("ix_admin_payins_status", "admin_payins", ["status"])
    op.create_index(
        "ix_admin_payins_provider_reference",
        "admin_payins",
        ["provider_reference"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_admin_payins_provider_reference",
        table_name="admin_payins",
    )
    op.drop_index("ix_admin_payins_status", table_name="admin_payins")
    op.drop_index("ix_admin_payins_user_id", table_name="admin_payins")
    op.drop_index("ix_admin_payins_admin_id", table_name="admin_payins")
    op.drop_table("admin_payins")
