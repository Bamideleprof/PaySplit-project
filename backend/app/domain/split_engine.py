"""Pure split logic. No database, no network, no provider code. Integer kobo only.

Semantics (PRD FR-15/FR-19):
- Percent rules use the ORIGINAL salary as their base (rounded down).
- Rules run in priority order (1 = highest); ties go to the earlier-created rule.
- A rule is paid in full or skipped. Never partial. Evaluation then continues.
- Whatever is left stays in the salary account.
"""
from dataclasses import dataclass
from typing import Literal

Method = Literal["fixed", "percent"]


@dataclass(frozen=True)
class RuleSpec:
    rule_id: int
    priority: int
    created_seq: int  # creation order, for tie-breaks
    method: Method
    value: int  # kobo (fixed) or basis points (percent)


@dataclass(frozen=True)
class Outcome:
    rule_id: int
    requested: int
    allocated: int
    executed: bool
    available_before: int


def requested_amount(salary: int, rule: RuleSpec) -> int:
    return rule.value if rule.method == "fixed" else salary * rule.value // 10_000


def compute_split(salary: int, available: int, rules: list[RuleSpec]) -> tuple[list[Outcome], int]:
    """salary: original confirmed payment (percent base). available: funds that may be distributed.
    Returns (outcomes in execution order, remaining funds)."""
    if salary <= 0 or available < 0:
        raise ValueError("Salary must be positive and available funds cannot be negative.")
    remaining = min(available, salary) if available else 0
    outcomes: list[Outcome] = []
    for rule in sorted(rules, key=lambda r: (r.priority, r.created_seq, r.rule_id)):
        req = requested_amount(salary, rule)
        if req > 0 and req <= remaining:
            outcomes.append(Outcome(rule.rule_id, req, req, True, remaining))
            remaining -= req
        else:
            outcomes.append(Outcome(rule.rule_id, req, 0, False, remaining))
    return outcomes, remaining
