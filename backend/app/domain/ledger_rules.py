
"""Double-entry invariants for immutable ledger journals."""

Line = tuple[str, str, int]


class UnbalancedJournal(ValueError):
    pass


def validate_journal(lines: list[Line]) -> None:
    if not isinstance(lines, list) or len(lines) < 2:
        raise UnbalancedJournal("A journal needs at least two lines.")

    debits = credits = 0

    for account_code, direction, amount in lines:
        if not isinstance(account_code, str) or not account_code.strip():
            raise UnbalancedJournal("Every journal line needs an account code.")

        if not (
            account_code.startswith("SYSTEM:")
            or account_code.startswith("USER:")
        ):
            raise UnbalancedJournal("Invalid ledger account code.")

        if type(amount) is not int or amount <= 0:
            raise UnbalancedJournal("Amounts must be positive integers (kobo).")

        if direction == "debit":
            debits += amount
        elif direction == "credit":
            credits += amount
        else:
            raise UnbalancedJournal("Direction must be 'debit' or 'credit'.")

    if debits != credits:
        raise UnbalancedJournal(
            f"Journal not balanced: debits {debits} != credits {credits}."
        )
