
import pytest

from app.domain.ledger_rules import UnbalancedJournal, validate_journal


def test_balanced_ok():
    validate_journal([
        ("SYSTEM:A", "debit", 100),
        ("USER:1:SALARY", "credit", 60),
        ("USER:2:SALARY", "credit", 40),
    ])


@pytest.mark.parametrize("lines", [
    [("SYSTEM:A", "debit", 100), ("USER:1:SALARY", "credit", 99)],
    [("SYSTEM:A", "debit", 100)],
    [("SYSTEM:A", "debit", 0), ("USER:1:SALARY", "credit", 0)],
    [("SYSTEM:A", "debit", 1.5), ("USER:1:SALARY", "credit", 1.5)],
    [("SYSTEM:A", "debit", True), ("USER:1:SALARY", "credit", True)],
    [("", "debit", 100), ("USER:1:SALARY", "credit", 100)],
    [("INVALID:A", "debit", 100), ("USER:1:SALARY", "credit", 100)],
    [("SYSTEM:A", "invalid", 100), ("USER:1:SALARY", "credit", 100)],
])
def test_invalid(lines):
    with pytest.raises(UnbalancedJournal):
        validate_journal(lines)


def test_empty_journal_rejected():
    with pytest.raises(UnbalancedJournal):
        validate_journal([])


def test_non_list_journal_rejected():
    with pytest.raises(UnbalancedJournal):
        validate_journal(None)
