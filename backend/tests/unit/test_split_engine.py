from app.domain.split_engine import RuleSpec, compute_split

K = 100  # kobo per naira


def spec(i, prio, method, value, seq=None):
    return RuleSpec(i, prio, seq if seq is not None else i, method, value)


def test_brief_example_600k():
    rules = [spec(1, 1, "percent", 1000), spec(2, 2, "fixed", 100_000 * K), spec(3, 3, "fixed", 50_000 * K), spec(4, 4, "fixed", 200_000 * K)]
    out, remaining = compute_split(600_000 * K, 600_000 * K, rules)
    assert [o.allocated for o in out] == [60_000 * K, 100_000 * K, 50_000 * K, 200_000 * K]
    assert all(o.executed for o in out)
    assert remaining == 190_000 * K  # stays in the salary account


def test_rule_is_skipped_not_partially_paid():
    rules = [spec(1, 1, "fixed", 80_000 * K), spec(2, 2, "fixed", 50_000 * K), spec(3, 3, "fixed", 15_000 * K)]
    out, remaining = compute_split(100_000 * K, 100_000 * K, rules)
    assert [(o.executed, o.allocated) for o in out] == [(True, 80_000 * K), (False, 0), (True, 15_000 * K)]
    assert out[1].requested == 50_000 * K and out[1].available_before == 20_000 * K
    assert remaining == 5_000 * K


def test_percent_uses_original_salary_not_what_is_left():
    rules = [spec(1, 1, "fixed", 50_000 * K), spec(2, 2, "percent", 6000)]  # 60% of 100k = 60k, only 50k left
    out, remaining = compute_split(100_000 * K, 100_000 * K, rules)
    assert out[1].requested == 60_000 * K and not out[1].executed
    assert remaining == 50_000 * K


def test_priority_order_then_creation_order():
    rules = [spec(1, 5, "fixed", 10 * K, seq=0), spec(2, 1, "fixed", 10 * K, seq=1), spec(3, 1, "fixed", 10 * K, seq=0)]
    out, _ = compute_split(1000 * K, 1000 * K, rules)
    assert [o.rule_id for o in out] == [3, 2, 1]


def test_rounding_never_exceeds_funds():
    out, remaining = compute_split(1001, 1001, [spec(1, 1, "percent", 3333)])
    assert out[0].allocated == 333 and remaining == 668
    assert sum(o.allocated for o in out) + remaining == 1001


def test_limited_available_funds():
    out, remaining = compute_split(100_000 * K, 30_000 * K, [spec(1, 1, "fixed", 40_000 * K), spec(2, 2, "fixed", 30_000 * K)])
    assert [o.executed for o in out] == [False, True] and remaining == 0
