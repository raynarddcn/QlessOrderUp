"""Tests for the translation catalogue."""

from __future__ import annotations

from app.core import i18n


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
