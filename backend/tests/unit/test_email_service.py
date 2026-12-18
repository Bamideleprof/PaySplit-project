import pytest

from app.core.config import settings
from app.services import email_service


class FakeResponse:
    def __init__(self, error=None):
        self.error = error
        self.checked = False

    def raise_for_status(self):
        self.checked = True
        if self.error:
            raise self.error


def configure_brevo(monkeypatch):
    monkeypatch.setattr(settings, "app_env", "test")
    monkeypatch.setattr(settings, "brevo_api_key", "test-api-key")
    monkeypatch.setattr(settings, "email_from", "PaySplit <sender@example.test>")


def test_send_email_uses_brevo_transactional_api(monkeypatch):
    configure_brevo(monkeypatch)

    captured = {}
    fake_response = FakeResponse()

    def fake_post(url, **kwargs):
        captured["url"] = url
        captured.update(kwargs)
        return fake_response

    monkeypatch.setattr(email_service.httpx, "post", fake_post)

    email_service.send_email(
        "recipient@example.test",
        "Verify your email",
        "<p>Your verification code is 123456</p>",
    )

    assert captured["url"] == "https://api.brevo.com/v3/smtp/email"
    assert captured["headers"]["api-key"] == "test-api-key"
    assert captured["headers"]["content-type"] == "application/json"
    assert captured["json"]["sender"] == {
        "name": "PaySplit",
        "email": "sender@example.test",
    }
    assert captured["json"]["to"] == [
        {"email": "recipient@example.test"}
    ]
    assert captured["json"]["subject"] == "Verify your email"
    assert captured["json"]["htmlContent"] == (
        "<p>Your verification code is 123456</p>"
    )
    assert captured["timeout"] == 20.0
    assert fake_response.checked is True


def test_missing_api_configuration_fails_in_production(monkeypatch):
    configure_brevo(monkeypatch)
    monkeypatch.setattr(settings, "app_env", "production")
    monkeypatch.setattr(settings, "brevo_api_key", "")

    with pytest.raises(RuntimeError, match="BREVO_API_KEY"):
        email_service.send_email(
            "recipient@example.test",
            "Verify your email",
            "<p>123456</p>",
        )


def test_missing_api_configuration_logs_safely_in_development(
    monkeypatch, caplog
):
    configure_brevo(monkeypatch)
    monkeypatch.setattr(settings, "app_env", "development")
    monkeypatch.setattr(settings, "brevo_api_key", "")

    email_service.send_email(
        "recipient@example.test",
        "Verify your email",
        "<p>Secret code 123456</p>",
    )

    assert "EMAIL (development, not sent)" in caplog.text
    assert "123456" not in caplog.text
    assert "Secret code" not in caplog.text


def test_brevo_api_errors_are_propagated(monkeypatch):
    configure_brevo(monkeypatch)

    def fake_post(*args, **kwargs):
        return FakeResponse(error=RuntimeError("Brevo API error"))

    monkeypatch.setattr(email_service.httpx, "post", fake_post)

    with pytest.raises(RuntimeError, match="Brevo API error"):
        email_service.send_email(
            "recipient@example.test",
            "Verify your email",
            "<p>123456</p>",
        )
