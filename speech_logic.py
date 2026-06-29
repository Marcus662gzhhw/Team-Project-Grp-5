"""
speech_logic.py — pure, offline speech-parsing helpers.

No robot SDK imports.  No global mutable state.
All public functions are deterministic and side-effect-free.
"""

from __future__ import annotations

from typing import Optional

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

WAKE_PHRASE: str = "hey mini"

# Spoken English digit words → digit characters.
# Only single digits are supported; compound words ("twenty-three") are not
# expected from ASR in the context of IATA/ICAO flight codes.
_DIGIT_WORDS: dict[str, str] = {
    "zero": "0",
    "one": "1",
    "two": "2",
    "three": "3",
    "four": "4",
    "five": "5",
    "six": "6",
    "seven": "7",
    "eight": "8",
    "nine": "9",
}

_AFFIRMATIVE: frozenset[str] = frozenset({"yes"})
_NEGATIVE: frozenset[str] = frozenset({"no"})


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _normalise_tokens(tokens: list[str]) -> list[str]:
    """Convert each token: digit-word → digit char, otherwise uppercase."""
    result: list[str] = []
    for token in tokens:
        lowered = token.lower()
        if lowered in _DIGIT_WORDS:
            result.append(_DIGIT_WORDS[lowered])
        else:
            result.append(token.upper())
    return result


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def has_wake_phrase(text: str) -> bool:
    """Return True when *text* contains the wake phrase (case-insensitive)."""
    return WAKE_PHRASE in text.strip().lower()


def extract_flight_code(text: str) -> Optional[str]:
    """
    Return the normalised flight-code token that follows the wake phrase.

    Returns None when:
    - the wake phrase is absent, or
    - nothing follows the wake phrase.

    The returned string has no embedded spaces; digit words are collapsed to
    digit characters and all alphabetic characters are uppercased.

    Examples
    --------
    >>> extract_flight_code("hey mini TR123")
    'TR123'
    >>> extract_flight_code("hey mini tr 123")
    'TR123'
    >>> extract_flight_code("the weather is nice")
    None
    """
    lowered = text.strip().lower()
    phrase = WAKE_PHRASE  # e.g. "hey mini"

    if phrase not in lowered:
        return None

    # Find the position immediately after the wake phrase.
    after_phrase = lowered[lowered.index(phrase) + len(phrase):]

    # Tokenise on whitespace; drop empty strings from leading spaces.
    tokens = [t for t in after_phrase.split() if t]

    if not tokens:
        return None

    # Normalise all tokens, then join without spaces to form the flight code.
    normalised = _normalise_tokens(tokens)
    return "".join(normalised)


def normalize_flight_code(raw: str) -> str:
    """
    Normalise an already-extracted flight-code string.

    Collapses whitespace, uppercases letters, converts digit words.
    Intended for use when the caller already has a raw token and needs a
    stable form for downstream matching.

    Examples
    --------
    >>> normalize_flight_code("tr 123")
    'TR123'
    >>> normalize_flight_code("TR123")
    'TR123'
    """
    tokens = [t for t in raw.split() if t]
    normalised = _normalise_tokens(tokens)
    return "".join(normalised)


def classify_confirmation(text: str) -> Optional[str]:
    """
    Classify a short reply as 'yes', 'no', or None.

    Matching is case-insensitive and ignores surrounding whitespace.
    Returns None for anything that is neither a clear affirmative nor a
    clear negative (e.g. "maybe", empty string, flight code text).

    Examples
    --------
    >>> classify_confirmation("Yes")
    'yes'
    >>> classify_confirmation("NO")
    'no'
    >>> classify_confirmation("maybe")
    None
    """
    normalised = text.strip().lower()
    if normalised in _AFFIRMATIVE:
        return "yes"
    if normalised in _NEGATIVE:
        return "no"
    return None
