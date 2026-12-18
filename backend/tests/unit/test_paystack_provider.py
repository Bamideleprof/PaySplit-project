
from collections import deque

import httpx
import pytest

from app.providers.base import (
    ProviderError,
    ProviderNotFound,
    ProviderUnavailable,
)
from app.providers.paystack import PaystackProvider


class FakeResponse:
    def __init__(self, status_code, body):
        self.status_code = status_code
        self.body = body

    def json(self):
        return self.body


class FakeClient:
    def __init__(self, responses, calls):
        self.responses = responses
        self.calls = calls

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def request(self, method, path, **kwargs):
        self.calls.append({
            "method": method,
            "path": path,
            **kwargs,
        })

        result = self.responses.popleft()

        if isinstance(result, Exception):
            raise result

        return result


@pytest.fixture
def provider_client(monkeypatch):
    responses = deque()
    calls = []

    monkeypatch.setattr(
        "app.providers.paystack.settings.paystack_secret_key",
        "sk_test_unit_dummy",
    )

    def fake_client(*args, **kwargs):
        return FakeClient(responses, calls)

    monkeypatch.setattr(
        "app.providers.paystack.httpx.Client",
        fake_client,
    )

    return responses, calls


def response(status_code=200, data=None, message="Success"):
    return FakeResponse(
        status_code,
        {
            "status": status_code < 400,
            "message": message,
            "data": data or {},
        },
    )


def test_reuses_existing_customer_virtual_account(provider_client):
    responses, calls = provider_client

    responses.append(response(data={
        "customer_code": "CUS_EXISTING",
        "dedicated_account": {
            "account_number": "1234567890",
            "account_name": "Ada Obi",
            "active": True,
            "assigned": True,
            "bank": {"name": "Test Bank"},
        },
    }))

    result = PaystackProvider().create_salary_account(
        "ada@example.com",
        "Ada",
        "Obi",
        "08012345678",
    )

    assert result.customer_code == "CUS_EXISTING"
    assert result.status == "active"
    assert result.account_number == "1234567890"
    assert result.account_name == "Ada Obi"
    assert result.bank_name == "Test Bank"

    assert len(calls) == 1
    assert calls[0]["method"] == "GET"
    assert calls[0]["path"] == "/customer/ada%40example.com"


def test_requests_virtual_account_for_existing_customer(provider_client):
    responses, calls = provider_client

    responses.extend([
        response(data={
            "customer_code": "CUS_EXISTING",
            "dedicated_account": None,
        }),
        response(data={
            "account_number": "9876543210",
            "account_name": "Ada Obi",
            "bank": {"name": "Test Bank"},
        }),
    ])

    result = PaystackProvider().create_salary_account(
        "ada@example.com",
        "Ada",
        "Obi",
        None,
    )

    assert result.customer_code == "CUS_EXISTING"
    assert result.status == "active"
    assert result.account_number == "9876543210"

    assert len(calls) == 2
    assert calls[0]["method"] == "GET"
    assert calls[1]["method"] == "POST"
    assert calls[1]["path"] == "/dedicated_account"

    assert calls[1]["json"]["customer"] == "CUS_EXISTING"


def test_creates_customer_only_after_customer_not_found(provider_client):
    responses, calls = provider_client

    responses.extend([
        FakeResponse(404, {
            "status": False,
            "message": "Customer not found",
        }),
        response(data={
            "customer_code": "CUS_NEW",
        }),
        response(data={
            "account_number": "1231231231",
            "account_name": "Ada Obi",
            "bank": {"name": "Test Bank"},
        }),
    ])

    result = PaystackProvider().create_salary_account(
        "ada@example.com",
        "Ada",
        "Obi",
        "08012345678",
    )

    assert result.customer_code == "CUS_NEW"
    assert result.status == "active"

    assert len(calls) == 3

    assert calls[0]["method"] == "GET"
    assert calls[1]["method"] == "POST"
    assert calls[1]["path"] == "/customer"

    assert calls[1]["json"] == {
        "email": "ada@example.com",
        "first_name": "Ada",
        "last_name": "Obi",
        "phone": "08012345678",
    }

    assert calls[2]["path"] == "/dedicated_account"


