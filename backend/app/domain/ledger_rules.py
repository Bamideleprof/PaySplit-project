"""Double-entry invariants. A journal is a list of (account_code, direction, amount_kobo)."""
Line = tuple[str, str, int]


class UnbalancedJournal(ValueError):
    pass


def validate_journal(lines: list[Line]) -> None:
    if len(lines) < 2:
        raise UnbalancedJournal("A journal needs at least two lines.")
    debits = credits = 0
    for _, direction, amount in lines:
        if not isinstance(amount, int) or amount <= 0:
            raise UnbalancedJournal("Amounts must be positive integers (kobo).")
        if direction == "debit":
            debits += amount
        elif direction == "credit":
            credits += amount
        else:
            raise UnbalancedJournal("Direction must be 'debit' or 'credit'.")
    if debits != credits:
        raise UnbalancedJournal(f"Journal not balanced: debits {debits} != credits {credits}.")
