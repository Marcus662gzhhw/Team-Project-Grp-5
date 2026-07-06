"""tests/test_guidance_robot.py - unittest suite for the guidance cycle.

Covers the continuous wake -> ask -> code -> announce -> IDLE cycle (no yes/no
confirmation), plus the live-robot hardening:
- echo suppression (robot re-hears its own TTS)
- native-assistant prompt suppression ("I didn't hear you", "please louder")
- exit-back recovery (a stuck AWAITING_CODE returns to IDLE after enough misses)
- multiple flights handled in sequence (the reported bug)

stdlib unittest only. No pytest. No Alpha Mini SDK required.
"""

import json
import os
import sys
import tempfile
import unittest
from typing import Optional
from unittest.mock import patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from guidance_robot import (
    _ACTIVE_TTS_TASKS,
    _ASK_CODE_PROMPT,
    _BELT_ANNOUNCE,
    _MAX_AWAIT_MISSES,
    _NOT_FOUND_REPLY,
    _RESET_REPLY,
    _RunnerState,
    _State,
    _make_tts_speaker,
    build_speech_handler,
)
from flight_data import FlightSchedule


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_DEFAULT_BELTS = {"A": "front", "B": "left", "C": "right", "D": "back"}


class _FakeMsg:
    """Mimics the .text attribute of a real SpeechRecogniseResponse."""

    def __init__(self, text: str) -> None:
        self.text = text


def _make_schedule(flights: dict, belts: Optional[dict] = None) -> tuple:
    """Write a full-schema schedule to a temp file; return (FlightSchedule, path)."""
    fd, path = tempfile.mkstemp(suffix=".json")
    os.close(fd)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump({"belts": belts or _DEFAULT_BELTS, "flights": flights}, fh)
    return FlightSchedule(path), path


def _bump_mtime(path: str) -> None:
    current_ns = os.stat(path).st_mtime_ns
    os.utime(path, ns=(current_ns + 2_000_000_000, current_ns + 2_000_000_000))


class _CycleTestCase(unittest.TestCase):
    """Shared fixture: three active flights A/B/C, belt D unassigned."""

    def setUp(self):
        self.schedule, self.path = _make_schedule(
            {"BA115": "A", "EK120": "B", "SQ318": "C"}
        )
        self.spoken: list[str] = []
        self.state = _RunnerState()
        self.handler = build_speech_handler(
            self.state, self.schedule, self.spoken.append
        )

    def tearDown(self):
        os.unlink(self.path)


# ---------------------------------------------------------------------------
# Wake -> ask
# ---------------------------------------------------------------------------


class TestWakeToAsk(_CycleTestCase):
    def test_hello_moves_to_awaiting_code_and_asks(self):
        # Given IDLE; When "hello"; Then ask for the flight and await a code.
        self.handler("hello")
        self.assertEqual(self.state.state, _State.AWAITING_CODE)
        self.assertEqual(self.spoken, [_ASK_CODE_PROMPT])

    def test_hello_homophone_variant(self):
        # Given IDLE; When ASR renders "hello" as "hallo."; Then still wakes.
        self.handler("hallo.")
        self.assertEqual(self.state.state, _State.AWAITING_CODE)


# ---------------------------------------------------------------------------
# Split utterance: wake and code arrive separately (real ASR behaviour)
# ---------------------------------------------------------------------------


class TestSplitUtteranceCycle(_CycleTestCase):
    def test_hello_then_bare_code_announces_and_returns_to_idle(self):
        # Given "hello" -> AWAITING_CODE; When "EK 120."; Then announce + IDLE.
        self.handler("hello")
        self.handler("EK 120.")
        self.assertEqual(
            self.spoken[-1],
            _BELT_ANNOUNCE.format(code="EK120", belt="B", direction="left"),
        )
        self.assertEqual(self.state.state, _State.IDLE)


# ---------------------------------------------------------------------------
# One-shot: wake + code in a single utterance
# ---------------------------------------------------------------------------


class TestOneShot(_CycleTestCase):
    def test_hello_and_code_together_announces_directly(self):
        self.handler("hello ba115.")
        self.assertEqual(
            self.spoken[-1],
            _BELT_ANNOUNCE.format(code="BA115", belt="A", direction="front"),
        )
        self.assertEqual(self.state.state, _State.IDLE)


# ---------------------------------------------------------------------------
# Unknown / bare-code-in-idle
# ---------------------------------------------------------------------------


class TestUnknownAndIdle(_CycleTestCase):
    def test_unknown_code_says_not_found_and_returns_to_idle(self):
        self.handler("hello")
        self.handler("XX999.")
        self.assertEqual(self.spoken[-1], _NOT_FOUND_REPLY)
        self.assertEqual(self.state.state, _State.IDLE)

    def test_bare_code_in_idle_is_ignored(self):
        # Without a wake word first, a bare code must NOT trigger anything.
        self.handler("EK 120.")
        self.assertEqual(self.spoken, [])
        self.assertEqual(self.state.state, _State.IDLE)


# ---------------------------------------------------------------------------
# Multiple flights in sequence (the reported bug)
# ---------------------------------------------------------------------------


