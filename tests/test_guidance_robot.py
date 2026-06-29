"""tests/test_guidance_robot.py - unittest suite for guidance_robot.py.

Coverage targets
----------------
- State machine: IDLE -> AWAITING_CONFIRMATION -> IDLE (happy path)
- State machine: IDLE -> AWAITING_CONFIRMATION -> IDLE (no / cancel path)
- Unknown flight code produces NOT_FOUND_REPLY, not a crash
- Noisy / malformed ASR text is handled gracefully
- Stale state: schedule is consulted live on confirmation (removed code)
- Wake phrase in AWAITING_CONFIRMATION replaces pending code
- Non-confirmation utterance in AWAITING_CONFIRMATION is ignored
- msg.text attribute protocol (real SpeechRecogniseResponse shape)
- Plain-string protocol (test convenience)

All tests use stdlib unittest only. No pytest. No Alpha Mini SDK required.
The FlightSchedule is backed by a real temp file so hot-reload coverage
carries through without mocking the file layer.
"""

import json
import os
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from guidance_robot import (
    _ACTIVE_TTS_TASKS,
    _NOT_FOUND_REPLY,
    _BELT_ANNOUNCE,
    _CANCEL_REPLY,
    _CONFIRM_PROMPT,
    _RunnerState,
    _State,
    build_speech_handler,
    _make_tts_speaker,
)
from flight_data import FlightSchedule


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


class _FakeMsg:
    """Mimics the .text attribute of SpeechRecogniseResponse."""

    def __init__(self, text: str) -> None:
        self.text = text


def _schedule_data(flights: dict[str, str]) -> dict[str, dict[str, str]]:
    return {
        "belts": {
            "A": "front",
            "B": "left",
            "C": "right",
            "D": "back",
        },
        "flights": flights,
    }


def _make_schedule(flights: dict[str, str]) -> tuple:
    """Write schedule data to a temp JSON file; return (FlightSchedule, path)."""
    fd, path = tempfile.mkstemp(suffix=".json")
    os.close(fd)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(_schedule_data(flights), fh)
    return FlightSchedule(path), path


def _bump_mtime(path: str) -> None:
    current_ns = os.stat(path).st_mtime_ns
    os.utime(path, ns=(current_ns + 2_000_000_000, current_ns + 2_000_000_000))


# ---------------------------------------------------------------------------
# State machine - happy path (wake -> confirm -> belt announcement)
# ---------------------------------------------------------------------------


class TestIdleToConfirmation(unittest.TestCase):
    """IDLE state: wake phrase with known flight code moves to AWAITING_CONFIRMATION."""

    def setUp(self):
        self.schedule, self.path = _make_schedule({"BA115": "A"})
        self.spoken = []
        self.state = _RunnerState()
        self.handler = build_speech_handler(
            self.state, self.schedule, self.spoken.append
        )

    def tearDown(self):
        os.unlink(self.path)

    def test_wake_phrase_triggers_confirmation_prompt(self):
        # Given: runner is IDLE
        # When: "hey mini BA115" is heard
        # Then: confirmation prompt is spoken and state transitions
        self.handler("hey mini BA115")

        self.assertEqual(self.state.state, _State.AWAITING_CONFIRMATION)
        self.assertEqual(self.state.pending_code, "BA115")
        self.assertEqual(len(self.spoken), 1)
        self.assertIn("BA115", self.spoken[0])

    def test_confirmation_prompt_uses_extracted_code(self):
        # Given: runner is IDLE
        # When: "hey mini EK202" is heard
        # Then: spoken text contains "EK202"
        self.schedule, self.path = _make_schedule({"EK202": "B"})
        self.state = _RunnerState()
        self.handler = build_speech_handler(
            self.state, self.schedule, self.spoken.append
        )
        self.handler("hey mini EK202")
        self.assertIn("EK202", self.spoken[0])

    def test_yes_after_known_code_speaks_belt(self):
        # Given: runner heard "hey mini BA115" and is AWAITING_CONFIRMATION
        # When: "yes" is heard
        # Then: belt announcement is spoken and state returns to IDLE
        self.handler("hey mini BA115")
        self.handler("yes")

        self.assertEqual(self.state.state, _State.IDLE)
        self.assertIsNone(self.state.pending_code)
        belt_lines = [s for s in self.spoken if "belt" in s.lower()]
        self.assertEqual(len(belt_lines), 1)
        self.assertIn("belt A", belt_lines[0])
        self.assertIn("front", belt_lines[0])

    def test_belt_announcement_format(self):
        # Given/When: full confirmation flow for BA115 (belt A, front)
        # Then: the announcement matches the expected template
        self.handler("hey mini BA115")
        self.handler("yes")
        belt_msg = _BELT_ANNOUNCE.format(code="BA115", belt="A", direction="front")
        self.assertIn(belt_msg, self.spoken)


