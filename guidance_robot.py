"""guidance_robot.py - Alpha Mini baggage-belt guidance runner.

Listens for speech via ObserveSpeechRecognise, parses utterances through
speech_logic helpers, looks up belt letters and directions from a live
FlightSchedule, and responds via StartPlayTTS.

State machine (continuous cycle)
--------------------------------
IDLE
  wake word ("hello")            -> ask for the flight, go to AWAITING_CODE
  wake word + code in one phrase -> announce belt, stay/return to IDLE
  anything else                  -> ignored

AWAITING_CODE
  flight code    -> announce belt (or not-found) -> back to IDLE
  wake word again -> re-ask
  anything else   -> ignored, keep listening for a code

After every announcement the runner returns to IDLE and the cycle repeats.
No yes/no confirmation step: fewer spoken turns survive noisy ASR better.

SDK pattern (from mini_demo/test/demo_speech_recognize.py)
-----------------------------------------------------------
- ObserveSpeechRecognise: sync callback via set_handler(); .start() registers
  the listener; the callback fires on the event loop thread.
- StartPlayTTS: awaitable block; fire-and-forget via asyncio.create_task so
  the sync callback returns immediately.
- Event loop kept alive with asyncio.get_event_loop().run_forever().

Connection (from alpha_mini_connection_check.py)
------------------------------------------------
- Serial suffix: "30000181"
- Robot type: MiniSdk.RobotType.EDU
- Sequence: get_device_by_name -> connect -> enter_program
"""

from __future__ import annotations

import asyncio
import enum
import logging
import os
import re
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Optional

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Lazy SDK imports - kept behind a try/except so the module can be imported
# in unit tests without the Alpha Mini SDK installed.
# ---------------------------------------------------------------------------

try:
    import mini.mini_sdk as MiniSdk  # type: ignore[import]
    from mini.apis.api_observe import ObserveSpeechRecognise  # type: ignore[import]
    from mini.apis.api_sound import StartPlayTTS  # type: ignore[import]

    _SDK_AVAILABLE = True
except ImportError:
    _SDK_AVAILABLE = False

from flight_data import FlightSchedule
from speech_logic import (
    best_flight_match,
    has_wake_phrase,
    normalize_flight_code,
)

# ---------------------------------------------------------------------------
# Robot identity - reuse the known-good values from alpha_mini_connection_check.py
# ---------------------------------------------------------------------------

_ROBOT_SERIAL_SUFFIX: str = "30000181"
_SEARCH_TIMEOUT_S: int = 10

# Reconnect policy: the SDK stops the loop when the link drops. Reconnect with
# a short backoff; a session lasting this long is "healthy" and resets the
# fast-failure counter, which caps runaway immediate-drop loops.
_RECONNECT_BACKOFF_S: float = 3.0
_HEALTHY_SESSION_S: float = 30.0
_MAX_FAST_FAILURES: int = 10

# ---------------------------------------------------------------------------
# Dialog strings
# ---------------------------------------------------------------------------

_ASK_CODE_PROMPT: str = "Which flight are you looking for?"
_BELT_ANNOUNCE: str = "Flight {code} is at belt {belt}, to my {direction}. Let's go."
_NOT_FOUND_REPLY: str = "Sorry, I could not find that flight. Please check the board and try again."
_RESET_REPLY: str = "Let's start over. Say hello when you're ready."

# The robot's built-in assistant emits these, and its mic re-hears our own TTS.
# Both must be ignored so the loop never acts on its own/robot's voice.
_NATIVE_PROMPT_MARKERS: tuple[str, ...] = (
    "didn't hear",
    "did not hear",
    "louder",
    "i didn't",
    "i did not",
)
_MAX_AWAIT_MISSES: int = 6
_RECENT_SPOKEN_LIMIT: int = 6

_ACTIVE_TTS_TASKS: set[asyncio.Task[Any]] = set()


