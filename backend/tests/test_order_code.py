"""Tests for the order identifiers."""

from __future__ import annotations

from app.services import order_code


def test_a_code_has_the_right_shape() -> None:
    code = order_code.new_order_code()
    assert code.startswith("OU-")
    assert len(code) == len("OU-") + order_code.CODE_LENGTH + 1


def test_the_random_part_only_uses_unambiguous_characters() -> None:
    """The prefix is fixed and always in the same place; the body is not."""
    for _ in range(50):
        body = order_code.order_code_body(order_code.new_order_code())
        assert not set("ILOU") & set(body)


def test_codes_are_not_repeated() -> None:
    codes = {order_code.new_order_code() for _ in range(200)}
    assert len(codes) == 200


def test_a_valid_code_passes_the_check() -> None:
    code = order_code.new_order_code()
    assert order_code.is_valid_order_code(code) is True


def test_a_mistyped_code_is_caught() -> None:
    code = order_code.new_order_code()
    body = list(code[3:-1])
    # Change one character of the random part; the check character no longer
    # matches, so the app can say "that has a typo".
    body[0] = "0" if body[0] != "0" else "1"
    mistyped = code[:3] + "".join(body) + code[-1]
    assert order_code.is_valid_order_code(mistyped) is False


def test_a_wrong_check_character_is_caught() -> None:
    code = order_code.new_order_code()
    wrong = code[:-1] + ("0" if code[-1] != "0" else "1")
    assert order_code.is_valid_order_code(wrong) is False


def test_nonsense_codes_are_rejected() -> None:
    for code in ["", "nope", "OU-123", "XY-1234567", "OU-1234567"]:
        assert order_code.is_valid_order_code(code) is False


def test_the_check_character_survives_case_and_dashes() -> None:
    code = order_code.new_order_code()
    assert order_code.is_valid_order_code(code.lower()) is True
    assert order_code.is_valid_order_code(code.replace("-", "")) is True


def test_the_stall_short_code_comes_from_the_name() -> None:
    assert order_code.stall_short_code("Fresh Rice Bowls") == "FR"
    assert order_code.stall_short_code("Drinks") == "DR"
    assert order_code.stall_short_code("") == "XX"


def test_the_short_code_skips_the_words_without_letters() -> None:
    """*Noodles & Soups* must not become ``N&``."""
    assert order_code.stall_short_code("Noodles & Soups") == "NS"
    assert order_code.stall_short_code("Sandwiches & Toast") == "ST"
    assert order_code.stall_short_code("Drinks & Snacks") == "DS"


def test_the_short_code_is_always_readable() -> None:
    for name in ("Noodles & Soups", "Fresh Rice Bowls", "Drinks", "&", "A & B"):
        code = order_code.stall_short_code(name)
        assert code.isalnum(), f"{name!r} produced {code!r}"


def test_the_pickup_number_is_readable() -> None:
    assert order_code.format_pickup_number("FR", 12) == "FR-12"