# ---------------------------------------------------------------------------
# State machine - cancel path
# ---------------------------------------------------------------------------


class TestCancelPath(unittest.TestCase):
    """AWAITING_CONFIRMATION: 'no' cancels and returns to IDLE."""

    def setUp(self):
        self.schedule, self.path = _make_schedule({"BA115": "A"})
        self.spoken = []
        self.state = _RunnerState()
        self.handler = build_speech_handler(
            self.state, self.schedule, self.spoken.append
        )

    def tearDown(self):
        os.unlink(self.path)

    def test_no_cancels_and_returns_to_idle(self):
        # Given: AWAITING_CONFIRMATION after "hey mini BA115"
        # When: "no" is heard
        # Then: cancel reply spoken, state is IDLE, pending_code is None
        self.handler("hey mini BA115")
        self.handler("no")

        self.assertEqual(self.state.state, _State.IDLE)
        self.assertIsNone(self.state.pending_code)
        self.assertIn(_CANCEL_REPLY, self.spoken)

    def test_cancel_does_not_speak_belt(self):
        # Given: AWAITING_CONFIRMATION
        # When: "no" is heard
        # Then: belt announcement is never spoken
        self.handler("hey mini BA115")
        self.handler("no")
        belt_msgs = [s for s in self.spoken if "belt" in s.lower()]
        self.assertEqual(belt_msgs, [])


# ---------------------------------------------------------------------------
# Unknown / removed flight codes
# ---------------------------------------------------------------------------


class TestUnknownFlightCode(unittest.TestCase):
    """Unknown code at confirmation time produces rejection, not a crash."""

    def setUp(self):
        self.schedule, self.path = _make_schedule({"BA115": "A"})
        self.spoken = []
        self.state = _RunnerState()
        self.handler = build_speech_handler(
            self.state, self.schedule, self.spoken.append
        )

    def tearDown(self):
        os.unlink(self.path)

    def test_unknown_code_confirmation_speaks_not_found(self):
        # Given: "hey mini XX999" is heard (XX999 not in schedule)
        # When: "yes" is confirmed
        # Then: not-found reply is spoken
        self.handler("hey mini XX999")
        self.handler("yes")

        self.assertEqual(self.state.state, _State.IDLE)
        self.assertIn(_NOT_FOUND_REPLY, self.spoken)

    def test_unknown_code_does_not_crash(self):
        # Given/When/Then: no exception raised for unknown code
        try:
            self.handler("hey mini ZZ000")
            self.handler("yes")
        except Exception as exc:
            self.fail(f"Unexpected exception for unknown code: {exc}")

    def test_removed_code_produces_rejection(self):
        # Given: BA115 is in the schedule when wake phrase is heard
        # When: schedule is updated to remove BA115 before confirmation
        # Then: not-found reply is spoken (live lookup, not cached)
        self.handler("hey mini BA115")

        # Remove BA115 from the schedule before confirmation arrives.
        with open(self.path, "w", encoding="utf-8") as fh:
            json.dump(_schedule_data({"EK202": "B"}), fh)
        _bump_mtime(self.path)

        self.handler("yes")

        self.assertIn(_NOT_FOUND_REPLY, self.spoken)
        belt_msgs = [s for s in self.spoken if "belt" in s.lower() and "Let's" in s]
        self.assertEqual(belt_msgs, [])


# ---------------------------------------------------------------------------
# Stale state / live schedule lookup
# ---------------------------------------------------------------------------


class TestLiveScheduleLookup(unittest.TestCase):
    """Belt number reflects the schedule at confirmation time, not wake time."""

    def setUp(self):
        self.schedule, self.path = _make_schedule({"BA115": "A"})
        self.spoken = []
        self.state = _RunnerState()
        self.handler = build_speech_handler(
            self.state, self.schedule, self.spoken.append
        )

    def tearDown(self):
        os.unlink(self.path)

    def test_updated_belt_reflected_on_confirmation(self):
        # Given: BA115 is at belt A/front when wake phrase is heard
        # When: schedule updates BA115 to belt C/right before confirmation
        # Then: belt C/right is announced
        self.handler("hey mini BA115")

        with open(self.path, "w", encoding="utf-8") as fh:
            json.dump(_schedule_data({"BA115": "C"}), fh)
        _bump_mtime(self.path)

        self.handler("yes")

        self.assertIn(_BELT_ANNOUNCE.format(code="BA115", belt="C", direction="right"), self.spoken)
        self.assertNotIn(_BELT_ANNOUNCE.format(code="BA115", belt="A", direction="front"), self.spoken)


