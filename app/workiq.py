"""Delegated Microsoft Work IQ REST transport for the isolated desktop pilot."""
import os
import re
from uuid import UUID

import msal
import requests

from .planner import ProviderError

BASE = "https://workiq.svc.cloud.microsoft/rest/conversations"
SCOPE = "api://workiq.svc.cloud.microsoft/WorkIQAgent.Ask"


def settings():
    names = ("PMO_TENANT_ID", "PMO_CLIENT_ID", "PMO_TEST_USER_OID")
    missing = [name for name in names if not os.environ.get(name)]
    if os.getenv("PMO_SYNTHETIC_ISOLATION") != "confirmed":
        missing.append("PMO_SYNTHETIC_ISOLATION=confirmed")
    if missing:
        raise ProviderError("Missing configuration: " + ", ".join(missing))
    try:
        return tuple(str(UUID(os.environ[name])) for name in names)
    except ValueError:
        raise ProviderError("Tenant, client and user object IDs must be GUIDs") from None


def sign_in():
    tenant, client, user = settings()
    try:
        app = msal.PublicClientApplication(
            client, authority=f"https://login.microsoftonline.com/{tenant}",
            exclude_scopes=["offline_access"], timeout=15,
        )
        result = app.acquire_token_interactive(scopes=[SCOPE], prompt="select_account", timeout=180)
    except Exception:
        raise ProviderError("Entra sign-in failed. Check network, tenant and desktop redirect URI.") from None
    if not result.get("access_token"):
        codes = result.get("error_codes") or []
        code = str(codes[0]) if codes else ""
        suffix = f" AADSTS{code}" if code.isdecimal() else ""
        raise ProviderError("Entra did not issue a delegated token." + suffix)
    claims = result.get("id_token_claims", {})
    if claims.get("tid") != tenant or claims.get("oid") != user:
        raise ProviderError("Sign-in does not match the configured isolated tenant and test user")
    if "scope" in result and not any(s in (SCOPE, "WorkIQAgent.Ask") for s in result["scope"].split()):
        raise ProviderError("Required delegated permission missing")
    return WorkIQ(result["access_token"])


class WorkIQ:
    def __init__(self, token):
        self._token = token

    def post(self, suffix, body):
        try:
            response = requests.post(
                BASE + suffix, json=body, headers={"Authorization": "Bearer " + self._token},
                timeout=(10, min(90, max(1, int(os.getenv("PMO_TIMEOUT", "60"))))), allow_redirects=False,
            )
            if response.status_code not in (200, 201):
                if "QuotaExhausted" in response.text:
                    raise ProviderError("Work IQ quota exhausted. Check credits and spending policy.")
                raise ProviderError(f"Work IQ HTTP {response.status_code}")
            payload = response.json()
        except (requests.RequestException, ValueError):
            raise ProviderError("Work IQ network error, timeout or invalid JSON envelope") from None
        if not isinstance(payload, dict):
            raise ProviderError("Unexpected Work IQ response")
        return payload

    def ask(self, prompt):
        # Send one bounded decision per conversation. No shared provider history.
        cid = self.post("", {}).get("id")
        if not isinstance(cid, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,256}", cid):
            raise ProviderError("Invalid Work IQ conversation ID")
        reply = self.post(f"/{cid}/chat", {
            "message": {"text": prompt},
            "locationHint": {"timeZone": "Asia/Bangkok"},
            "contextualResources": {"webContext": {"isWebEnabled": False}},
        })
        messages = reply.get("messages")
        if not isinstance(messages, list) or not messages or not isinstance(messages[-1], dict):
            raise ProviderError("Missing Copilot response")
        message = messages[-1]
        label = message.get("sensitivityLabel") or {}
        if (not isinstance(label, dict) or any(label.values()) or message.get("attributions")
                or any(message.get("adaptiveCards") or [])):
            raise ProviderError("Unexpected grounding or sensitivity label. Stop and review isolation.")
        text = message.get("text")
        if not isinstance(text, str) or text == prompt or len(text) > 4096:
            raise ProviderError("Unexpected Copilot response text")
        return text


if __name__ == "__main__":
    try:
        settings()
    except ProviderError as error:
        raise SystemExit(str(error))
    print("Local settings present. Sign-in, consent, isolation and credits are unverified.")
