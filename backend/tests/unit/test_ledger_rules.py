import pytest

from app.domain.ledger_rules import UnbalancedJournal, validate_journal


def test_balanced_ok():
    validate_journal([("A", "debit", 100), ("B", "credit", 60), ("C", "credit", 40)])


@pytest.mark.parametrize("lines", [
    [("A", "debit", 100), ("B", "credit", 99)],
    [("A", "debit", 100)],
    [("A", "debit", 0), ("B", "credit", 0)],
    [("A", "debit", 1.5), ("B", "credit", 1.5)],
])
def test_invalid(lines):
    with pytest.raises(UnbalancedJournal):
        validate_journal(lines)