def _norm(text: str) -> str:
    """Lowercase, drop punctuation, collapse whitespace - for echo comparison."""
    lowered = re.sub(r"[^a-z0-9\s]", " ", text.lower())
    return re.sub(r"\s+", " ", lowered).strip()


def _looks_like_flight_number(text: str) -> bool:
    """True when the utterance has a flight-number-like run (2-4 digits).

    Used to distinguish "said an unscheduled flight" (-> not-found reply) from
    plain chatter (-> a miss). normalize_flight_code first maps spoken digits.
    """
    return re.search(r"\d{2,4}", normalize_flight_code(text)) is not None


# ---------------------------------------------------------------------------
# State machine
# ---------------------------------------------------------------------------


class _State(enum.Enum):
    IDLE = "idle"
    AWAITING_CODE = "awaiting_code"


@dataclass
class _RunnerState:
    """All mutable state for the guidance runner in one place."""

    state: _State = _State.IDLE
    await_misses: int = 0
    recent_spoken: list[str] = field(default_factory=list)

    def reset(self) -> None:
        self.state = _State.IDLE
        self.await_misses = 0

    def await_code(self) -> None:
        self.state = _State.AWAITING_CODE
        self.await_misses = 0

    def note_spoken(self, normalised: str) -> None:
        self.recent_spoken.append(normalised)
        if len(self.recent_spoken) > _RECENT_SPOKEN_LIMIT:
            self.recent_spoken.pop(0)

    def is_own_echo(self, normalised: str) -> bool:
        return normalised in self.recent_spoken


# ---------------------------------------------------------------------------
# Core handler logic (SDK-independent; testable without a robot)
# ---------------------------------------------------------------------------


def build_speech_handler(
    runner_state: _RunnerState,
    schedule: FlightSchedule,
    speak: Callable[[str], None],
) -> Callable[[Any], None]:
    """Return a sync speech-recognition callback.

    Parameters
    ----------
    runner_state:
        Shared mutable state object for the two-state machine.
    schedule:
        Live FlightSchedule instance; lookup is called on every confirmation
        so schedule edits take effect without restart.
    speak:
        Callable that accepts a text string and enqueues a TTS task.
        In production wraps asyncio.create_task(StartPlayTTS(...).execute()).
        In tests captures spoken strings for assertion.
    """

    def say(text: str) -> None:
        runner_state.note_spoken(_norm(text))
        speak(text)

    def handler(msg: Any) -> None:
        # Accept either a real SpeechRecogniseResponse (has .text) or a plain
        # string passed by tests.
        if hasattr(msg, "text"):
            text: str = str(msg.text)
        else:
            text = str(msg)

        logger.debug("ASR text received: %r  state=%s", text, runner_state.state)
        if os.environ.get("ALPHA_MINI_DEBUG_ASR") == "1":
            print(f"[ASR] heard={text!r} state={runner_state.state}", flush=True)

        # Drop the robot's own TTS echoed back into the mic and its native
        # assistant prompts, so the loop only reacts to the passenger.
        if _is_ignorable(_norm(text), runner_state):
            return

        if runner_state.state is _State.IDLE:
            _handle_idle(text, runner_state, schedule, say)
        elif runner_state.state is _State.AWAITING_CODE:
            _handle_awaiting_code(text, runner_state, schedule, say)

    return handler


def _is_ignorable(normalised: str, runner_state: _RunnerState) -> bool:
    """True when the utterance is silence, our own TTS echo, or a native prompt."""
    if not normalised:
        return True
    if runner_state.is_own_echo(normalised):
        return True
    return any(marker in normalised for marker in _NATIVE_PROMPT_MARKERS)


def _announce_flight(
    code: str,
    runner_state: _RunnerState,
    schedule: FlightSchedule,
    speak: Callable[[str], None],
) -> None:
    """Look up the belt for *code*, speak the result, and cycle back to IDLE.

    Consults the live schedule on every call so removed/updated codes take
    effect without restarting the runner.
    """
    runner_state.reset()
    result = schedule.lookup_belt_and_direction(code)
    if result is not None:
        belt, direction = result
        speak(_BELT_ANNOUNCE.format(code=code, belt=belt, direction=direction))
    else:
        speak(_NOT_FOUND_REPLY)


