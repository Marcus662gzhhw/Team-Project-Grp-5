"""
speech_logic.py — pure, offline speech-parsing helpers.

No robot SDK imports.  No global mutable state.
All public functions are deterministic and side-effect-free.
"""

from __future__ import annotations

import difflib
import re
from typing import Iterable, Optional

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

WAKE_PHRASE: str = "hello"

# Real ASR renders the wake word with spelling variants. "hello" also avoids
# colliding with the robot's native "hey mini" assistant wake word.
_WAKE_VARIANTS: tuple[str, ...] = ("hello", "hallo", "hullo")

# Strip everything that is not a word char or space (ASR adds "." and ",").
_PUNCT_RE = re.compile(r"[^\w\s]")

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

# A flight code looks like 1-3 airline letters + 1-4 digits (BA115, SQ318, QR845).
_FLIGHT_CODE_RE = re.compile(r"^[A-Z]{1,3}\d{1,4}$")
# Leading filler words the ASR may prepend before a bare code ("flight EK120").
_CODE_FILLER: frozenset[str] = frozenset({"flight"})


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


def _strip_punct(text: str) -> str:
    return re.sub(r"\s+", " ", _PUNCT_RE.sub(" ", text)).strip()


def _find_wake(lowered: str) -> Optional[int]:
    """Return the end index just past the first wake variant, else None."""
    for variant in _WAKE_VARIANTS:
        idx = lowered.find(variant)
        if idx != -1:
            return idx + len(variant)
    return None


def has_wake_phrase(text: str) -> bool:
    """Return True when *text* contains a wake-phrase variant (case-insensitive)."""
    lowered = _strip_punct(text.strip().lower())
    return _find_wake(lowered) is not None


def extract_flight_code(text: str) -> Optional[str]:
    """
    Return the normalised flight-code token that follows the wake phrase.

    Returns None when the wake phrase is absent or nothing follows it.
    Tolerant of ASR punctuation ("ba115.", "B, a 115") and wake variants
    ("hey minnie").

    Examples
    --------
    >>> extract_flight_code("hey mini TR123")
    'TR123'
    >>> extract_flight_code("Hey Minnie ba115.")
    'BA115'
    >>> extract_flight_code("the weather is nice")
    None
    """
    lowered = _strip_punct(text.strip().lower())

    end = _find_wake(lowered)
    if end is None:
        return None

    after_phrase = lowered[end:]
    tokens = [t for t in after_phrase.split() if t]

    if not tokens:
        return None

    normalised = _normalise_tokens(tokens)
    return "".join(normalised)


def extract_bare_flight_code(text: str) -> Optional[str]:
    """
    Extract a flight code from an utterance that has NO wake phrase.

    Used for the two-step flow: real ASR often splits "hey mini EK120" into
    two events ("hey minnie" then "ek 120"). After the wake phrase is heard,
    the next utterance is passed here.

    Returns the normalised code ONLY if it looks like a flight code
    (1-3 letters + 1-4 digits); otherwise None, so stray chatter is ignored.

    Examples
    --------
    >>> extract_bare_flight_code("EK 120.")
    'EK120'
    >>> extract_bare_flight_code("flight sq318")
    'SQ318'
    >>> extract_bare_flight_code("okay that's that's")
    None
    """
    cleaned = _strip_punct(text.strip().lower())
    tokens = [t for t in cleaned.split() if t]
    if tokens and tokens[0] in _CODE_FILLER:
        tokens = tokens[1:]
    if not tokens:
        return None
    candidate = "".join(_normalise_tokens(tokens))
    return candidate if _FLIGHT_CODE_RE.match(candidate) else None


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


def best_flight_match(text: str, candidates: Iterable[str]) -> Optional[str]:
    """Pick the closest known flight code for a noisy ASR utterance.

    The Alpha Mini transcribes the airline letters poorly ("QR" -> "you are")
    but reliably captures the flight-number digits. The schedule is a small
    known set, so we match against it instead of trusting the transcription:

    1. Exact normalised match wins immediately.
    2. Digit anchor: a digit run in the utterance that equals a known flight's
       number selects that flight (unique -> return it).
    3. Otherwise fall back to the closest fuzzy match above a threshold.

    Returns the matched candidate (as supplied) or None.
    """
    known = list(candidates)
    if not text or not known:
        return None

    norm = normalize_flight_code(text)
    if norm in known:
        return norm

    utter_runs = set(re.findall(r"\d+", norm))

    number_to_codes: dict[str, list[str]] = {}
    for code in known:
        match = re.search(r"\d+", code)
        if match:
            number_to_codes.setdefault(match.group(), []).append(code)

    digit_matches: list[str] = []
    for run in utter_runs:
        for code in number_to_codes.get(run, []):
            if code not in digit_matches:
                digit_matches.append(code)

    if len(digit_matches) == 1:
        return digit_matches[0]
    if len(digit_matches) > 1:
        return max(
            digit_matches,
            key=lambda c: difflib.SequenceMatcher(None, norm, c).ratio(),
        )

    best = max(known, key=lambda c: difflib.SequenceMatcher(None, norm, c).ratio())
    if difflib.SequenceMatcher(None, norm, best).ratio() >= 0.6:
        return best
    return None
