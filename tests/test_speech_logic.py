"""
tests/test_speech_logic.py — unittest suite for speech_logic.py

Structured Given/When/Then per test.
No pytest dependency; stdlib unittest only.

Wake word is "hello" (chosen to avoid the robot's native "hey mini" assistant).
"""

import sys
import os
import unittest

# Ensure the project root is on sys.path so `import speech_logic` works
# regardless of how the test runner is invoked.
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from speech_logic import (
    WAKE_PHRASE,
    has_wake_phrase,
    extract_flight_code,
    extract_bare_flight_code,
    normalize_flight_code,
    best_flight_match,
)


# ---------------------------------------------------------------------------
# has_wake_phrase
# ---------------------------------------------------------------------------


class TestHasWakePhrase(unittest.TestCase):
    """Tests for has_wake_phrase() with the 'hello' wake word."""

    def test_exact_trigger_returns_true(self):
        self.assertTrue(has_wake_phrase("hello"))

    def test_trigger_with_following_code_returns_true(self):
        self.assertTrue(has_wake_phrase("hello TR123"))

    def test_trigger_uppercase_returns_true(self):
        self.assertTrue(has_wake_phrase("HELLO TR123"))

    def test_trigger_mixed_case_returns_true(self):
        self.assertTrue(has_wake_phrase("Hello TR123"))

    def test_trigger_with_trailing_period_returns_true(self):
        # Given: ASR renders it as "Hello."; Then: still detected.
        self.assertTrue(has_wake_phrase("Hello."))

    def test_trigger_with_leading_noise_returns_true(self):
        self.assertTrue(has_wake_phrase("um hello TR123"))

    def test_trigger_with_trailing_whitespace_returns_true(self):
        self.assertTrue(has_wake_phrase("  hello  "))

    def test_homophone_hallo_returns_true(self):
        # Given: ASR variant "hallo."; Then: detected.
        self.assertTrue(has_wake_phrase("hallo."))

    def test_homophone_hullo_returns_true(self):
        self.assertTrue(has_wake_phrase("hullo"))

    def test_non_trigger_sentence_returns_false(self):
        self.assertFalse(has_wake_phrase("the weather is nice today"))

    def test_empty_string_returns_false(self):
        self.assertFalse(has_wake_phrase(""))

    def test_flight_code_alone_returns_false(self):
        # Given: a bare code with no wake word; Then: no wake detected.
        self.assertFalse(has_wake_phrase("EK120"))

    def test_wake_phrase_constant_matches_expected_value(self):
        self.assertEqual(WAKE_PHRASE, "hello")


# ---------------------------------------------------------------------------
# extract_flight_code (wake word + code in one utterance)
# ---------------------------------------------------------------------------


class TestExtractFlightCode(unittest.TestCase):
    """Tests for extract_flight_code()."""

    def test_canonical_uppercase_no_spaces(self):
        self.assertEqual(extract_flight_code("hello TR123"), "TR123")

    def test_lowercase_code_normalised_to_uppercase(self):
        self.assertEqual(extract_flight_code("hello tr123"), "TR123")

    def test_spaced_digits_joined(self):
        self.assertEqual(extract_flight_code("hello tr 123"), "TR123")

    def test_spoken_digits_converted(self):
        self.assertEqual(extract_flight_code("hello tr one two three"), "TR123")

    def test_mixed_spoken_and_numeric_digits(self):
        self.assertEqual(extract_flight_code("hello tr one 2 three"), "TR123")

    def test_uppercase_wake_phrase_with_code(self):
        self.assertEqual(extract_flight_code("HELLO BA456"), "BA456")

    def test_trailing_period_on_code(self):
        # Given: "hello ba115." — ASR trailing punctuation; Then: "BA115".
        self.assertEqual(extract_flight_code("hello ba115."), "BA115")

    def test_wake_phrase_only_no_code_returns_none(self):
        self.assertIsNone(extract_flight_code("hello"))

    def test_wake_phrase_trailing_spaces_no_code_returns_none(self):
        self.assertIsNone(extract_flight_code("hello   "))

    def test_no_wake_phrase_returns_none(self):
        self.assertIsNone(extract_flight_code("the weather is nice"))

    def test_empty_string_returns_none(self):
        self.assertIsNone(extract_flight_code(""))

    def test_noise_before_wake_phrase_still_extracts(self):
        self.assertEqual(extract_flight_code("um hello EK500"), "EK500")

    def test_whitespace_only_after_wake_phrase_returns_none(self):
        self.assertIsNone(extract_flight_code("hello \t \n"))

    def test_all_digit_word_code(self):
        self.assertEqual(extract_flight_code("hello zero zero seven"), "007")


