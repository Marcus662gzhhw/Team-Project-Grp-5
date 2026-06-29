"""
tests/test_speech_logic.py — unittest suite for speech_logic.py

Structured Given/When/Then per test.
No pytest dependency; stdlib unittest only.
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
    normalize_flight_code,
    classify_confirmation,
)


# ---------------------------------------------------------------------------
# has_wake_phrase
# ---------------------------------------------------------------------------


class TestHasWakePhrase(unittest.TestCase):
    """Tests for has_wake_phrase()."""

    def test_exact_trigger_returns_true(self):
        # Given: text that is exactly the wake phrase
        # When: has_wake_phrase is called
        # Then: returns True
        self.assertTrue(has_wake_phrase("hey mini"))

    def test_trigger_with_following_code_returns_true(self):
        # Given: wake phrase followed by a flight code
        # When: has_wake_phrase is called
        # Then: returns True
        self.assertTrue(has_wake_phrase("hey mini TR123"))

    def test_trigger_uppercase_returns_true(self):
        # Given: wake phrase in uppercase
        # When: has_wake_phrase is called
        # Then: returns True (case-insensitive match)
        self.assertTrue(has_wake_phrase("HEY MINI TR123"))

    def test_trigger_mixed_case_returns_true(self):
        # Given: wake phrase with mixed casing
        # When: has_wake_phrase is called
        # Then: returns True
        self.assertTrue(has_wake_phrase("Hey Mini TR123"))

    def test_trigger_with_leading_noise_returns_true(self):
        # Given: text with noise before the wake phrase (ASR may prepend words)
        # When: has_wake_phrase is called
        # Then: returns True
        self.assertTrue(has_wake_phrase("um hey mini TR123"))

    def test_trigger_with_trailing_whitespace_returns_true(self):
        # Given: wake phrase with surrounding whitespace
        # When: has_wake_phrase is called
        # Then: returns True
        self.assertTrue(has_wake_phrase("  hey mini  "))

    def test_non_trigger_sentence_returns_false(self):
        # Given: a sentence that does not contain the wake phrase
        # When: has_wake_phrase is called
        # Then: returns False
        self.assertFalse(has_wake_phrase("the weather is nice today"))

    def test_empty_string_returns_false(self):
        # Given: empty string
        # When: has_wake_phrase is called
        # Then: returns False
        self.assertFalse(has_wake_phrase(""))

    def test_partial_phrase_hey_only_returns_false(self):
        # Given: only "hey" without "mini"
        # When: has_wake_phrase is called
        # Then: returns False
        self.assertFalse(has_wake_phrase("hey TR123"))

    def test_partial_phrase_mini_only_returns_false(self):
        # Given: only "mini" without "hey"
        # When: has_wake_phrase is called
        # Then: returns False
        self.assertFalse(has_wake_phrase("mini TR123"))

    def test_substring_of_wake_phrase_returns_false(self):
        # Given: "heymini" without space — ASR might slur words together
        # When: has_wake_phrase is called
        # Then: returns False (exact phrase with space required)
        self.assertFalse(has_wake_phrase("heymini TR123"))

    def test_wake_phrase_constant_matches_expected_value(self):
        # Given: the WAKE_PHRASE constant
        # When: its value is inspected
        # Then: it equals the documented trigger string
        self.assertEqual(WAKE_PHRASE, "hey mini")


# ---------------------------------------------------------------------------
# extract_flight_code
# ---------------------------------------------------------------------------


class TestExtractFlightCode(unittest.TestCase):
    """Tests for extract_flight_code()."""

    def test_canonical_uppercase_no_spaces(self):
        # Given: "hey mini TR123" — the clean canonical form
        # When: extract_flight_code is called
        # Then: returns "TR123"
        self.assertEqual(extract_flight_code("hey mini TR123"), "TR123")

    def test_lowercase_code_normalised_to_uppercase(self):
        # Given: "hey mini tr123"
        # When: extract_flight_code is called
        # Then: returns "TR123"
        self.assertEqual(extract_flight_code("hey mini tr123"), "TR123")

    def test_spaced_digits_joined(self):
        # Given: "hey mini tr 123" — ASR sometimes splits alphanumeric tokens
        # When: extract_flight_code is called
        # Then: tokens are joined → "TR123"
        self.assertEqual(extract_flight_code("hey mini tr 123"), "TR123")

    def test_spoken_digits_converted(self):
        # Given: "hey mini tr one two three"
        # When: extract_flight_code is called
        # Then: digit words are substituted → "TR123"
        self.assertEqual(extract_flight_code("hey mini tr one two three"), "TR123")

    def test_mixed_spoken_and_numeric_digits(self):
        # Given: "hey mini tr one 2 three"
        # When: extract_flight_code is called
        # Then: mixed tokens normalised → "TR123"
        self.assertEqual(extract_flight_code("hey mini tr one 2 three"), "TR123")

    def test_uppercase_wake_phrase_with_code(self):
        # Given: "HEY MINI BA456"
        # When: extract_flight_code is called
        # Then: returns "BA456"
        self.assertEqual(extract_flight_code("HEY MINI BA456"), "BA456")

    def test_wake_phrase_only_no_code_returns_none(self):
        # Given: "hey mini" with nothing following
        # When: extract_flight_code is called
        # Then: returns None
        self.assertIsNone(extract_flight_code("hey mini"))

    def test_wake_phrase_trailing_spaces_no_code_returns_none(self):
        # Given: "hey mini   " — wake phrase with only spaces after
        # When: extract_flight_code is called
        # Then: returns None
        self.assertIsNone(extract_flight_code("hey mini   "))

    def test_no_wake_phrase_returns_none(self):
        # Given: "the weather is nice" — no trigger
        # When: extract_flight_code is called
        # Then: returns None
        self.assertIsNone(extract_flight_code("the weather is nice"))

    def test_empty_string_returns_none(self):
        # Given: empty string
        # When: extract_flight_code is called
        # Then: returns None
        self.assertIsNone(extract_flight_code(""))

    def test_noise_before_wake_phrase_still_extracts(self):
        # Given: noise prefix before wake phrase (ASR artefact)
        # When: extract_flight_code is called
        # Then: still extracts correctly
        self.assertEqual(extract_flight_code("um hey mini EK500"), "EK500")

    def test_whitespace_only_after_wake_phrase_returns_none(self):
        # Given: "hey mini \t \n"
        # When: extract_flight_code is called
        # Then: returns None
        self.assertIsNone(extract_flight_code("hey mini \t \n"))

    def test_single_letter_code(self):
        # Given: "hey mini A"
        # When: extract_flight_code is called
        # Then: returns "A"
        self.assertEqual(extract_flight_code("hey mini A"), "A")

    def test_all_digit_word_code(self):
        # Given: "hey mini zero zero seven"
        # When: extract_flight_code is called
        # Then: returns "007"
        self.assertEqual(extract_flight_code("hey mini zero zero seven"), "007")

    def test_partial_wake_phrase_no_extraction(self):
        # Given: "hey TR123" — "hey" without "mini"
        # When: extract_flight_code is called
        # Then: returns None
        self.assertIsNone(extract_flight_code("hey TR123"))


# ---------------------------------------------------------------------------
# normalize_flight_code
# ---------------------------------------------------------------------------


class TestNormalizeFlightCode(unittest.TestCase):
    """Tests for normalize_flight_code()."""

    def test_already_normalised_unchanged(self):
        # Given: "TR123" already in canonical form
        # When: normalize_flight_code is called
        # Then: returns "TR123"
        self.assertEqual(normalize_flight_code("TR123"), "TR123")

    def test_lowercase_raised_to_uppercase(self):
        # Given: "tr123"
        # When: normalize_flight_code is called
        # Then: returns "TR123"
        self.assertEqual(normalize_flight_code("tr123"), "TR123")

    def test_spaces_collapsed(self):
        # Given: "tr 123"
        # When: normalize_flight_code is called
        # Then: returns "TR123"
        self.assertEqual(normalize_flight_code("tr 123"), "TR123")

    def test_digit_words_converted(self):
        # Given: "tr one two three"
        # When: normalize_flight_code is called
        # Then: returns "TR123"
        self.assertEqual(normalize_flight_code("tr one two three"), "TR123")

    def test_all_digit_words(self):
        # Given: "zero one two three four five six seven eight nine"
        # When: normalize_flight_code is called
        # Then: returns "0123456789"
        self.assertEqual(
            normalize_flight_code("zero one two three four five six seven eight nine"),
            "0123456789",
        )

    def test_leading_trailing_spaces_stripped(self):
        # Given: "  TR123  "
        # When: normalize_flight_code is called
        # Then: returns "TR123"
        self.assertEqual(normalize_flight_code("  TR123  "), "TR123")

    def test_mixed_case_digits(self):
        # Given: "Ba Four Five Six"
        # When: normalize_flight_code is called
        # Then: returns "BA456"
        self.assertEqual(normalize_flight_code("Ba four five six"), "BA456")

    def test_empty_string_returns_empty(self):
        # Given: empty string
        # When: normalize_flight_code is called
        # Then: returns empty string
        self.assertEqual(normalize_flight_code(""), "")


# ---------------------------------------------------------------------------
# classify_confirmation
# ---------------------------------------------------------------------------


class TestClassifyConfirmation(unittest.TestCase):
    """Tests for classify_confirmation()."""

    def test_lowercase_yes_returns_yes(self):
        # Given: "yes"
        # When: classify_confirmation is called
        # Then: returns "yes"
        self.assertEqual(classify_confirmation("yes"), "yes")

    def test_uppercase_yes_returns_yes(self):
        # Given: "YES"
        # When: classify_confirmation is called
        # Then: returns "yes"
        self.assertEqual(classify_confirmation("YES"), "yes")

    def test_mixed_case_yes_returns_yes(self):
        # Given: "Yes"
        # When: classify_confirmation is called
        # Then: returns "yes"
        self.assertEqual(classify_confirmation("Yes"), "yes")

    def test_lowercase_no_returns_no(self):
        # Given: "no"
        # When: classify_confirmation is called
        # Then: returns "no"
        self.assertEqual(classify_confirmation("no"), "no")

    def test_uppercase_no_returns_no(self):
        # Given: "NO"
        # When: classify_confirmation is called
        # Then: returns "no"
        self.assertEqual(classify_confirmation("NO"), "no")

    def test_mixed_case_no_returns_no(self):
        # Given: "No"
        # When: classify_confirmation is called
        # Then: returns "no"
        self.assertEqual(classify_confirmation("No"), "no")

    def test_yes_with_whitespace_returns_yes(self):
        # Given: "  yes  "
        # When: classify_confirmation is called
        # Then: returns "yes"
        self.assertEqual(classify_confirmation("  yes  "), "yes")

    def test_no_with_whitespace_returns_no(self):
        # Given: "  no  "
        # When: classify_confirmation is called
        # Then: returns "no"
        self.assertEqual(classify_confirmation("  no  "), "no")

    def test_maybe_returns_none(self):
        # Given: "maybe" — ambiguous confirmation
        # When: classify_confirmation is called
        # Then: returns None
        self.assertIsNone(classify_confirmation("maybe"))

    def test_empty_string_returns_none(self):
        # Given: empty string
        # When: classify_confirmation is called
        # Then: returns None
        self.assertIsNone(classify_confirmation(""))

    def test_flight_code_string_returns_none(self):
        # Given: "TR123" — a flight code, not a confirmation
        # When: classify_confirmation is called
        # Then: returns None
        self.assertIsNone(classify_confirmation("TR123"))

    def test_yes_with_trailing_word_returns_none(self):
        # Given: "yes please" — not a bare affirmative
        # When: classify_confirmation is called
        # Then: returns None (strict matching only)
        self.assertIsNone(classify_confirmation("yes please"))

    def test_no_with_trailing_word_returns_none(self):
        # Given: "no thanks" — not a bare negative
        # When: classify_confirmation is called
        # Then: returns None (strict matching only)
        self.assertIsNone(classify_confirmation("no thanks"))

    def test_wake_phrase_returns_none(self):
        # Given: "hey mini" — a wake phrase, not a confirmation
        # When: classify_confirmation is called
        # Then: returns None
        self.assertIsNone(classify_confirmation("hey mini"))

    def test_whitespace_only_returns_none(self):
        # Given: "   "
        # When: classify_confirmation is called
        # Then: returns None
        self.assertIsNone(classify_confirmation("   "))


# ---------------------------------------------------------------------------
# Real-ASR tolerance (transcriptions observed live from the Alpha Mini)
# ---------------------------------------------------------------------------


class TestRealAsrTolerance(unittest.TestCase):
    """Regression cover for the robot's actual STT output.

    The Alpha Mini renders "hey mini" as "hey minnie" and appends punctuation
    ("ba115.", "Yes.", "No,"). These were captured during a live robot test;
    the parser must tolerate them.
    """

    def test_homophone_wake_with_period(self):
        # Given: "Hey Minnie." — homophone of the wake phrase
        # When/Then: wake phrase is detected
        self.assertTrue(has_wake_phrase("Hey Minnie."))

    def test_homophone_wake_with_comma_and_code(self):
        # Given: "Hey, Minnie ba115." — comma + homophone + trailing period
        # When/Then: wake detected and code extracted
        self.assertTrue(has_wake_phrase("Hey, Minnie ba115."))
        self.assertEqual(extract_flight_code("Hey, Minnie ba115."), "BA115")

    def test_homophone_wake_lowercase_code(self):
        # Given: "hey minnie sq318"
        # When/Then: code extracted and uppercased
        self.assertEqual(extract_flight_code("hey minnie sq318"), "SQ318")

    def test_homophone_wake_ek120(self):
        # Given: "Hey Minnie, EK120."
        self.assertEqual(extract_flight_code("Hey Minnie, EK120."), "EK120")

    def test_homophone_wake_qr845(self):
        # Given: "Hey Minnie QR845."
        self.assertEqual(extract_flight_code("Hey Minnie QR845."), "QR845")

    def test_hi_mini_variant(self):
        # Given: "hi mini TR1" — alternate wake variant
        self.assertTrue(has_wake_phrase("hi mini TR1"))
        self.assertEqual(extract_flight_code("hi mini TR1"), "TR1")

    def test_uppercase_wake(self):
        # Given: "HEY MINI" — case-insensitive
        self.assertTrue(has_wake_phrase("HEY MINI"))

    def test_spaced_code_still_works(self):
        # Given: "hey mini tr 123" — existing spaced behavior preserved
        self.assertEqual(extract_flight_code("hey mini tr 123"), "TR123")

    def test_spoken_digits_still_work(self):
        # Given: "hey mini ba one one five" — spoken-digit behavior preserved
        self.assertEqual(extract_flight_code("hey mini ba one one five"), "BA115")

    def test_wake_without_code_returns_none(self):
        # Given: "Hey Minnie." — wake but no following code
        self.assertIsNone(extract_flight_code("Hey Minnie."))

    def test_code_without_wake_returns_none(self):
        # Given: "B, a 115." — no wake phrase present
        self.assertFalse(has_wake_phrase("B, a 115."))
        self.assertIsNone(extract_flight_code("B, a 115."))

    def test_non_command_sentence(self):
        # Given: unrelated chatter
        self.assertFalse(has_wake_phrase("the weather is nice"))
        self.assertIsNone(extract_flight_code("the weather is nice"))

    def test_yes_with_period(self):
        # Given: "Yes." — ASR trailing period
        self.assertEqual(classify_confirmation("Yes."), "yes")

    def test_no_with_comma(self):
        # Given: "No," — ASR trailing comma
        self.assertEqual(classify_confirmation("No,"), "no")


if __name__ == "__main__":
    unittest.main()
