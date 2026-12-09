"""Rename amount to amount_kobo on ledger and transactions

Revision ID: 9f21558f6acb
Revises: 0001
"""
from alembic import op
import sqlalchemy as sa

revision = '9f21558f6acb'
down_revision = '0001'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column('ledger_entries', 'amount', new_column_name='amount_kobo')
    op.alter_column('transactions', 'amount', new_column_name='amount_kobo')


def downgrade() -> None:
    op.alter_column('ledger_entries', 'amount_kobo', new_column_name='amount')
    op.alter_column('transactions', 'amount_kobo', new_column_name='amount')