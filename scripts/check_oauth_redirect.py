#!/usr/bin/env python
"""Follow the app's own Google sign-in redirect and report what Google says.

This proves the whole chain works without anybody signing in:

1. the app issues a redirect to Google's authorisation endpoint,
2. Google accepts that URL (a 200 consent page rather than an error such as
   ``redirect_uri_mismatch`` or ``invalid_request``).

Run it through ``mise run check-oauth-redirect``.
"""

from __future__ import annotations

import sys
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.core.config import get_settings  # noqa: E402


def main() -> int:
    settings = get_settings()
    api_base = settings.public_base_url.rstrip("/")
    print(f"App API      : {api_base}")
    print(f"Frontend     : {settings.frontend_url}")
    print(f"Redirect URI : {api_base}/api/auth/google/callback\n")

    with httpx.Client(timeout=20.0, follow_redirects=False) as client:
        response = client.get(f"{api_base}/api/auth/google/login")
        print(f"GET /api/auth/google/login -> HTTP {response.status_code}")

        if response.status_code not in (302, 303, 307):
            print(f"  [FAIL] expected a redirect, got HTTP {response.status_code}")
            print(f"         {response.text[:300]}")
            return 1

        location = response.headers.get("location", "")
        parsed = httpx.URL(location)
        print(f"  [ok]  redirects to {parsed.host}{parsed.path}")
        print(f"        client_id    = {parsed.params.get('client_id')}")
        print(f"        redirect_uri = {parsed.params.get('redirect_uri')}")
        print(f"        scope        = {parsed.params.get('scope')}")
        print(f"        hd           = {parsed.params.get('hd')}")
        print(f"        state cookie = {bool(response.cookies.get('orderup_oauth_state'))}")

        # Now ask Google what it makes of that URL. Google answers with a
        # redirect to its sign-in page, so the chain is followed.
        with httpx.Client(timeout=20.0, follow_redirects=True) as browser:
            google = browser.get(location)
            final = str(google.url)
            text = google.text

        print(f"\nGoogle says: HTTP {google.status_code}, final page {final[:120]}")

        problems = []
        for marker, meaning in (
            ("redirect_uri_mismatch", "the redirect URI is not registered in the console"),
            ("invalid_client", "the client id is unknown to Google"),
            ("invalid_request", "Google rejected the authorisation request"),
            ("Access blocked", "the app is not authorised for this scope or the account"),
            ("not allowlisted", "the app is in 'Testing' mode and this account is not a test user"),
            ("403 Forbidden", "Google refused the request"),
        ):
            if marker in text:
                problems.append(f"{meaning} ('{marker}')")
                print(f"  [note] {meaning} ('{marker}')")

        if problems:
            print("  [FAIL] Google did not accept the authorisation URL")
            return 1

        if google.status_code == 200:
            if "signin" in final or "ServiceLogin" in final:
                print("  [ok]   Google accepted the URL and asked for a sign-in")
                print("         (a browser without a Google session always lands here)")
            else:
                print("  [ok]   Google accepted the authorisation URL and rendered a page")
            print("\nThe sign-in chain is wired up correctly. Opening it in a browser and")
            print("completing the consent screen is the last step, and it needs a human.")
            return 0

        print("  [FAIL] Google did not accept the authorisation URL")
        return 1


if __name__ == "__main__":
    sys.exit(main())