# ---------------------------------------------------------------------------
# extract_bare_flight_code (no wake word - the two-step / cycle path)
# ---------------------------------------------------------------------------


class TestExtractBareFlightCode(unittest.TestCase):
    """Tests for extract_bare_flight_code() - real ASR often splits the wake
    word and the code into two events, so the code arrives with no wake word."""

    def test_bare_code_with_period(self):
        # Given: "EK 120." heard on its own; Then: "EK120".
        self.assertEqual(extract_bare_flight_code("EK 120."), "EK120")

    def test_bare_code_lowercase(self):
        self.assertEqual(extract_bare_flight_code("sq318"), "SQ318")

    def test_bare_code_spoken_digits(self):
        self.assertEqual(extract_bare_flight_code("ba one one five"), "BA115")

    def test_leading_filler_flight_word(self):
        # Given: "flight sq318"; Then: filler dropped -> "SQ318".
        self.assertEqual(extract_bare_flight_code("flight sq318"), "SQ318")

    def test_chatter_is_rejected(self):
        # Given: non-code chatter; Then: None (does not look like a flight code).
        self.assertIsNone(extract_bare_flight_code("okay that's that's"))

    def test_empty_returns_none(self):
        self.assertIsNone(extract_bare_flight_code(""))

    def test_pure_words_rejected(self):
        self.assertIsNone(extract_bare_flight_code("the blue one please"))

    def test_too_many_letters_rejected(self):
        # Given: a long word; Then: does not match the flight-code shape.
        self.assertIsNone(extract_bare_flight_code("hello"))


# ---------------------------------------------------------------------------
# normalize_flight_code
# ---------------------------------------------------------------------------


class TestNormalizeFlightCode(unittest.TestCase):
    """Tests for normalize_flight_code()."""

    def test_already_normalised_unchanged(self):
        self.assertEqual(normalize_flight_code("TR123"), "TR123")

    def test_lowercase_raised_to_uppercase(self):
        self.assertEqual(normalize_flight_code("tr123"), "TR123")

    def test_spaces_collapsed(self):
        self.assertEqual(normalize_flight_code("tr 123"), "TR123")

    def test_digit_words_converted(self):
        self.assertEqual(normalize_flight_code("tr one two three"), "TR123")

    def test_all_digit_words(self):
        self.assertEqual(
            normalize_flight_code("zero one two three four five six seven eight nine"),
            "0123456789",
        )

    def test_leading_trailing_spaces_stripped(self):
        self.assertEqual(normalize_flight_code("  TR123  "), "TR123")

    def test_mixed_case_digits(self):
        self.assertEqual(normalize_flight_code("Ba four five six"), "BA456")

    def test_empty_string_returns_empty(self):
        self.assertEqual(normalize_flight_code(""), "")


# ---------------------------------------------------------------------------
# Real-ASR tolerance (transcriptions observed live from the Alpha Mini)
# ---------------------------------------------------------------------------


class TestRealAsrTolerance(unittest.TestCase):
    """Regression cover for the robot's actual STT output: trailing punctuation
    ("ba115.", "EK 120."), spaced tokens, and wake-word variants."""

    def test_wake_with_period(self):
        self.assertTrue(has_wake_phrase("Hello."))

    def test_wake_with_comma_and_code(self):
        self.assertTrue(has_wake_phrase("Hello, ba115."))
        self.assertEqual(extract_flight_code("Hello, ba115."), "BA115")

    def test_bare_split_code_ek120(self):
        # The exact live transcription that previously failed.
        self.assertEqual(extract_bare_flight_code("EK 120."), "EK120")

    def test_bare_split_code_sq318(self):
        self.assertEqual(extract_bare_flight_code("S q 318."), "SQ318")

    def test_uppercase_wake(self):
        self.assertTrue(has_wake_phrase("HELLO"))

    def test_wake_without_code_returns_none(self):
        self.assertIsNone(extract_flight_code("Hello."))

    def test_code_without_wake_returns_none_for_extract(self):
        self.assertIsNone(extract_flight_code("B, a 115."))

    def test_non_command_sentence(self):
        self.assertFalse(has_wake_phrase("the weather is nice"))
        self.assertIsNone(extract_flight_code("the weather is nice"))


