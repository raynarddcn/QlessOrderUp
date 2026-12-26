"""Tests for the translation catalogue."""

from __future__ import annotations

import re
from pathlib import Path

from app.core import i18n

#: The keys the interface asks for by hand, and the ones it builds from a
#: status. A missing key shows as the key itself on screen, so every one of
#: them has to be in both catalogues.
FRONTEND = Path(__file__).resolve().parents[2] / "frontend" / "src"

#: The statuses a ticket or an order can be in, and the group statuses.
STATUS_VALUES = (
    "pending",
    "paid",
    "cash_due",
    "cooking",
    "ready",
    "picked_up",
    "no_show",
    "cancelled",
    "unpaid",
    "failed",
    "expired",
    "refused",
    "pending_payment",
    "confirmed",
    "completed",
)


def _used_keys() -> set[str]:
    """Every key the frontend asks the catalogue for.

    Only the calls on the i18n store count -- the components have their
    own ``emit('something')`` with a name that looks the same.
    """
    keys: set[str] = set()
    for path in list(FRONTEND.rglob("*.vue")) + list(FRONTEND.rglob("*.ts")):
        text = path.read_text(encoding="utf-8")
        keys |= set(re.findall(r"\bi18n\.t\(\s*'([^']+)'", text))
        keys |= set(re.findall(r'\bi18n\.t\(\s*"([^"]+)"', text))
    return keys


def test_english_and_chinese_are_different() -> None:
    english = i18n.strings("en")
    chinese = i18n.strings("zh_TW")
    assert english["nav.home"] == "Home"
    assert chinese["nav.home"] == "首頁"


def test_switching_the_language_back_works() -> None:
    """The catalogue is cached, so one language must not poison the other."""
    i18n.strings("zh_TW")
    assert i18n.strings("en")["nav.home"] == "Home"
    assert i18n.strings("zh_TW")["nav.home"] == "首頁"
    assert i18n.strings("en")["nav.home"] == "Home"


def test_an_unknown_language_falls_back_to_english() -> None:
    assert i18n.strings("klingon")["nav.home"] == "Home"
    assert i18n.strings(None)["nav.home"] == "Home"


def test_both_catalogues_have_the_same_keys() -> None:
    """A missing key would show as the key itself on screen."""
    english = i18n.strings("en")
    chinese = i18n.strings("zh_TW")
    assert set(english) == set(chinese)


def test_every_key_the_interface_uses_is_in_the_catalogue() -> None:
    """The keys the screens ask for must exist, in both languages."""
    english = i18n.strings("en")
    chinese = i18n.strings("zh_TW")
    missing = sorted(key for key in _used_keys() if key not in english or key not in chinese)
    assert not missing, f"these keys are missing: {missing}"


def test_every_status_has_a_wording() -> None:
    """The screens build the key from the status, so each one needs a name."""
    english = i18n.strings("en")
    chinese = i18n.strings("zh_TW")
    missing = sorted(
        f"order.status.{status}"
        for status in STATUS_VALUES
        if f"order.status.{status}" not in english or f"order.status.{status}" not in chinese
    )
    assert not missing, f"these statuses have no wording: {missing}"


def test_the_catalogue_is_re_read_when_the_file_changes(tmp_path, monkeypatch) -> None:
    """Editing a wording must not need the server restarted."""
    import json

    directory = tmp_path / "locale"
    directory.mkdir()
    path = directory / "en.json"
    path.write_text(json.dumps({"nav.home": "Home"}), encoding="utf-8")

    monkeypatch.setattr(i18n, "LOCALE_DIR", directory)
    i18n._cache.clear()

    assert i18n.strings("en")["nav.home"] == "Home"

    # A change on disk is picked up without a restart.
    path.write_text(json.dumps({"nav.home": "Start"}), encoding="utf-8")
    import os

    os.utime(path, (0, 0))
    assert i18n.strings("en")["nav.home"] == "Start"

    i18n._cache.clear()
