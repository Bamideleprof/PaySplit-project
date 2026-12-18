import httpx

from app.core.config import settings
from app.providers.base import (
    IdentityResult,
    LivenessResult,
    ProviderError,
    ProviderUnavailable,
)


class DojahProvider:
    """Nigeria: BVN/NIN lookup and selfie verification."""

    name = "dojah"

    @staticmethod
    def _identity_endpoint(id_type: str, liveness: bool = False) -> tuple[str, str]:
        if id_type == "bvn":
            if liveness:
                return "/v1/kyc/bvn/verify", "bvn"
            return "/api/v1/kyc/bvn/full", "bvn"

        if id_type == "nin":
            if liveness:
                return "/api/v1/kyc/nin/verify", "nin"
            return "/api/v1/kyc/nin", "nin"

        raise ProviderError(
            "Unsupported identity type. Expected 'bvn' or 'nin'."
        )

    def _call(self, method: str, path: str, **kwargs) -> dict:
        if not (settings.dojah_app_id and settings.dojah_secret_key):
            raise ProviderError(
                "Dojah is not configured "
                "(set DOJAH_APP_ID and DOJAH_SECRET_KEY)."
            )

        try:
            with httpx.Client(
                base_url=settings.dojah_base_url,
                headers={
                    "Authorization": settings.dojah_secret_key,
                    "AppId": settings.dojah_app_id,
                },
                timeout=30,
            ) as client:
                resp = client.request(method, path, **kwargs)

        except httpx.HTTPError as exc:
            raise ProviderUnavailable(str(exc)) from exc

        if resp.status_code >= 500:
            raise ProviderUnavailable(f"Dojah error {resp.status_code}")

        try:
            body = resp.json()
        except ValueError as exc:
            if resp.status_code >= 400:
                body = {}
            else:
                raise ProviderError(
                    "Dojah returned an invalid JSON response."
                ) from exc

        if resp.status_code >= 400:
            message = (
                body.get("error")
                if isinstance(body, dict)
                else None
            )
            raise ProviderError(
                message or f"Dojah error {resp.status_code}"
            )

        if not isinstance(body, dict):
            raise ProviderError(
                "Dojah returned an invalid response structure."
            )

        entity = body.get("entity", body)

        if not isinstance(entity, dict):
            raise ProviderError(
                "Dojah returned an invalid entity response."
            )

        return entity

    def lookup_identity(self, id_type: str, number: str) -> IdentityResult:
        path, key = self._identity_endpoint(id_type)

        entity = self._call(
            "GET",
            path,
            params={key: number},
        )

        last_name = (
            entity.get("last_name")
            if id_type == "bvn"
            else entity.get("surname") or entity.get("last_name")
        )

        first_name = entity.get("first_name")

        found = (
            isinstance(first_name, str)
            and bool(first_name.strip())
            and isinstance(last_name, str)
            and bool(last_name.strip())
        )

        return IdentityResult(
            found,
            first_name,
            last_name,
            entity.get("reference"),
        )

    def verify_liveness(
        self,
        id_type: str,
        number: str,
        selfie_b64: str,
    ) -> LivenessResult:
        path, key = self._identity_endpoint(id_type, liveness=True)

        if "," in selfie_b64:
            selfie_b64 = selfie_b64.split(",", 1)[1]

        entity = self._call(
            "POST",
            path,
            json={
                key: number,
                "selfie_image": selfie_b64,
            },
        )

        verification = entity.get("selfie_verification")

        if not isinstance(verification, dict):
            raise ProviderError(
                "Dojah returned an invalid selfie verification response."
            )

        match = verification.get("match")

        if not isinstance(match, bool):
            raise ProviderError(
                "Dojah returned an invalid selfie match result."
            )

        confidence = verification.get("confidence_value")

        if confidence is not None and (
            isinstance(confidence, bool)
            or not isinstance(confidence, (int, float))
        ):
            raise ProviderError(
                "Dojah returned an invalid selfie confidence value."
            )

        return LivenessResult(
            approved=match,
            pending_review=False,
            confidence=confidence,
            reason=(
                None if match
                else "Selfie did not match the ID photo."
            ),
            detail={"confidence": confidence},
        )
