"""Translation catalogue for the UI strings.

The frontend fetches these files instead of bundling an i18n library -- one
less dependency, and fewer JavaScript bytes in a repository that has to stay
above 50% Python.
"""

from __future__ import annotations

import json
from pathlib import Path

LOCALE_DIR = Path(__file__).resolve().parents[1] / "locale"

DEFAULT_LANG = "en"
SUPPORTED_LANGS = ("en", "zh_TW")

# The language a user sees by default, keyed by the domain of their email.
LANG_BY_DOMAIN = {
    "gapp.nthu.edu.tw": "zh_TW",
}

#: The catalogue that was read last, with the moment the file was written.
#: The file is read again when it changes, so editing a string does not need
#: the server to be restarted -- and a running server never serves a
#: wording that has been corrected.
_cache: dict[str, tuple[float, dict[str, str]]] = {}


def _load(lang: str) -> dict[str, str]:
    """Read the catalogue for ``lang``, re-reading it when the file changes."""
    path = LOCALE_DIR / f"{lang}.json"
    if not path.exists():
        return {}

    try:
        written = path.stat().st_mtime
    except OSError:
        return {}

    cached = _cache.get(lang)
    if cached is not None and cached[0] == written:
        return cached[1]

    with path.open(encoding="utf-8") as handle:
        catalogue = json.load(handle)
    _cache[lang] = (written, catalogue)
    return catalogue


def strings(lang: str | None) -> dict[str, str]:
    """Return the catalogue for ``lang``, falling back to English.

    The copy matters: the English catalogue is copied before the other
    language is laid over it, so updating one language in place cannot
    leave the other in the wrong language.
    """
    if not lang or lang not in SUPPORTED_LANGS:
        lang = DEFAULT_LANG
    catalogue = dict(_load(DEFAULT_LANG))
    catalogue.update(_load(lang))
    return catalogue


def detect_lang(email: str | None) -> str:
    """Guess a sensible default language from a user's email domain."""
    if not email or "@" not in email:
        return DEFAULT_LANG
    domain = email.rsplit("@", 1)[1].lower()
    return LANG_BY_DOMAIN.get(domain, DEFAULT_LANG)