# ---------------------------------------------------------------------------
# best_flight_match - closed-vocabulary matching against the known schedule
# ---------------------------------------------------------------------------


class TestBestFlightMatch(unittest.TestCase):
    """Digit-anchored + fuzzy matching. The Alpha Mini mangles airline letters
    but nails the flight-number digits, so we match against the known set."""

    KNOWN = ["BA115", "EK120", "SQ318", "QR845"]

    def test_exact_match(self):
        self.assertEqual(best_flight_match("QR845", self.KNOWN), "QR845")

    def test_digit_anchor_recovers_mangled_letters(self):
        # "QR" heard as "You are" — the digits still identify the flight.
        self.assertEqual(best_flight_match("You are 845.", self.KNOWN), "QR845")

    def test_digit_anchor_sq318(self):
        self.assertEqual(best_flight_match("Ask you 318?", self.KNOWN), "SQ318")

    def test_digit_anchor_spaced(self):
        self.assertEqual(best_flight_match("Ek12 0.", self.KNOWN), "EK120")

    def test_spoken_digits(self):
        self.assertEqual(best_flight_match("eight four five", self.KNOWN), "QR845")

    def test_one_shot_with_wake_word(self):
        self.assertEqual(best_flight_match("hello ba115.", self.KNOWN), "BA115")

    def test_unknown_number_returns_none(self):
        self.assertIsNone(best_flight_match("XX999", self.KNOWN))

    def test_chatter_returns_none(self):
        self.assertIsNone(best_flight_match("you know you want to be", self.KNOWN))

    def test_unrelated_number_returns_none(self):
        # A number that is not any flight's number must not match.
        self.assertIsNone(best_flight_match("1,600.", self.KNOWN))

    def test_empty_text_returns_none(self):
        self.assertIsNone(best_flight_match("", self.KNOWN))

    def test_empty_candidates_returns_none(self):
        self.assertIsNone(best_flight_match("QR845", []))

    def test_ambiguous_number_disambiguated_by_letters(self):
        # Two flights share number 115; the letters pick the closer one.
        known = ["BA115", "TR115"]
        self.assertEqual(best_flight_match("tr 115", known), "TR115")


# ---------------------------------------------------------------------------
# Live-validated transcriptions (captured from the real Alpha Mini, user-confirmed)
# ---------------------------------------------------------------------------


class TestMatcherLiveTranscriptions(unittest.TestCase):
    """Exact ASR strings the robot produced during live testing, with the belt
    the matcher resolved them to. These are real-world regressions: if a future
    change breaks one, the robot stops recognising a flight it handled live."""

    KNOWN = ["BA115", "EK120", "SQ318", "QR845"]

    def _check(self, text: str, expected: str) -> None:
        self.assertEqual(best_flight_match(text, self.KNOWN), expected)

    def test_ek120_clean(self):
        self._check("EK 120.", "EK120")

    def test_ek120_mangled_tk(self):
        # "EK" heard as "TK"; digit 120 anchors it.
        self._check("TK, 120.", "EK120")

    def test_ek120_split_digit(self):
        self._check("Ek12 0.", "EK120")

    def test_ba115_dropped_digit(self):
        # ASR dropped a digit ("15"); fuzzy fallback still resolves BA115.
        self._check("Ba 15.", "BA115")

    def test_ba115_clean(self):
        self._check("Ba 115.", "BA115")

    def test_sq318_mangled_number(self):
        # "318" heard as "3485"; fuzzy fallback resolves SQ318.
        self._check("SQ. 3485.", "SQ318")

    def test_sq318_mangled_letters(self):
        self._check("Ask you 318?", "SQ318")

    def test_qr845_mangled_letters(self):
        # "QR" heard as "You are"; digits 845 identify QR845.
        self._check("You are 845.", "QR845")


if __name__ == "__main__":
    unittest.main()
