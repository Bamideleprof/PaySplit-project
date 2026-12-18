from collections import deque

import httpx
import pytest

from app.core.config import settings
from app.providers.base import ProviderError, ProviderUnavailable
from app.providers.dojah import DojahProvider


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

    monkeypatch.setattr(settings, "dojah_app_id", "test-app-id")
    monkeypatch.setattr(settings, "dojah_secret_key", "test-secret")

    def fake_client(*args, **kwargs):
        return FakeClient(responses, calls)

    monkeypatch.setattr(
        "app.providers.dojah.httpx.Client",
        fake_client,
    )

    return responses, calls


def test_lookup_bvn_success(provider_client):
    responses, calls = provider_client

    responses.append(FakeResponse(200, {
        "entity": {
            "first_name": "Ada",
            "last_name": "Obi",
            "reference": "DOJAH_REF_1",
        },
    }))

    result = DojahProvider().lookup_identity("bvn", "12345678901")

    assert result.found is True
    assert result.first_name == "Ada"
    assert result.last_name == "Obi"
    assert result.provider_ref == "DOJAH_REF_1"

    assert calls[0]["method"] == "GET"
    assert calls[0]["path"] == "/api/v1/kyc/bvn/full"
    assert calls[0]["params"] == {"bvn": "12345678901"}


def test_lookup_nin_uses_nin_endpoint(provider_client):
    responses, calls = provider_client

    responses.append(FakeResponse(200, {
        "entity": {
            "first_name": "Ada",
            "surname": "Obi",
            "reference": "DOJAH_NIN_REF",
        },
    }))

    result = DojahProvider().lookup_identity("nin", "12345678901")

    assert result.found is True
    assert result.first_name == "Ada"
    assert result.last_name == "Obi"
    assert result.provider_ref == "DOJAH_NIN_REF"
    assert calls[0]["path"] == "/api/v1/kyc/nin"
    assert calls[0]["params"] == {"nin": "12345678901"}


def test_lookup_rejects_empty_identity_response(provider_client):
    responses, calls = provider_client
    responses.append(FakeResponse(200, {"entity": {}}))

    result = DojahProvider().lookup_identity("bvn", "12345678901")

    assert result.found is False
    assert result.first_name is None
    assert result.last_name is None


def test_lookup_rejects_incomplete_identity_response(provider_client):
    responses, calls = provider_client
    responses.append(FakeResponse(200, {
        "entity": {"first_name": "Ada"},
    }))

    result = DojahProvider().lookup_identity("bvn", "12345678901")

    assert result.found is False


def test_lookup_nin_accepts_sandbox_last_name_field(provider_client):
    responses, calls = provider_client

    responses.append(FakeResponse(200, {
        "entity": {
            "first_name": "Ada",
            "last_name": "Obi",
        },
    }))

    result = DojahProvider().lookup_identity("nin", "12345678901")

    assert result.found is True
    assert result.first_name == "Ada"
    assert result.last_name == "Obi"


def test_authentication_failure_raises_provider_error(provider_client):
    responses, calls = provider_client

    responses.append(FakeResponse(401, {
        "error": "Invalid credentials",
    }))

    with pytest.raises(ProviderError):
        DojahProvider().lookup_identity("bvn", "12345678901")

    assert len(calls) == 1


def test_server_error_raises_provider_unavailable(provider_client):
    responses, calls = provider_client

    responses.append(FakeResponse(500, {
        "error": "Internal server error",
    }))

    with pytest.raises(ProviderUnavailable):
        DojahProvider().lookup_identity("bvn", "12345678901")


def test_network_timeout_raises_provider_unavailable(provider_client):
    responses, calls = provider_client

    responses.append(httpx.TimeoutException("Request timed out"))

    with pytest.raises(ProviderUnavailable):
        DojahProvider().lookup_identity("bvn", "12345678901")


def test_liveness_request_strips_data_url_prefix(provider_client):
    responses, calls = provider_client

    responses.append(FakeResponse(200, {
        "entity": {
            "selfie_verification": {
                "match": True,
                "confidence_value": 99,
            },
        },
    }))

    result = DojahProvider().verify_liveness(
        "bvn",
        "12345678901",
        "data:image/jpeg;base64,TEST_IMAGE_DATA",
    )

    assert result.approved is True
    assert result.confidence == 99

    assert calls[0]["method"] == "POST"
    assert calls[0]["path"] == "/v1/kyc/bvn/verify"
    assert calls[0]["json"] == {
        "bvn": "12345678901",
        "selfie_image": "TEST_IMAGE_DATA",
    }