# ---------------------------------------------------------------------------
# Wake phrase in AWAITING_CONFIRMATION replaces pending code
# ---------------------------------------------------------------------------


class TestReplaceCodeWhileAwaiting(unittest.TestCase):
    """Hearing a new wake phrase while awaiting replaces the pending code."""

    def setUp(self):
        self.schedule, self.path = _make_schedule({"BA115": "A", "EK202": "B"})
        self.spoken = []
        self.state = _RunnerState()
        self.handler = build_speech_handler(
            self.state, self.schedule, self.spoken.append
        )

    def tearDown(self):
        os.unlink(self.path)

    def test_new_wake_phrase_replaces_pending_code(self):
        # Given: runner is AWAITING_CONFIRMATION for BA115
        # When: "hey mini EK202" is heard
        # Then: pending code becomes EK202 and new prompt is spoken
        self.handler("hey mini BA115")
        self.handler("hey mini EK202")

        self.assertEqual(self.state.pending_code, "EK202")
        self.assertEqual(self.state.state, _State.AWAITING_CONFIRMATION)

    def test_confirmation_after_replacement_uses_new_code(self):
        # Given: code replaced from BA115 to EK202
        # When: "yes" is heard
        # Then: belt B/left (EK202's belt) is announced
        self.handler("hey mini BA115")
        self.handler("hey mini EK202")
        self.handler("yes")

        self.assertIn(_BELT_ANNOUNCE.format(code="EK202", belt="B", direction="left"), self.spoken)
        self.assertNotIn(_BELT_ANNOUNCE.format(code="BA115", belt="A", direction="front"), self.spoken)


# ---------------------------------------------------------------------------
# Ignored utterances
# ---------------------------------------------------------------------------


class TestIgnoredUtterances(unittest.TestCase):
    """Non-command utterances in either state produce no output and no state change."""

    def setUp(self):
        self.schedule, self.path = _make_schedule({"BA115": "A"})
        self.spoken = []
        self.state = _RunnerState()
        self.handler = build_speech_handler(
            self.state, self.schedule, self.spoken.append
        )

    def tearDown(self):
        os.unlink(self.path)

    def test_idle_ignores_random_text(self):
        # Given: IDLE state
        # When: random utterance with no wake phrase
        # Then: nothing spoken, state unchanged
        self.handler("the weather is nice today")
        self.assertEqual(self.spoken, [])
        self.assertEqual(self.state.state, _State.IDLE)

    def test_idle_ignores_empty_string(self):
        self.handler("")
        self.assertEqual(self.spoken, [])
        self.assertEqual(self.state.state, _State.IDLE)

    def test_awaiting_ignores_ambiguous_utterance(self):
        # Given: AWAITING_CONFIRMATION for BA115
        # When: "maybe" is heard (neither yes nor no)
        # Then: nothing spoken, state unchanged
        self.handler("hey mini BA115")
        initial_spoken_count = len(self.spoken)
        self.handler("maybe")
        self.assertEqual(len(self.spoken), initial_spoken_count)
        self.assertEqual(self.state.state, _State.AWAITING_CONFIRMATION)

    def test_awaiting_ignores_wake_phrase_without_code(self):
        # Given: AWAITING_CONFIRMATION
        # When: "hey mini" with no code follows
        # Then: state unchanged (no replacement, no response)
        self.handler("hey mini BA115")
        initial_spoken_count = len(self.spoken)
        self.handler("hey mini")
        self.assertEqual(len(self.spoken), initial_spoken_count)
        self.assertEqual(self.state.pending_code, "BA115")


# ---------------------------------------------------------------------------
# msg.text protocol (SpeechRecogniseResponse-like object)
# ---------------------------------------------------------------------------


class TestMsgTextProtocol(unittest.TestCase):
    """Handler correctly extracts .text from message objects."""

    def setUp(self):
        self.schedule, self.path = _make_schedule({"BA115": "A"})
        self.spoken = []
        self.state = _RunnerState()
        self.handler = build_speech_handler(
            self.state, self.schedule, self.spoken.append
        )

    def tearDown(self):
        os.unlink(self.path)

    def test_object_with_text_attribute_is_processed(self):
        # Given: a _FakeMsg object with text="hey mini BA115"
        # When: handler is called with that object
        # Then: confirmation prompt is spoken
        self.handler(_FakeMsg("hey mini BA115"))
        self.assertEqual(self.state.state, _State.AWAITING_CONFIRMATION)
        self.assertEqual(len(self.spoken), 1)

    def test_full_flow_via_fake_msg_objects(self):
        # Given/When: full wake -> confirm flow using _FakeMsg objects
        # Then: belt announcement is spoken
        self.handler(_FakeMsg("hey mini BA115"))
        self.handler(_FakeMsg("yes"))
        self.assertIn(_BELT_ANNOUNCE.format(code="BA115", belt="A", direction="front"), self.spoken)


