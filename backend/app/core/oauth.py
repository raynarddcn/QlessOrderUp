"""The Google OAuth clients.

There are **two**, and they are not interchangeable:

* ``google`` — for students and staff. It carries the ``hd`` hint, so the
  account chooser is pre-filtered to the NTHU domain.
* ``google_vendor`` — for vendors and administrators. It has **no** hint,
  because a vendor does not have an NTHU account.

The second one matters more than it looks. An OAuth client created inside the
NTHU Workspace is restricted by Google to that Workspace's accounts, so a
vendor with a personal address never reaches our code at all -- Google turns
them away at the consent screen. A client created in a personal Google Cloud
project accepts any Google account.

The vendor client is optional: without it, the vendor sign-in falls back to
the ordinary client, so nothing breaks before you have made the second one.
"""

from __future__ import annotations

from authlib.integrations.starlette_client import OAuth

from app.core.config import get_settings

_oauth = OAuth()
_registered: set[str] = set()

#: The name of the client used for students and staff.
CONSUMER_CLIENT = "google"

#: The name of the client used for vendors and administrators.
VENDOR_CLIENT = "google_vendor"


def _register(name: str, client_id: str, client_secret: str) -> None:
    """Register one client with Authlib, once."""
    if name in _registered or not client_id or not client_secret:
        return
    _oauth.register(
        name=name,
        client_id=client_id,
        client_secret=client_secret,
        server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
        client_kwargs={"scope": "openid email profile"},
    )
    _registered.add(name)


def get_oauth_registry() -> OAuth:
    """The Authlib registry, with every client that is configured."""
    settings = get_settings()
    _register(CONSUMER_CLIENT, settings.google_client_id, settings.google_client_secret)
    _register(
        VENDOR_CLIENT,
        settings.google_vendor_client_id,
        settings.google_vendor_client_secret,
    )
    return _oauth


def client_for(kind: str) -> str:
    """Which client a sign-in should use.

    ``kind`` is ``"consumer"`` or ``"vendor"``. The vendor client is used
    when it is configured; otherwise the ordinary one is used, so the vendor
    button always works.
    """
    settings = get_settings()
    if kind == "vendor" and settings.google_vendor_client_id and settings.google_vendor_client_secret:
        return VENDOR_CLIENT
    return CONSUMER_CLIENT


def client_configured(kind: str) -> bool:
    """Whether a sign-in of this kind can be started at all."""
    settings = get_settings()
    if kind == "vendor" and settings.google_vendor_client_id and settings.google_vendor_client_secret:
        return True
    return settings.google_oauth_configured
