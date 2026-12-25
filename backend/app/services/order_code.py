"""Order identifiers.

Two identifiers, for two different jobs:

* the **order code** (``OU-7K3M9Q4``) is the permanent public identifier of
  an order. It appears in the URL of the receipt, is read aloud at the
  counter, and never changes.
* the **pickup number** (``FR-12``) is what the vendor calls. It counts up
  per stall, per day.

The order code is random rather than sequential on purpose: a sequential
number can be guessed, and guessing somebody else's order is not something
the app should make easy.
"""

from __future__ import annotations

import secrets

#: The alphabet used for the order code. It leaves out I, L, O and U,
#: because those are the characters people mix up when reading a code out
#: loud (1/I, 0/O).
ALPHABET = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"

#: How many random characters the code has.
CODE_LENGTH = 6

#: The prefix every order code starts with.
PREFIX = "OU"

#: How many characters the stall short code has.
SHORT_CODE_LENGTH = 2


def _random_part(length: int = CODE_LENGTH) -> str:
    """A random string from the code alphabet."""
    return "".join(secrets.choice(ALPHABET) for _ in range(length))


def _check_character(body: str) -> str:
    """The character that catches a mistyped code.

    It is the sum of the values of the body, modulo the size of the
    alphabet. Reading the wrong character at the counter is much more likely
    than a wrong code, so the app can say "that has a typo" instead of
    "no such order".
    """
    total = sum(ALPHABET.index(character) for character in body)
    return ALPHABET[total % len(ALPHABET)]


def new_order_code() -> str:
    """A fresh order code, e.g. ``OU-7K3M9Q4``."""
    body = _random_part()
    return f"{PREFIX}-{body}{_check_character(body)}"


def is_valid_order_code(code: str) -> bool:
    """Whether a code has the right shape and a correct check character."""
    if not code:
        return False
    normalised = code.strip().upper().replace("-", "")
    prefix, body = normalised[: len(PREFIX)], normalised[len(PREFIX) :]
    if prefix != PREFIX or len(body) != CODE_LENGTH + 1:
        return False
    if any(character not in ALPHABET for character in body):
        return False
    return _check_character(body[:-1]) == body[-1]


def order_code_body(code: str) -> str:
    """The random part of a code, without the prefix or the check character."""
    normalised = (code or "").strip().upper().replace("-", "")
    return normalised[len(PREFIX) : -1]


def stall_short_code(name: str) -> str:
    """The short code of a stall, e.g. ``FR`` for *Fresh Rice Bowls*.

    It is derived from the English name so that no extra column is needed.
    The first letters of the first two **words** are used; a one-word name
    gets its first two letters. Words without letters in them -- the ``&``
    in *Noodles & Soups*, say -- are skipped, or the code comes out as
    ``N&`` and the customer is left staring at it.
    """
    words = [word for word in (name or "").replace("-", " ").split() if word]
    # Only the words that carry letters can give a letter.
    words = [word for word in words if any(character.isalpha() for character in word)]
    if not words:
        # No letters to work with: a readable placeholder, so the pickup
        # label is never something like "---1".
        return "XX"
    if len(words) == 1:
        letters = words[0][:SHORT_CODE_LENGTH]
    else:
        letters = words[0][0] + words[1][0]
    return letters.upper().ljust(SHORT_CODE_LENGTH, "X")[:SHORT_CODE_LENGTH]


def format_pickup_number(short_code: str, number: int) -> str:
    """The pickup number as the customer sees it, e.g. ``FR-12``."""
    return f"{short_code}-{number}"
