import pytest

from app.domain.money import format_naira, naira_to_kobo, percent_of, percent_to_bp


def test_no_float_drift():
    assert naira_to_kobo("0.1") + naira_to_kobo("0.2") == naira_to_kobo("0.3")
    assert naira_to_kobo(850000) == 85_000_000


def test_rejects_sub_kobo():
    with pytest.raises(ValueError):
        naira_to_kobo("1.234")


def test_percent():
    assert percent_to_bp(12.5) == 1250
    assert percent_of(600_000_00, 1000) == 60_000_00


def test_format():
    assert format_naira(85_000_000) == "NGN 850,000"
