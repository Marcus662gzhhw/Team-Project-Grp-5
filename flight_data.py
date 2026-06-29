"""flight_data.py — mtime-based hot-reloading flight-to-belt schedule.

The schedule is stored in a JSON file as a flat mapping of flight code
to belt number (integer).  FlightSchedule re-reads that file only when
its mtime changes, and keeps the last successfully-parsed mapping if
the new content is malformed.

Typical usage
-------------
schedule = FlightSchedule("flights.json")
belt = schedule.lookup("ba 1 1 5")   # returns 5 (or None if not found)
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


def _parse_schedule(path: str) -> dict[str, int]:
    """Load and validate the JSON schedule file.

    Returns a dict mapping normalized flight codes to belt integers.
    Raises ValueError or json.JSONDecodeError on any problem so the
    caller can decide whether to keep the last-good mapping.
    """
    with open(path, encoding="utf-8") as fh:
        raw: object = json.load(fh)

    if not isinstance(raw, dict):
        raise ValueError(f"Schedule root must be a JSON object, got {type(raw).__name__}")

    result: dict[str, int] = {}
    for key, val in raw.items():
        if not isinstance(key, str):
            raise ValueError(f"Flight code key must be a string, got {type(key).__name__}: {key!r}")
        if not isinstance(val, int) or isinstance(val, bool):
            raise ValueError(f"Belt for {key!r} must be an integer, got {type(val).__name__}: {val!r}")
        result[normalize_code(key)] = val

    return result


class FlightSchedule:
    """Hot-reloading flight-code-to-belt mapping backed by a JSON file.

    Call ``lookup(code)`` from anywhere; the file is re-read only when
    its mtime has changed since the last successful load.
    """

    def __init__(self, path: str) -> None:
        self._path = path
        self._mtime_ns: Optional[int] = None  # nanosecond integer — exact equality
        self._mapping: dict[str, int] = {}
        # Eagerly load on construction so callers get immediate feedback.
        self._try_reload()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def lookup(self, raw_code: str) -> Optional[int]:
        """Return the belt number for *raw_code*, or None if not found.

        The file is re-checked on every call; a reload only happens when
        the mtime has changed.
        """
        self._try_reload()
        return self._mapping.get(normalize_code(raw_code))

    @property
    def mapping(self) -> dict[str, int]:
        """Read-only snapshot of the current in-memory mapping."""
        return dict(self._mapping)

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
            new_mapping = _parse_schedule(self._path)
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

        self._mapping = new_mapping
        self._mtime_ns = current_mtime_ns
        logger.info("Schedule reloaded from %r (%d entries)", self._path, len(new_mapping))