class TestMultipleFlightsInSequence(_CycleTestCase):
    def test_three_flights_back_to_back(self):
        self.handler("hello"); self.handler("BA115.")
        self.handler("hello"); self.handler("EK120.")
        self.handler("hello"); self.handler("SQ318.")
        announced = [s for s in self.spoken if "belt" in s]
        self.assertIn(_BELT_ANNOUNCE.format(code="BA115", belt="A", direction="front"), announced)
        self.assertIn(_BELT_ANNOUNCE.format(code="EK120", belt="B", direction="left"), announced)
        self.assertIn(_BELT_ANNOUNCE.format(code="SQ318", belt="C", direction="right"), announced)
        self.assertEqual(self.state.state, _State.IDLE)


# ---------------------------------------------------------------------------
# Echo + native-prompt suppression
# ---------------------------------------------------------------------------


class TestEchoAndNativeSuppression(_CycleTestCase):
    def test_own_tts_echo_is_ignored(self):
        # After we speak the ask-prompt, the robot re-hears it; it must be ignored.
        self.handler("hello")
        self.assertEqual(self.state.await_misses, 0)
        self.handler(_ASK_CODE_PROMPT)  # our own voice echoed back
        self.assertEqual(self.state.state, _State.AWAITING_CODE)
        self.assertEqual(self.state.await_misses, 0)  # not counted as a miss

    def test_belt_announcement_echo_ignored_in_idle(self):
        self.handler("hello ba115.")
        spoken_count = len(self.spoken)
        # Robot re-hears its own announcement while IDLE.
        self.handler(_BELT_ANNOUNCE.format(code="BA115", belt="A", direction="front"))
        self.assertEqual(len(self.spoken), spoken_count)
        self.assertEqual(self.state.state, _State.IDLE)

    def test_native_assistant_prompt_ignored(self):
        self.handler("hello")
        self.handler("I didn't hear your voice, please louder.")
        self.assertEqual(self.state.state, _State.AWAITING_CODE)
        self.assertEqual(self.state.await_misses, 0)


# ---------------------------------------------------------------------------
# Exit-back recovery
# ---------------------------------------------------------------------------


class TestExitBackRecovery(_CycleTestCase):
    def test_stuck_awaiting_code_recovers_to_idle(self):
        self.handler("hello")
        for _ in range(_MAX_AWAIT_MISSES):
            self.handler("the blue one please")  # real speech, not a code
        self.assertEqual(self.state.state, _State.IDLE)
        self.assertEqual(self.spoken[-1], _RESET_REPLY)

    def test_wake_word_redrives_prompt_and_resets_misses(self):
        self.handler("hello")
        self.handler("nonsense one")
        self.assertEqual(self.state.await_misses, 1)
        self.handler("hello")  # fresh wake resets the miss counter
        self.assertEqual(self.state.await_misses, 0)
        self.assertEqual(self.state.state, _State.AWAITING_CODE)


# ---------------------------------------------------------------------------
# Live schedule reload during a cycle
# ---------------------------------------------------------------------------


class TestLiveScheduleReload(_CycleTestCase):
    def test_hotswap_new_flight_recognised_without_restart(self):
        # Belt D starts unassigned; add QR845 -> D live, then it resolves.
        self.handler("hello")
        self.handler("QR845.")
        self.assertEqual(self.spoken[-1], _NOT_FOUND_REPLY)

        with open(self.path, "w", encoding="utf-8") as fh:
            json.dump(
                {"belts": _DEFAULT_BELTS,
                 "flights": {"BA115": "A", "EK120": "B", "SQ318": "C", "QR845": "D"}},
                fh,
            )
        _bump_mtime(self.path)

        self.handler("hello")
        self.handler("QR845.")
        self.assertEqual(
            self.spoken[-1],
            _BELT_ANNOUNCE.format(code="QR845", belt="D", direction="back"),
        )


# ---------------------------------------------------------------------------
# msg.text protocol
# ---------------------------------------------------------------------------


class TestMsgTextProtocol(_CycleTestCase):
    def test_object_with_text_attribute(self):
        self.handler(_FakeMsg("hello"))
        self.assertEqual(self.state.state, _State.AWAITING_CODE)

    def test_full_flow_via_fake_msg(self):
        self.handler(_FakeMsg("hello"))
        self.handler(_FakeMsg("EK120."))
        self.assertEqual(
            self.spoken[-1],
            _BELT_ANNOUNCE.format(code="EK120", belt="B", direction="left"),
        )


# ---------------------------------------------------------------------------
# _RunnerState unit tests
# ---------------------------------------------------------------------------


class TestRunnerState(unittest.TestCase):
    def test_initial_state_is_idle(self):
        s = _RunnerState()
        self.assertEqual(s.state, _State.IDLE)
        self.assertEqual(s.await_misses, 0)

    def test_await_code_sets_state_and_clears_misses(self):
        s = _RunnerState()
        s.await_misses = 3
        s.await_code()
        self.assertEqual(s.state, _State.AWAITING_CODE)
        self.assertEqual(s.await_misses, 0)

    def test_reset_returns_to_idle(self):
        s = _RunnerState()
        s.await_code()
        s.reset()
        self.assertEqual(s.state, _State.IDLE)

    def test_note_spoken_bounded_and_echo_detected(self):
        s = _RunnerState()
        s.note_spoken("which flight are you looking for")
        self.assertTrue(s.is_own_echo("which flight are you looking for"))
        self.assertFalse(s.is_own_echo("something else"))


# ---------------------------------------------------------------------------
# TTS task retention (unchanged behaviour)
# ---------------------------------------------------------------------------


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
