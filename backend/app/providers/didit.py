"""Didit hosted verification (international: ID document + liveness). The user is sent to Didit's page and
Didit calls our webhook with the decision. Signature: X-Signature-V2 = HMAC-SHA256 over the canonical JSON body."""
import hashlib
import hmac
import json
import time

import httpx

from app.core.config import settings
from app.providers.base import HostedResult, ProviderError, ProviderUnavailable


def canonical_json(obj) -> str:
    """Sorted keys, compact separators, unicode preserved, whole-valued floats shortened to ints."""
    def norm(v):
        if isinstance(v, float) and v.is_integer():
            return int(v)
        if isinstance(v, dict):
            return {k: norm(x) for k, x in v.items()}
        if isinstance(v, list):
            return [norm(x) for x in v]
        return v
    return json.dumps(norm(obj), sort_keys=True, separators=(",", ":"), ensure_ascii=False)


class DiditProvider:
    name = "didit"
    TOLERANCE_SECONDS = 300

    def start_session(self, user_ref: str, callback_url: str) -> tuple[str, str]:
        if not (settings.didit_api_key and settings.didit_workflow_id):
            raise ProviderError("Didit is not configured (set DIDIT_API_KEY and DIDIT_WORKFLOW_ID).")
        try:
            resp = httpx.post(f"{settings.didit_base_url}/session/", timeout=20,
                              headers={"x-api-key": settings.didit_api_key, "Content-Type": "application/json"},
                              json={"workflow_id": settings.didit_workflow_id, "vendor_data": user_ref, "callback": callback_url})
        except httpx.HTTPError as exc:
            raise ProviderUnavailable(str(exc)) from exc
        if resp.status_code >= 500:
            raise ProviderUnavailable(f"Didit error {resp.status_code}")
        if resp.status_code >= 400:
            raise ProviderError(f"Didit rejected the request ({resp.status_code}).")
        data = resp.json()
        return data["session_id"], data["url"]

    def verify_webhook(self, raw_body: bytes, headers) -> bool:
        secret = settings.didit_webhook_secret
        sig = headers.get("x-signature-v2", "")
        if not secret or not sig:
            return False
        ts = headers.get("x-timestamp")
        if ts:  # reject stale (replayed) deliveries
            try:
                if abs(time.time() - int(ts)) > self.TOLERANCE_SECONDS:
                    return False
            except ValueError:
                return False
        try:
            body = canonical_json(json.loads(raw_body))
        except ValueError:
            return False
        expected = hmac.new(secret.encode(), body.encode("utf-8"), hashlib.sha256).hexdigest()
        return hmac.compare_digest(expected, sig)

    def parse_webhook(self, payload: dict) -> HostedResult:
        raw_status = str(payload.get("status", "")).lower()
        status = {"approved": "approved", "declined": "declined", "in review": "in_review",
                  "abandoned": "abandoned", "expired": "abandoned"}.get(raw_status, "other")
        sid = str(payload.get("session_id", ""))
        return HostedResult(sid, str(payload.get("vendor_data", "")), status, str(payload.get("event_id") or f"didit:{sid}:{raw_status}"))
