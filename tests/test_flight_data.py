"""tests/test_flight_data.py — unittest suite for flight_data.py."""

import json
import os
import sys
import tempfile
import unittest
from collections.abc import Mapping
from typing import Optional

# Allow running from project root without installing the package.
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from flight_data import FlightSchedule, normalize_code


def _schedule_data(flights: Optional[dict[str, str]] = None) -> dict[str, dict[str, str]]:
    return {
        "belts": {
            "A": "front",
            "B": "left",
            "C": "right",
            "D": "back",
        },
        "flights": flights if flights is not None else {"BA115": "A", "EK120": "B"},
    }


class TestNormalizeCode(unittest.TestCase):
    """normalize_code() unit tests."""

    def test_uppercase(self):
        self.assertEqual(normalize_code("ba115"), "BA115")

    def test_strips_surrounding_whitespace(self):
        self.assertEqual(normalize_code("  BA115  "), "BA115")

    def test_collapses_internal_spaces(self):
        self.assertEqual(normalize_code("BA 115"), "BA115")

    def test_spoken_digit_words_lowercase(self):
        self.assertEqual(normalize_code("BA one one five"), "BA115")

    def test_spoken_digit_words_mixed_case(self):
        self.assertEqual(normalize_code("BA One One Five"), "BA115")

    def test_spoken_digits_with_spaces(self):
        self.assertEqual(normalize_code("E K one two zero"), "EK120")

    def test_already_canonical(self):
        self.assertEqual(normalize_code("EK120"), "EK120")

    def test_zero_word(self):
        self.assertEqual(normalize_code("QR zero zero seven"), "QR007")

    def test_mixed_digits_and_words(self):
        self.assertEqual(normalize_code("SQ3 one eight"), "SQ318")


class TestFlightScheduleLookup(unittest.TestCase):
    """Lookup behaviour against a real temp file."""

    def setUp(self):
        self._tmp = tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False)
        json.dump(_schedule_data(), self._tmp)
        self._tmp.flush()
        self._tmp.close()
        self._schedule = FlightSchedule(self._tmp.name)

    def tearDown(self):
        os.unlink(self._tmp.name)

    def test_valid_parse_exposes_mapping_snapshot(self):
        self.assertEqual(self._schedule.mapping, {"BA115": "A", "EK120": "B"})

    def test_lookup_returns_belt_letter(self):
        self.assertEqual(self._schedule.lookup("BA115"), "A")

    def test_direction_for_belt_returns_direction(self):
        self.assertEqual(self._schedule.direction_for_belt("A"), "front")

    def test_direction_for_belt_normalizes_case_and_space(self):
        self.assertEqual(self._schedule.direction_for_belt(" d "), "back")

    def test_lookup_belt_and_direction_returns_pair(self):
        self.assertEqual(self._schedule.lookup_belt_and_direction("BA115"), ("A", "front"))

    def test_unknown_flight_returns_none(self):
        self.assertIsNone(self._schedule.lookup("XX999"))
        self.assertIsNone(self._schedule.lookup_belt_and_direction("XX999"))

    def test_case_space_and_spoken_digit_normalization(self):
        self.assertEqual(self._schedule.lookup(" b a one one five "), "A")
        self.assertEqual(self._schedule.lookup_belt_and_direction("e k one two zero"), ("B", "left"))


