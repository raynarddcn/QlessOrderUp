#!/usr/bin/env python
"""Check that the Google OAuth configuration actually works.

The script never prints the client secret. It reports:

1. whether the settings are loaded and complete,
2. whether Google's endpoints are reachable from this machine,
3. whether the client id and secret are accepted by Google (a deliberately
   invalid authorization code is exchanged; Google answers ``invalid_grant``
   when the credentials are good and ``invalid_client`` when they are not),
4. the exact authorisation URL and redirect URI to register in the Google
   Cloud console.

Run it through ``mise run check-oauth``.
"""

from __future__ import annotations

import sys
from pathlib import Path
from urllib.parse import urlencode

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.core.config import get_settings  # noqa: E402

DISCOVERY_URL = "https://accounts.google.com/.well-known/openid-configuration"
TOKEN_URL = "https://oauth2.googleapis.com/token"
AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"


def ok(label: str, detail: str = "") -> None:
    print(f"  [ok]   {label}{(' -- ' + detail) if detail else ''}")


def warn(label: str, detail: str = "") -> None:
    print(f"  [warn] {label}{(' -- ' + detail) if detail else ''}")


def fail(label: str, detail: str = "") -> None:
    print(f"  [FAIL] {label}{(' -- ' + detail) if detail else ''}")


def main() -> int:
    settings = get_settings()
    redirect_uri = f"{settings.public_base_url.rstrip('/')}/api/auth/google/callback"

    print("Google OAuth configuration check\n")

    # 1. Configuration
    print("1. Configuration")
    if not settings.google_oauth_configured:
        fail(
            "GOOGLE_CLIENT_ID / GOOGLE_CLIENT_SECRET are missing",
            "copy .env.example to .env and fill both in",
        )
        return 1
    ok("client id and secret are set", settings.google_client_id)
    ok("redirect URI", redirect_uri)
    ok("hosted-domain hint (hd)", settings.google_hd or "(none)")
    ok("frontend base URL", settings.frontend_base_url)

    with httpx.Client(timeout=20.0) as client:
        # 2. Reachability
        print("\n2. Connectivity to Google")
        try:
            discovery = client.get(DISCOVERY_URL)
            discovery.raise_for_status()
            ok("discovery document reachable", DISCOVERY_URL)
        except httpx.HTTPError as error:
            fail("discovery document unreachable", f"{type(error).__name__}: {error}")
            return 1

        endpoints = discovery.json()
        token_endpoint = endpoints.get("token_endpoint", TOKEN_URL)
        authorize_endpoint = endpoints.get("authorization_endpoint", AUTH_URL)

        # 3. Are the credentials themselves accepted?
        print("\n3. Credential check (exchanging a deliberately invalid code)")
        try:
            response = client.post(
                token_endpoint,
                data={
                    "code": "invalid-code-for-connectivity-check",
                    "client_id": settings.google_client_id,
                    "client_secret": settings.google_client_secret,
                    "redirect_uri": redirect_uri,
                    "grant_type": "authorization_code",
                },
            )
        except httpx.HTTPError as error:
            fail("token endpoint unreachable", f"{type(error).__name__}: {error}")
            return 1

        body = response.json() if response.content else {}
        error_code = body.get("error", "")
        if response.status_code == 400 and error_code == "invalid_grant":
            ok(
                "Google accepted the client id and secret",
                "the code was rejected as expected, which means the credentials are valid",
            )
        elif error_code == "invalid_client":
            fail(
                "Google rejected the client id or secret",
                "check the client id, the secret, and that they belong to the same project",
            )
            return 1
        elif response.status_code == 200:  # pragma: no cover - impossible with a fake code
            warn("Google returned a token for a fake code", "unexpected -- verify the setup")
        else:
            warn(
                "unexpected answer from Google",
                f"HTTP {response.status_code} {error_code or response.text[:120]}",
            )

    # 4. What to register in the console
    print("\n4. Register this redirect URI in the Google Cloud console")
    print(f"     Authorized redirect URI : {redirect_uri}")
    print("     (APIs and services -> Credentials -> your OAuth client -> Authorized redirect URIs)")
    print("\n5. Authorisation URL to open in a browser")
    query = urlencode(
        {
            "client_id": settings.google_client_id,
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "scope": "openid email profile",
            "access_type": "offline",
            "prompt": "select_account",
            "hd": settings.google_hd,
        }
    )
    print(f"     {AUTH_URL}?{query}")
    print("\nNote: an OAuth client in 'Testing' mode only allows listed test users.")
    print("Add the account you want to use under 'Test users' in the console.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
