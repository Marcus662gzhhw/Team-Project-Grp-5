"""tests/test_flight_data.py — unittest suite for flight_data.py.

Coverage targets
----------------
- normalize_code: whitespace, case, spoken digit words, mixed input
- FlightSchedule.lookup: happy path, unknown code, case/spacing variants
- Hot-reload: mtime change triggers re-parse; stale mtime is a no-op
- Last-good fallback: malformed JSON keeps the previous mapping
- Removed code: code present in old mapping absent after valid reload
"""

import json
import os
import sys
import tempfile
import unittest

# Allow running from project root without installing the package.
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from flight_data import FlightSchedule, normalize_code


class TestNormalizeCode(unittest.TestCase):
    """normalize_code() unit tests."""

    def test_uppercase(self):
        self.assertEqual(normalize_code("ba115"), "BA115")

    def test_strips_surrounding_whitespace(self):
        self.assertEqual(normalize_code("  BA115  "), "BA115")

    def test_collapses_internal_spaces(self):
        # Voice input often inserts spaces between characters.
        self.assertEqual(normalize_code("BA 115"), "BA115")

    def test_spoken_digit_words_lowercase(self):
        self.assertEqual(normalize_code("BA one one five"), "BA115")

    def test_spoken_digit_words_mixed_case(self):
        self.assertEqual(normalize_code("BA One One Five"), "BA115")

    def test_spoken_digits_with_spaces(self):
        self.assertEqual(normalize_code("E K two zero two"), "EK202")

    def test_already_canonical(self):
        self.assertEqual(normalize_code("EK202"), "EK202")

    def test_zero_word(self):
        self.assertEqual(normalize_code("QR zero zero seven"), "QR007")

    def test_mixed_digits_and_words(self):
        # "SQ3 two one" → "SQ321"
        self.assertEqual(normalize_code("SQ3 two one"), "SQ321")


class TestFlightScheduleLookup(unittest.TestCase):
    """Lookup behaviour against a real temp file."""

    def setUp(self):
        self._tmp = tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False
        )
        json.dump({"BA115": 5, "EK202": 3}, self._tmp)
        self._tmp.flush()
        self._tmp.close()
        self._schedule = FlightSchedule(self._tmp.name)

    def tearDown(self):
        os.unlink(self._tmp.name)

    def test_exact_match(self):
        self.assertEqual(self._schedule.lookup("BA115"), 5)

    def test_lowercase_input(self):
        self.assertEqual(self._schedule.lookup("ba115"), 5)

    def test_spaced_input(self):
        self.assertEqual(self._schedule.lookup("BA 115"), 5)

    def test_spoken_digits(self):
        self.assertEqual(self._schedule.lookup("BA one one five"), 5)

    def test_unknown_code_returns_none(self):
        self.assertIsNone(self._schedule.lookup("XX999"))

    def test_unknown_code_does_not_raise(self):
        # Must not raise — just return None.
        result = self._schedule.lookup("ZZ000")
        self.assertIsNone(result)


class TestHotReload(unittest.TestCase):
    """mtime-based reload behaviour."""

    def _write_json(self, path: str, data: dict) -> None:
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(data, fh)

    # Microsecond-aligned so os.utime round-trips exactly on APFS (which
    # truncates sub-microsecond nanoseconds, breaking naive ns restoration).
    _APFS_SAFE_NS = 1_750_000_000_000_000_000

    def setUp(self):
        fd, self._path = tempfile.mkstemp(suffix=".json")
        os.close(fd)
        self._write_json(self._path, {"BA115": 5})
        os.utime(self._path, ns=(self._APFS_SAFE_NS, self._APFS_SAFE_NS))
        self._stable_ns = os.stat(self._path).st_mtime_ns
        self._schedule = FlightSchedule(self._path)

    def tearDown(self):
        os.unlink(self._path)

    def _bump_mtime(self, path: str) -> None:
        current_ns = os.stat(path).st_mtime_ns
        os.utime(path, ns=(current_ns + 2_000_000_000, current_ns + 2_000_000_000))

    def test_initial_load(self):
        self.assertEqual(self._schedule.lookup("BA115"), 5)

    def test_reload_after_mtime_change(self):
        self._write_json(self._path, {"EK202": 3})
        self._bump_mtime(self._path)

        self.assertEqual(self._schedule.lookup("EK202"), 3)

    def test_no_reload_without_mtime_change(self):
        self._write_json(self._path, {"EK202": 3})
        os.utime(self._path, ns=(self._stable_ns, self._stable_ns))

        self.assertEqual(self._schedule.lookup("BA115"), 5)
        self.assertIsNone(self._schedule.lookup("EK202"))

    def test_removed_code_gone_after_reload(self):
        # BA115 is present initially; after reload with new content it is gone.
        self.assertEqual(self._schedule.lookup("BA115"), 5)

        self._write_json(self._path, {"EK202": 3})
        self._bump_mtime(self._path)

        self.assertIsNone(self._schedule.lookup("BA115"))

    def test_reload_reflects_updated_belt(self):
        # Belt number for BA115 changes from 5 to 9.
        self._write_json(self._path, {"BA115": 9})
        self._bump_mtime(self._path)

        self.assertEqual(self._schedule.lookup("BA115"), 9)


class TestLastGoodFallback(unittest.TestCase):
    """Malformed or invalid JSON keeps the previous good mapping."""

    def _write_raw(self, path: str, content: str) -> None:
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(content)

    def _bump_mtime(self, path: str) -> None:
        current_ns = os.stat(path).st_mtime_ns
        os.utime(path, ns=(current_ns + 2_000_000_000, current_ns + 2_000_000_000))

    def setUp(self):
        fd, self._path = tempfile.mkstemp(suffix=".json")
        os.close(fd)
        with open(self._path, "w") as fh:
            json.dump({"BA115": 5}, fh)
        self._schedule = FlightSchedule(self._path)

    def tearDown(self):
        os.unlink(self._path)

    def test_malformed_json_keeps_last_good(self):
        self._write_raw(self._path, "{broken json{{")
        self._bump_mtime(self._path)

        # Last-good mapping must still be served.
        self.assertEqual(self._schedule.lookup("BA115"), 5)

    def test_wrong_root_type_keeps_last_good(self):
        # JSON array instead of object.
        self._write_raw(self._path, '["BA115", 5]')
        self._bump_mtime(self._path)

        self.assertEqual(self._schedule.lookup("BA115"), 5)

    def test_non_integer_belt_keeps_last_good(self):
        self._write_raw(self._path, '{"BA115": "carousel-5"}')
        self._bump_mtime(self._path)

        self.assertEqual(self._schedule.lookup("BA115"), 5)

    def test_valid_reload_after_bad_reload(self):
        # Bad file → last-good; then good file → new mapping.
        self._write_raw(self._path, "{bad}")
        self._bump_mtime(self._path)
        self._schedule.lookup("BA115")  # triggers failed reload

        with open(self._path, "w") as fh:
            json.dump({"SQ321": 2}, fh)
        self._bump_mtime(self._path)

        self.assertEqual(self._schedule.lookup("SQ321"), 2)
        self.assertIsNone(self._schedule.lookup("BA115"))


if __name__ == "__main__":
    unittest.main()