def test_does_not_create_customer_after_authentication_failure(provider_client):
    responses, calls = provider_client

    responses.append(FakeResponse(401, {
        "status": False,
        "message": "Invalid key",
    }))

    with pytest.raises(ProviderError):
        PaystackProvider().create_salary_account(
            "ada@example.com",
            "Ada",
            "Obi",
            None,
        )

    assert len(calls) == 1
    assert calls[0]["method"] == "GET"


def test_network_timeout_is_provider_unavailable(provider_client):
    responses, calls = provider_client

    responses.append(
        httpx.TimeoutException("Request timed out")
    )

    with pytest.raises(ProviderUnavailable):
        PaystackProvider().create_salary_account(
            "ada@example.com",
            "Ada",
            "Obi",
            None,
        )

    assert len(calls) == 1


def test_pending_virtual_account_assignment(provider_client):
    responses, calls = provider_client

    responses.extend([
        response(data={
            "customer_code": "CUS_PENDING",
        }),
        response(data={}),
    ])

    result = PaystackProvider().create_salary_account(
        "ada@example.com",
        "Ada",
        "Obi",
        None,
    )

    assert result.customer_code == "CUS_PENDING"
    assert result.status == "pending"
    assert result.account_number is None
    assert len(calls) == 2


def test_duplicate_transfer_reference_is_uncertain(provider_client):
    responses, calls = provider_client

    responses.append(FakeResponse(400, {
        "status": False,
        "message": "Duplicate reference",
    }))

    with pytest.raises(ProviderUnavailable):
        PaystackProvider().initiate_transfer(
            "RCP_123",
            50000,
            "TRANSFER_123",
            "Salary payment",
        )

    assert len(calls) == 1
    assert calls[0]["method"] == "POST"
    assert calls[0]["path"] == "/transfer"


def test_rate_limit_is_provider_unavailable(provider_client):
    responses, calls = provider_client

    responses.append(FakeResponse(429, {
        "status": False,
        "message": "Too many requests",
    }))

    with pytest.raises(ProviderUnavailable):
        PaystackProvider().list_banks()

    assert len(calls) == 1

def test_charge_webhook_keeps_existing_data_id_event_identity():
    payload = {
        "event": "charge.success",
        "data": {
            "id": 987654321,
            "reference": "PAY-123",
            "customer": {"customer_code": "CUS_123"},
        },
    }

    result = PaystackProvider().parse_webhook(payload)

    assert result.event_id == "charge.success:987654321"


def test_webhook_uses_reference_when_data_id_is_missing():
    payload = {
        "event": "transfer.success",
        "data": {"reference": "TRANSFER-123"},
    }

    result = PaystackProvider().parse_webhook(payload)

    assert result.event_id == "transfer.success:TRANSFER-123"


def test_identical_assignment_failure_payloads_have_same_event_identity():
    payload = {
        "event": "dedicatedaccount.assign.failed",
        "data": {
            "customer": {"customer_code": "CUS_123"},
            "message": "Assignment failed",
        },
    }

    first = PaystackProvider().parse_webhook(payload)
    second = PaystackProvider().parse_webhook(payload)

    assert first.event_id == second.event_id
    assert first.event_id.startswith(
        "dedicatedaccount.assign.failed:"
    )
    assert "CUS_123" not in first.event_id


def test_distinct_assignment_failure_payloads_for_same_customer_are_distinct():
    first_payload = {
        "event": "dedicatedaccount.assign.failed",
        "data": {
            "customer": {"customer_code": "CUS_123"},
            "message": "Assignment failed",
            "attempt": 1,
        },
    }
    second_payload = {
        "event": "dedicatedaccount.assign.failed",
        "data": {
            "customer": {"customer_code": "CUS_123"},
            "message": "Assignment failed",
            "attempt": 2,
        },
    }

    first = PaystackProvider().parse_webhook(first_payload)
    second = PaystackProvider().parse_webhook(second_payload)

    assert first.event_id != second.event_id

