#!/usr/bin/env python
"""Print the redirect URIs to register in the Google Cloud console.

Google matches the redirect URI **exactly** -- a different host, a different
scheme, a different port or a trailing slash is a different URI, and the
console answers "400 redirect_uri_mismatch".

Run it and copy the lines into the console:

    APIs and services -> Credentials -> your OAuth client -> Authorized
    redirect URIs.

Run it through ``mise run check-oauth-redirects``.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.core.config import get_settings  # noqa: E402
from app.core.oauth import CONSUMER_CLIENT, VENDOR_CLIENT  # noqa: E402


def main() -> int:
    settings = get_settings()
    base = settings.public_base_url.rstrip("/")

    print("Register these redirect URIs in the Google Cloud console.\n")
    print(f"  PUBLIC_BASE_URL is {base}\n")

    print(f"  The {CONSUMER_CLIENT} client (students and staff)")
    print(f"    {base}/api/auth/google/callback")
    print(f"    also add, if you use it:")
    print(f"      {base.replace('localhost', '127.0.0.1')}/api/auth/google/callback")
    print()

    print(f"  The {VENDOR_CLIENT} client (vendors and administrators)")
    print(f"    {base}/api/auth/google/vendor/callback")
    print(f"    also add, if you use it:")
    print(f"      {base.replace('localhost', '127.0.0.1')}/api/auth/google/vendor/callback")
    print()

    if settings.google_oauth_configured:
        print(f"  {CONSUMER_CLIENT} client id: {settings.google_client_id}")
    else:
        print(f"  {CONSUMER_CLIENT} client id: (not set)")

    if settings.google_vendor_oauth_configured:
        print(f"  {VENDOR_CLIENT} client id: {settings.google_vendor_client_id}")
    else:
        print(f"  {VENDOR_CLIENT} client id: (not set -- the vendor door falls back)")

    print()
    print("  When you demo through a tunnel, PUBLIC_BASE_URL has to be the tunnel")
    print("  URL, and that exact URL has to be registered as well.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
