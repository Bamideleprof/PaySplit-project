"""Add admin pay-in reconciliation fields.

Revision ID: b72e91c4f0a6
Revises: a41d9c72e630
"""

from alembic import op
import sqlalchemy as sa


revision = "b72e91c4f0a6"
down_revision = "a41d9c72e630"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "admin_payins",
        sa.Column("candidate_provider_reference", sa.String(length=60), nullable=True),
    )
    op.create_index(
        "ix_admin_payins_candidate_provider_reference",
        "admin_payins",
        ["candidate_provider_reference"],
    )

    op.add_column(
        "admin_payins",
        sa.Column("confirmed_by", sa.Integer(), nullable=True),
    )
    op.create_foreign_key(
        "fk_admin_payins_confirmed_by_users",
        "admin_payins",
        "users",
        ["confirmed_by"],
        ["id"],
    )
    op.create_index(
        "ix_admin_payins_confirmed_by",
        "admin_payins",
        ["confirmed_by"],
    )


def downgrade() -> None:
    op.drop_index("ix_admin_payins_confirmed_by", table_name="admin_payins")
    op.drop_constraint(
        "fk_admin_payins_confirmed_by_users",
        "admin_payins",
        type_="foreignkey",
    )
    op.drop_column("admin_payins", "confirmed_by")

    op.drop_index(
        "ix_admin_payins_candidate_provider_reference",
        table_name="admin_payins",
    )
    op.drop_column("admin_payins", "candidate_provider_reference")