def _handle_idle(
    text: str,
    runner_state: _RunnerState,
    schedule: FlightSchedule,
    speak: Callable[[str], None],
) -> None:
    if not has_wake_phrase(text):
        return

    # If a flight arrived with the wake word in one utterance, answer directly;
    # otherwise ask for the flight and keep listening for it. Matching is done
    # against the known schedule (digit-anchored + fuzzy) so noisy ASR of the
    # airline letters ("QR" -> "you are") still resolves via the flight number.
    matched = best_flight_match(text, schedule.mapping.keys())
    if matched is not None:
        _announce_flight(matched, runner_state, schedule, speak)
    else:
        runner_state.await_code()
        speak(_ASK_CODE_PROMPT)


def _handle_awaiting_code(
    text: str,
    runner_state: _RunnerState,
    schedule: FlightSchedule,
    speak: Callable[[str], None],
) -> None:
    # A fresh wake word re-drives the prompt (with or without a trailing code).
    if has_wake_phrase(text):
        matched = best_flight_match(text, schedule.mapping.keys())
        if matched is not None:
            _announce_flight(matched, runner_state, schedule, speak)
        else:
            runner_state.await_code()
            speak(_ASK_CODE_PROMPT)
        return

    matched = best_flight_match(text, schedule.mapping.keys())
    if matched is not None:
        _announce_flight(matched, runner_state, schedule, speak)
        return

    # Heard a flight-number-like utterance that matches no scheduled flight:
    # tell the passenger it is not found (informative), then return to IDLE.
    if _looks_like_flight_number(text):
        runner_state.reset()
        speak(_NOT_FOUND_REPLY)
        return

    # Otherwise it was chatter/noise; count it as a miss so a stuck
    # AWAITING_CODE always recovers to IDLE instead of hanging forever.
    runner_state.await_misses += 1
    if runner_state.await_misses >= _MAX_AWAIT_MISSES:
        runner_state.reset()
        speak(_RESET_REPLY)


# ---------------------------------------------------------------------------
# Production TTS helper
# ---------------------------------------------------------------------------


def _make_tts_speaker() -> Callable[[str], None]:
    """Return a speak() callable that fires a non-blocking TTS task."""

    def speak(text: str) -> None:
        logger.info("TTS: %r", text)
        print(f"[TTS] {text}")
        task = asyncio.create_task(StartPlayTTS(text=text).execute())  # type: ignore[name-defined]
        _ACTIVE_TTS_TASKS.add(task)

        def _on_done(completed: asyncio.Task[Any]) -> None:
            _ACTIVE_TTS_TASKS.discard(completed)
            try:
                exc = completed.exception()
            except asyncio.CancelledError:
                logger.warning("TTS task was cancelled")
                return
            if exc is not None:
                logger.error(
                    "TTS task failed: %s",
                    exc,
                    exc_info=(type(exc), exc, exc.__traceback__),
                )

        task.add_done_callback(_on_done)

    return speak


# ---------------------------------------------------------------------------
# Robot connection helpers (mirror alpha_mini_connection_check.py)
# ---------------------------------------------------------------------------