def test_missing_dojah_credentials_raise_provider_error(monkeypatch):
    monkeypatch.setattr(settings, "dojah_app_id", "")
    monkeypatch.setattr(settings, "dojah_secret_key", "")

    with pytest.raises(ProviderError, match="Dojah is not configured"):
        DojahProvider().lookup_identity("bvn", "12345678901")


def test_liveness_nin_uses_nin_endpoint_and_request_key(provider_client):
    responses, calls = provider_client

    responses.append(FakeResponse(200, {
        "entity": {
            "selfie_verification": {
                "match": True,
                "confidence_value": 98,
            },
        },
    }))

    result = DojahProvider().verify_liveness(
        "nin",
        "12345678901",
        "TEST_IMAGE_DATA",
    )

    assert result.approved is True
    assert result.confidence == 98

    assert calls[0]["method"] == "POST"
    assert calls[0]["path"] == "/api/v1/kyc/nin/verify"
    assert calls[0]["json"] == {
        "nin": "12345678901",
        "selfie_image": "TEST_IMAGE_DATA",
    }


def test_liveness_rejected_selfie_returns_not_approved(provider_client):
    responses, calls = provider_client

    responses.append(FakeResponse(200, {
        "entity": {
            "selfie_verification": {
                "match": False,
                "confidence_value": 12,
            },
        },
    }))

    result = DojahProvider().verify_liveness(
        "bvn",
        "12345678901",
        "TEST_IMAGE_DATA",
    )

    assert result.approved is False
    assert result.pending_review is False
    assert result.confidence == 12


@pytest.mark.parametrize(
    "verification",
    [
        None,
        {},
        {"confidence_value": 95},
        {"match": "true"},
    ],
)
def test_liveness_rejects_invalid_verification_response(
    provider_client,
    verification,
):
    responses, calls = provider_client

    responses.append(FakeResponse(200, {
        "entity": {
            "selfie_verification": verification,
        },
    }))

    with pytest.raises(ProviderError):
        DojahProvider().verify_liveness(
            "bvn",
            "12345678901",
            "TEST_IMAGE_DATA",
        )


@pytest.mark.parametrize(
    "body",
    [
        None,
        [],
        "unexpected response",
        123,
    ],
)
def test_lookup_rejects_non_object_response(provider_client, body):
    responses, calls = provider_client
    responses.append(FakeResponse(200, body))

    with pytest.raises(ProviderError, match="invalid response structure"):
        DojahProvider().lookup_identity("bvn", "12345678901")


@pytest.mark.parametrize(
    "entity",
    [
        None,
        [],
        "unexpected entity",
        123,
    ],
)
def test_lookup_rejects_non_object_entity(provider_client, entity):
    responses, calls = provider_client
    responses.append(FakeResponse(200, {"entity": entity}))

    with pytest.raises(ProviderError, match="invalid entity response"):
        DojahProvider().lookup_identity("bvn", "12345678901")


@pytest.mark.parametrize("id_type", ["passport", "", "BVN", "unknown"])
def test_lookup_rejects_unsupported_identity_type(
    provider_client,
    id_type,
):
    responses, calls = provider_client

    with pytest.raises(ProviderError, match="Unsupported identity type"):
        DojahProvider().lookup_identity(id_type, "12345678901")

    assert calls == []


@pytest.mark.parametrize("id_type", ["passport", "", "NIN", "unknown"])
def test_liveness_rejects_unsupported_identity_type(
    provider_client,
    id_type,
):
    responses, calls = provider_client

    with pytest.raises(ProviderError, match="Unsupported identity type"):
        DojahProvider().verify_liveness(
            id_type,
            "12345678901",
            "TEST_IMAGE_DATA",
        )

    assert calls == []


def test_liveness_rejects_non_object_entity(provider_client):
    responses, calls = provider_client
    responses.append(FakeResponse(200, {"entity": []}))

    with pytest.raises(ProviderError, match="invalid entity response"):
        DojahProvider().verify_liveness(
            "bvn",
            "12345678901",
            "TEST_IMAGE_DATA",
        )
