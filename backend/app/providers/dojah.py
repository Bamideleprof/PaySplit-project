import httpx

from app.core.config import settings
from app.providers.base import IdentityResult, LivenessResult, ProviderError, ProviderUnavailable


class DojahProvider:
    """Nigeria: BVN/NIN lookup + selfie match against the photo on file (the liveness/selfie step)."""
    name = "dojah"

    def _call(self, method: str, path: str, **kwargs) -> dict:
        if not (settings.dojah_app_id and settings.dojah_secret_key):
            raise ProviderError("Dojah is not configured (set DOJAH_APP_ID and DOJAH_SECRET_KEY).")
        try:
            with httpx.Client(
                base_url=settings.dojah_base_url,
                headers={"Authorization": settings.dojah_secret_key, "AppId": settings.dojah_app_id},
                timeout=30,
            ) as client:
                resp = client.request(method, path, **kwargs)
        except httpx.HTTPError as exc:
            raise ProviderUnavailable(str(exc)) from exc
        if resp.status_code >= 500:
            raise ProviderUnavailable(f"Dojah error {resp.status_code}")
        try:
            body = resp.json()
        except ValueError:
            body = {}
        if resp.status_code >= 400:
            raise ProviderError(body.get("error") or f"Dojah error {resp.status_code}")
        return body.get("entity", body)

    def lookup_identity(self, id_type: str, number: str) -> IdentityResult:
        path, key = ("/api/v1/kyc/bvn/full", "bvn") if id_type == "bvn" else ("/api/v1/kyc/nin", "nin")
        try:
            entity = self._call("GET", path, params={key: number})
        except ProviderError:
            return IdentityResult(False)
        return IdentityResult(True, entity.get("first_name"), entity.get("last_name"), entity.get("reference_id"))

    def verify_liveness(self, id_type: str, number: str, selfie_b64: str) -> LivenessResult:
        if "," in selfie_b64:  # strip data:image/jpeg;base64,
            selfie_b64 = selfie_b64.split(",", 1)[1]
        path, key = ("/api/v1/kyc/bvn/verify", "bvn") if id_type == "bvn" else ("/api/v1/kyc/nin/verify", "nin")
        entity = self._call("POST", path, json={key: number, "selfie_image": selfie_b64})
        sv = entity.get("selfie_verification") or {}
        confidence = sv.get("confidence_value")
        return LivenessResult(bool(sv.get("match")), False, confidence, None if sv.get("match") else "Selfie did not match the ID photo.",
                              {"confidence": confidence})