async def _connect_robot() -> bool:
    """Discover and connect to the Alpha Mini robot.

    Returns True on success, False if the robot could not be found.
    """
    if not _SDK_AVAILABLE:
        logger.error("Alpha Mini SDK not available.")
        return False

    MiniSdk.set_log_level(logging.WARNING)  # type: ignore[name-defined]
    MiniSdk.set_robot_type(MiniSdk.RobotType.EDU)  # type: ignore[name-defined]

    device: Any = await MiniSdk.get_device_by_name(  # type: ignore[name-defined]
        _ROBOT_SERIAL_SUFFIX, _SEARCH_TIMEOUT_S
    )
    if device is None:
        logger.error("Robot not found (serial suffix %r).", _ROBOT_SERIAL_SUFFIX)
        return False

    connected: bool = await MiniSdk.connect(device)  # type: ignore[name-defined]
    if not connected:
        logger.error("Connection to robot failed.")
        return False

    # Speech recognition only fires when the robot is OUT of programming mode.
    # Default: do NOT enter program mode. Set ALPHA_MINI_ENTER_PROGRAM=1 to opt in.
    if os.environ.get("ALPHA_MINI_ENTER_PROGRAM") == "1":
        await MiniSdk.enter_program()  # type: ignore[name-defined]
        await asyncio.sleep(6)  # let the robot finish its "enter program" TTS
    else:
        logger.info("Staying out of programming mode (speech recognition active).")
    return True


async def _disconnect_robot() -> None:
    if not _SDK_AVAILABLE:
        return
    if os.environ.get("ALPHA_MINI_ENTER_PROGRAM") == "1":
        await MiniSdk.quit_program()  # type: ignore[name-defined]
    await MiniSdk.release()  # type: ignore[name-defined]


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------


def run(schedule_path: str = "flights.json") -> None:
    """Connect and run the guidance loop, auto-reconnecting on a dropped link.

    The SDK stops the event loop when the robot's websocket connection closes,
    which surfaces here as RuntimeError("Event loop stopped before Future
    completed"). Rather than crash, we reconnect with a short backoff so a
    dropped connection (e.g. the robot's native assistant grabbing the mic)
    does not kill the runner. A healthy session resets the failure counter;
    repeated immediate drops eventually give up with a clear message.
    """
    # Build the schedule, conversation state, and TTS speaker ONCE and reuse
    # them across reconnects. If the link drops mid-conversation (e.g. between
    # "hello" and the flight code), preserving runner_state means the code is
    # still accepted after reconnect instead of being lost to a fresh IDLE.
    schedule = FlightSchedule(schedule_path)
    runner_state = _RunnerState()
    speak = _make_tts_speaker()

    consecutive_fast_failures = 0
    while True:
        start = time.monotonic()
        try:
            asyncio.run(_async_run(schedule, runner_state, speak))
            return
        except KeyboardInterrupt:
            logger.info("Guidance runner stopped by user.")
            print("\nStopped.")
            return
        except RuntimeError as exc:
            if "Event loop stopped" not in str(exc):
                raise

        lasted = time.monotonic() - start
        if lasted >= _HEALTHY_SESSION_S:
            consecutive_fast_failures = 0
        else:
            consecutive_fast_failures += 1

        if consecutive_fast_failures > _MAX_FAST_FAILURES:
            logger.error("Robot connection kept dropping; giving up.")
            print("Robot connection kept dropping. Restart the robot, then relaunch.")
            return

        print(
            f"Connection dropped after {lasted:.0f}s; reconnecting in "
            f"{_RECONNECT_BACKOFF_S:.0f}s..."
        )
        time.sleep(_RECONNECT_BACKOFF_S)


async def _async_run(
    schedule: FlightSchedule,
    runner_state: _RunnerState,
    speak: Callable[[str], None],
) -> None:
    connected = await _connect_robot()
    if not connected:
        logger.error("Could not connect to robot; aborting guidance runner.")
        return

    observe = ObserveSpeechRecognise()  # type: ignore[name-defined]
    handler = build_speech_handler(runner_state, schedule, speak)
    observe.set_handler(handler)
    observe.start()
    await asyncio.sleep(0)

    logger.info("Guidance runner started. Listening for the wake word 'hello'.")
    print("Guidance runner started. Say 'hello' to begin.")

    try:
        await asyncio.Event().wait()
    except asyncio.CancelledError:
        pass
    finally:
        observe.stop()
        await _disconnect_robot()