# ---------------------------------------------------------------------------
# Malformed / noisy ASR input
# ---------------------------------------------------------------------------


class TestMalformedInput(unittest.TestCase):
    """ASR noise and partial wake phrases are handled without crashing."""

    def setUp(self):
        self.schedule, self.path = _make_schedule({"BA115": "A"})
        self.spoken = []
        self.state = _RunnerState()
        self.handler = build_speech_handler(
            self.state, self.schedule, self.spoken.append
        )

    def tearDown(self):
        os.unlink(self.path)

    def test_partial_wake_hey_only_is_ignored(self):
        # Given: "hey BA115" - missing "mini"
        # Then: no prompt, state stays IDLE
        self.handler("hey BA115")
        self.assertEqual(self.spoken, [])
        self.assertEqual(self.state.state, _State.IDLE)

    def test_spoken_digits_in_wake_phrase(self):
        # Given: "hey mini BA one one five" (ASR renders digits as words)
        # Then: extracts BA115, speaks confirmation
        self.handler("hey mini BA one one five")
        self.assertEqual(self.state.state, _State.AWAITING_CONFIRMATION)
        self.assertEqual(self.state.pending_code, "BA115")

    def test_noise_before_wake_phrase(self):
        # Given: "um excuse me hey mini BA115"
        # Then: still extracts BA115
        self.handler("um excuse me hey mini BA115")
        self.assertEqual(self.state.state, _State.AWAITING_CONFIRMATION)
        self.assertIn("BA115", self.spoken[0])

    def test_yes_with_extra_words_is_not_confirmation(self):
        # Given: AWAITING_CONFIRMATION
        # When: "yes please" (not a bare yes)
        # Then: classify_confirmation returns None; state unchanged
        self.handler("hey mini BA115")
        spoken_before = len(self.spoken)
        self.handler("yes please")
        self.assertEqual(len(self.spoken), spoken_before)
        self.assertEqual(self.state.state, _State.AWAITING_CONFIRMATION)


# ---------------------------------------------------------------------------
# _RunnerState unit tests
# ---------------------------------------------------------------------------


class TestRunnerState(unittest.TestCase):
    """_RunnerState dataclass behaves correctly."""

    def test_initial_state_is_idle(self):
        s = _RunnerState()
        self.assertEqual(s.state, _State.IDLE)
        self.assertIsNone(s.pending_code)

    def test_await_confirmation_sets_state_and_code(self):
        s = _RunnerState()
        s.await_confirmation("TR123")
        self.assertEqual(s.state, _State.AWAITING_CONFIRMATION)
        self.assertEqual(s.pending_code, "TR123")

    def test_reset_returns_to_idle(self):
        s = _RunnerState()
        s.await_confirmation("TR123")
        s.reset()
        self.assertEqual(s.state, _State.IDLE)
        self.assertIsNone(s.pending_code)


class TestTtsTaskRetention(unittest.TestCase):
    def setUp(self):
        _ACTIVE_TTS_TASKS.clear()

    def tearDown(self):
        _ACTIVE_TTS_TASKS.clear()

    def test_speak_retains_task_until_done_callback_runs(self):
        class _FakeTask:
            def __init__(self) -> None:
                self._callback = None

            def add_done_callback(self, callback):
                self._callback = callback

            def exception(self):
                return None

        fake_task = _FakeTask()
        speaker = _make_tts_speaker()

        def _fake_create_task(coro):
            coro.close()
            return fake_task

        with patch("guidance_robot.asyncio.create_task", side_effect=_fake_create_task):
            speaker("hello belt")

        self.assertEqual(len(_ACTIVE_TTS_TASKS), 1)
        self.assertIn(fake_task, _ACTIVE_TTS_TASKS)
        self.assertIsNotNone(fake_task._callback)

        callback = fake_task._callback
        assert callback is not None
        callback(fake_task)

        self.assertEqual(len(_ACTIVE_TTS_TASKS), 0)


if __name__ == "__main__":
    unittest.main()
