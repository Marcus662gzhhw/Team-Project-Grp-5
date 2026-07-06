"""flight_data.py — mtime-based hot-reloading flight-to-belt schedule.

The schedule is stored in a JSON file with belt directions and flight
assignments.  FlightSchedule re-reads that file only when its mtime
changes, and keeps the last successfully-parsed mapping if the new
content is malformed.

Typical usage
-------------
schedule = FlightSchedule("flights.json")
belt = schedule.lookup("ba 1 1 5")   # returns "A" (or None if not found)
"""

import json
import logging
import os
import re
from typing import Optional

logger = logging.getLogger(__name__)

# Maps spoken digit words to their digit characters.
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

_DIGIT_WORD_RE = re.compile(
    r"\b(" + "|".join(_DIGIT_WORDS.keys()) + r")\b",
    re.IGNORECASE,
)

_SCHEDULE_KEYS: set[str] = {"belts", "flights"}
_VALID_DIRECTIONS: set[str] = {"front", "back", "left", "right"}


def normalize_code(raw: str) -> str:
    """Return a canonical flight-code string for comparison.

    Steps applied in order:
    1. Strip leading/trailing whitespace.
    2. Collapse spoken digit words to their digit characters.
    3. Remove all remaining whitespace (handles "BA 1 1 5" → "BA115").
    4. Uppercase the result.
    """
    step = raw.strip()
    step = _DIGIT_WORD_RE.sub(lambda m: _DIGIT_WORDS[m.group(1).lower()], step)
    step = re.sub(r"\s+", "", step)
    return step.upper()


def _parse_schedule(path: str) -> tuple[dict[str, str], dict[str, str]]:
    """Load and validate the JSON schedule file.

    Returns normalized flight-to-belt and belt-to-direction mappings.
    Raises ValueError or json.JSONDecodeError on any problem so the
    caller can decide whether to keep the last-good mapping.
    """
    with open(path, encoding="utf-8") as fh:
        raw: object = json.load(fh)

    if not isinstance(raw, dict):
        raise ValueError(f"Schedule root must be a JSON object, got {type(raw).__name__}")

    actual_keys = set(raw.keys())
    if actual_keys != _SCHEDULE_KEYS:
        missing = _SCHEDULE_KEYS - actual_keys
        extra = actual_keys - _SCHEDULE_KEYS
        raise ValueError(f"Schedule must contain exactly belts and flights; missing={missing}, extra={extra}")

    belts = raw["belts"]
    flights = raw["flights"]
    if not isinstance(belts, dict):
        raise ValueError(f"Schedule belts must be a JSON object, got {type(belts).__name__}")
    if not isinstance(flights, dict):
        raise ValueError(f"Schedule flights must be a JSON object, got {type(flights).__name__}")

    belt_to_direction: dict[str, str] = {}
    for key, val in belts.items():
        if not isinstance(key, str):
            raise ValueError(f"Belt id key must be a string, got {type(key).__name__}: {key!r}")
        belt = key.strip().upper()
        if not belt:
            raise ValueError("Belt id must not be empty")
        if not isinstance(val, str):
            raise ValueError(f"Direction for belt {key!r} must be a string, got {type(val).__name__}: {val!r}")
        direction = val.strip().lower()
        if direction not in _VALID_DIRECTIONS:
            raise ValueError(f"Direction for belt {key!r} must be one of {_VALID_DIRECTIONS}, got {val!r}")
        belt_to_direction[belt] = direction

    flight_to_belt: dict[str, str] = {}
    for key, val in flights.items():
        if not isinstance(key, str):
            raise ValueError(f"Flight code key must be a string, got {type(key).__name__}: {key!r}")
        if not isinstance(val, str):
            raise ValueError(f"Belt for {key!r} must be a string, got {type(val).__name__}: {val!r}")
        belt = val.strip().upper()
        if belt not in belt_to_direction:
            raise ValueError(f"Flight {key!r} references unknown belt {val!r}")
        flight_to_belt[normalize_code(key)] = belt

    return flight_to_belt, belt_to_direction


class FlightSchedule:
    """Hot-reloading flight-code-to-belt mapping backed by a JSON file.

    Call ``lookup(code)`` from anywhere; the file is re-read only when
    its mtime has changed since the last successful load.
    """

    def __init__(self, path: str) -> None:
        self._path = path
        self._mtime_ns: Optional[int] = None  # nanosecond integer — exact equality
        self._flight_to_belt: dict[str, str] = {}
        self._belt_to_direction: dict[str, str] = {}
        # Eagerly load on construction so callers get immediate feedback.
        self._try_reload()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def lookup(self, raw_code: str) -> Optional[str]:
        """Return the belt letter for *raw_code*, or None if not found.

        The file is re-checked on every call; a reload only happens when
        the mtime has changed.
        """
        self._try_reload()
        return self._flight_to_belt.get(normalize_code(raw_code))

    def direction_for_belt(self, belt: str) -> Optional[str]:
        """Return the direction for *belt*, or None if not found."""
        self._try_reload()
        return self._belt_to_direction.get(belt.strip().upper())

    def lookup_belt_and_direction(self, raw_code: str) -> Optional[tuple[str, str]]:
        """Return (belt letter, direction) for *raw_code*, or None if not found."""
        self._try_reload()
        belt = self._flight_to_belt.get(normalize_code(raw_code))
        if belt is None:
            return None
        direction = self._belt_to_direction.get(belt)
        if direction is None:
            return None
        return belt, direction

    @property
    def mapping(self) -> dict[str, str]:
        """Read-only snapshot of the current in-memory mapping.

        Triggers a reload first so callers that enumerate flights (e.g. the
        matcher) see live edits, consistent with lookup().
        """
        self._try_reload()
        return dict(self._flight_to_belt)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _try_reload(self) -> None:
        """Reload the schedule file if its mtime has changed.

        Uses st_mtime_ns (integer nanoseconds) for exact equality so that
        a float round-trip through os.utime() cannot create a false positive.

        On any error (missing file, bad JSON, failed validation) the
        existing mapping is left untouched and a warning is logged.
        """
        try:
            current_mtime_ns: int = os.stat(self._path).st_mtime_ns
        except OSError as exc:
            logger.warning("Cannot stat schedule file %r: %s", self._path, exc)
            return

        if current_mtime_ns == self._mtime_ns:
            return  # file unchanged — skip the parse

        try:
            flight_to_belt, belt_to_direction = _parse_schedule(self._path)
        except (json.JSONDecodeError, ValueError, OSError) as exc:
            logger.warning(
                "Schedule reload failed for %r (keeping last-good mapping): %s",
                self._path,
                exc,
            )
            # Crucially: update mtime so we do NOT hammer the file on every
            # call when it is persistently broken.
            self._mtime_ns = current_mtime_ns
            return

        self._flight_to_belt = flight_to_belt
        self._belt_to_direction = belt_to_direction
        self._mtime_ns = current_mtime_ns
        logger.info("Schedule reloaded from %r (%d entries)", self._path, len(flight_to_belt))
