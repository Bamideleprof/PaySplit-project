import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.domain.ledger_rules import Line
from app.models.ledger import LedgerAccount, LedgerEntry
from app.models.transaction import Transaction
from app.services import ledger_service


@pytest.fixture
def db():
    """In-memory SQLite for unit tests (sync, no Postgres needed)."""
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    session = Session()
    yield session
    session.close()


def test_balanced_journal_posts(db):
    txn = Transaction(
        reference="TEST-1",
        user_id=1,
        type="salary_inflow",
        status="pending",
        amount_kobo=100_000,
        description="Test credit",
        idempotency_key="test-1",
    )
    db.add(txn)
    db.flush()

    lines: list[Line] = [
        (ledger_service.POOL, "debit", 100_000),
        (ledger_service.salary_code(1), "credit", 100_000),
    ]
    ledger_service.post(db, txn, lines)
    db.commit()

    assert ledger_service.balance(db, ledger_service.salary_code(1)) == 100_000
    assert ledger_service.balance(db, ledger_service.POOL) == 100_000


def test_unbalanced_journal_rejected(db):
    txn = Transaction(
        reference="TEST-2", user_id=1, type="test", status="pending",
        amount_kobo=100_000, description="Bad", idempotency_key="test-2",
    )
    db.add(txn)
    db.flush()
    with pytest.raises(Exception):
        ledger_service.post(db, txn, [
            (ledger_service.POOL, "debit", 100_000),
            (ledger_service.salary_code(1), "credit", 50_000),
        ])


def test_idempotent_post_does_not_double_credit(db):
    txn = Transaction(
        reference="TEST-3", user_id=1, type="salary_inflow", status="pending",
        amount_kobo=100_000, description="Retry test", idempotency_key="test-3",
    )
    db.add(txn)
    db.flush()
    lines = [
        (ledger_service.POOL, "debit", 100_000),
        (ledger_service.salary_code(1), "credit", 100_000),
    ]
    ledger_service.post(db, txn, lines)
    ledger_service.post(db, txn, lines)  # second call is a no-op
    db.commit()

    assert ledger_service.balance(db, ledger_service.salary_code(1)) == 100_000


def test_overdraft_rejected(db):
    txn1 = Transaction(
        reference="TEST-4a", user_id=1, type="credit", status="pending",
        amount_kobo=50_000, description="Seed", idempotency_key="test-4a",
    )
    db.add(txn1)
    db.flush()
    ledger_service.post(db, txn1, [
        (ledger_service.POOL, "debit", 50_000),
        (ledger_service.salary_code(1), "credit", 50_000),
    ])

    txn2 = Transaction(
        reference="TEST-4b", user_id=1, type="transfer", status="pending",
        amount_kobo=100_000, description="Overdraw", idempotency_key="test-4b",
    )
    db.add(txn2)
    db.flush()
    with pytest.raises(ledger_service.InsufficientFunds):
        ledger_service.post(db, txn2, [
            (ledger_service.salary_code(1), "debit", 100_000),
            (ledger_service.POOL, "credit", 100_000),
        ])