class TestHotReload(unittest.TestCase):
    """mtime-based reload behaviour."""

    # Microsecond-aligned so os.utime round-trips exactly on APFS (which
    # truncates sub-microsecond nanoseconds, breaking naive ns restoration).
    _APFS_SAFE_NS = 1_750_000_000_000_000_000

    def _write_json(self, path: str, data: Mapping[str, object]) -> None:
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(data, fh)

    def setUp(self):
        fd, self._path = tempfile.mkstemp(suffix=".json")
        os.close(fd)
        self._write_json(self._path, _schedule_data({"BA115": "A"}))
        os.utime(self._path, ns=(self._APFS_SAFE_NS, self._APFS_SAFE_NS))
        self._stable_ns = os.stat(self._path).st_mtime_ns
        self._schedule = FlightSchedule(self._path)

    def tearDown(self):
        os.unlink(self._path)

    def _bump_mtime(self, path: str) -> None:
        current_ns = os.stat(path).st_mtime_ns
        os.utime(path, ns=(current_ns + 2_000_000_000, current_ns + 2_000_000_000))

    def test_initial_load(self):
        self.assertEqual(self._schedule.lookup_belt_and_direction("BA115"), ("A", "front"))

    def test_reload_after_mtime_change_adds_new_flight(self):
        self._write_json(self._path, _schedule_data({"BA115": "A", "QR845": "D"}))
        self._bump_mtime(self._path)

        self.assertEqual(self._schedule.lookup_belt_and_direction("QR845"), ("D", "back"))

    def test_no_reload_without_mtime_change(self):
        self._write_json(self._path, _schedule_data({"QR845": "D"}))
        os.utime(self._path, ns=(self._stable_ns, self._stable_ns))

        self.assertEqual(self._schedule.lookup("BA115"), "A")
        self.assertIsNone(self._schedule.lookup("QR845"))

    def test_removed_code_gone_after_reload(self):
        self.assertEqual(self._schedule.lookup("BA115"), "A")

        self._write_json(self._path, _schedule_data({"QR845": "D"}))
        self._bump_mtime(self._path)

        self.assertIsNone(self._schedule.lookup("BA115"))
        self.assertEqual(self._schedule.lookup_belt_and_direction("QR845"), ("D", "back"))

    def test_reload_reflects_updated_belt_and_direction(self):
        self._write_json(self._path, _schedule_data({"BA115": "C"}))
        self._bump_mtime(self._path)

        self.assertEqual(self._schedule.lookup_belt_and_direction("BA115"), ("C", "right"))


class TestLastGoodFallback(unittest.TestCase):
    """Malformed or invalid JSON keeps the previous good mapping."""

    def _write_raw(self, path: str, content: str) -> None:
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(content)

    def _write_json(self, path: str, data: Mapping[str, object]) -> None:
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(data, fh)

    def _bump_mtime(self, path: str) -> None:
        current_ns = os.stat(path).st_mtime_ns
        os.utime(path, ns=(current_ns + 2_000_000_000, current_ns + 2_000_000_000))

    def setUp(self):
        fd, self._path = tempfile.mkstemp(suffix=".json")
        os.close(fd)
        self._write_json(self._path, _schedule_data({"BA115": "A"}))
        self._schedule = FlightSchedule(self._path)

    def tearDown(self):
        os.unlink(self._path)

    def _assert_last_good_survives(self) -> None:
        self.assertEqual(self._schedule.lookup_belt_and_direction("BA115"), ("A", "front"))
        self.assertEqual(self._schedule.direction_for_belt("D"), "back")

    def test_malformed_json_keeps_last_good(self):
        self._write_raw(self._path, "{broken json{{")
        self._bump_mtime(self._path)

        self._assert_last_good_survives()

    def test_missing_belts_key_keeps_last_good(self):
        self._write_json(self._path, {"flights": {"BA115": "A"}})
        self._bump_mtime(self._path)

        self._assert_last_good_survives()

    def test_missing_flights_key_keeps_last_good(self):
        self._write_json(self._path, {"belts": {"A": "front"}})
        self._bump_mtime(self._path)

        self._assert_last_good_survives()

    def test_unknown_belt_reference_keeps_last_good(self):
        self._write_json(self._path, _schedule_data({"BA115": "Z"}))
        self._bump_mtime(self._path)

        self._assert_last_good_survives()

    def test_invalid_direction_keeps_last_good(self):
        self._write_json(
            self._path,
            {"belts": {"A": "up"}, "flights": {"BA115": "A"}},
        )
        self._bump_mtime(self._path)

        self._assert_last_good_survives()

    def test_valid_reload_after_bad_reload(self):
        self._write_raw(self._path, "{bad}")
        self._bump_mtime(self._path)
        self._schedule.lookup("BA115")

        self._write_json(self._path, _schedule_data({"SQ318": "C"}))
        self._bump_mtime(self._path)

        self.assertEqual(self._schedule.lookup_belt_and_direction("SQ318"), ("C", "right"))
        self.assertIsNone(self._schedule.lookup("BA115"))


if __name__ == "__main__":
    unittest.main()
