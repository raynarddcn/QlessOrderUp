"""Translation catalogue for the UI strings.

The frontend fetches these files instead of bundling an i18n library -- one
less dependency, and fewer JavaScript bytes in a repository that has to stay
above 50% Python.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

LOCALE_DIR = Path(__file__).resolve().parents[1] / "locale"

DEFAULT_LANG = "en"
SUPPORTED_LANGS = ("en", "zh_TW")

# The language a user sees by default, keyed by the domain of their email.
LANG_BY_DOMAIN = {
    "gapp.nthu.edu.tw": "zh_TW",
}


@lru_cache(maxsize=len(SUPPORTED_LANGS))
def _load(lang: str) -> dict[str, str]:
    path = LOCALE_DIR / f"{lang}.json"
    if not path.exists():
        return {}
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def strings(lang: str | None) -> dict[str, str]:
    """Return the catalogue for ``lang``, falling back to English.

    The copy matters: ``_load`` is cached, so updating the cached English
    catalogue in place would leave it in Chinese for good -- and switching
    the language back would change nothing.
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
