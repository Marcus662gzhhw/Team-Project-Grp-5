"""guidance_robot.py - Alpha Mini baggage-belt guidance runner.

Listens for speech via ObserveSpeechRecognise, parses utterances through
speech_logic helpers, looks up belt letters and directions from a live
FlightSchedule, and responds via StartPlayTTS.

State machine
-------------
IDLE
  hey mini <code>  -> speak confirmation prompt -> AWAITING_CONFIRMATION
  anything else    -> ignored

AWAITING_CONFIRMATION (pending_code is set)
  yes              -> look up belt, speak result -> IDLE
  no               -> speak cancellation -> IDLE
  hey mini <code>  -> replace pending code, speak new confirmation
  anything else    -> ignored, stay in AWAITING_CONFIRMATION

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
    classify_confirmation,
    extract_flight_code,
    has_wake_phrase,
)

# ---------------------------------------------------------------------------
# Robot identity - reuse the known-good values from alpha_mini_connection_check.py
# ---------------------------------------------------------------------------

_ROBOT_SERIAL_SUFFIX: str = "30000181"
_SEARCH_TIMEOUT_S: int = 10

# ---------------------------------------------------------------------------
# Dialog strings
# ---------------------------------------------------------------------------

_CONFIRM_PROMPT: str = "Did you say flight {code}?"
_BELT_ANNOUNCE: str = "Flight {code} is at belt {belt}, to my {direction}. Let's go."
_CANCEL_REPLY: str = "Okay, cancelled. Say hey mini followed by a flight code when ready."
_NOT_FOUND_REPLY: str = "Sorry, I could not find that flight. Please check the board and try again."

_ACTIVE_TTS_TASKS: set[asyncio.Task[Any]] = set()

# ---------------------------------------------------------------------------
# State machine
# ---------------------------------------------------------------------------


class _State(enum.Enum):
    IDLE = "idle"
    AWAITING_CONFIRMATION = "awaiting_confirmation"


@dataclass
class _RunnerState:
    """All mutable state for the guidance runner in one place."""

    state: _State = _State.IDLE
    pending_code: Optional[str] = field(default=None)

    def reset(self) -> None:
        self.state = _State.IDLE
        self.pending_code = None

    def await_confirmation(self, code: str) -> None:
        self.state = _State.AWAITING_CONFIRMATION
        self.pending_code = code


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

        if runner_state.state is _State.IDLE:
            _handle_idle(text, runner_state, schedule, speak)
        elif runner_state.state is _State.AWAITING_CONFIRMATION:
            _handle_awaiting(text, runner_state, schedule, speak)

    return handler


def _handle_idle(
    text: str,
    runner_state: _RunnerState,
    schedule: FlightSchedule,
    speak: Callable[[str], None],
) -> None:
    if not has_wake_phrase(text):
        return

    code = extract_flight_code(text)
    if code is None:
        logger.debug("Wake phrase heard but no flight code extracted; ignoring.")
        return

    runner_state.await_confirmation(code)
    speak(_CONFIRM_PROMPT.format(code=code))


def _handle_awaiting(
    text: str,
    runner_state: _RunnerState,
    schedule: FlightSchedule,
    speak: Callable[[str], None],
) -> None:
    # A new wake phrase replaces the pending code without requiring confirmation.
    if has_wake_phrase(text):
        code = extract_flight_code(text)
        if code is not None:
            runner_state.await_confirmation(code)
            speak(_CONFIRM_PROMPT.format(code=code))
            return

    confirmation = classify_confirmation(text)

    if confirmation == "yes":
        code = runner_state.pending_code
        runner_state.reset()
        # Consult the live schedule on every lookup so removed/updated codes
        # take effect without restarting the runner.
        result = schedule.lookup_belt_and_direction(code or "")
        if result is not None:
            belt, direction = result
            speak(_BELT_ANNOUNCE.format(code=code or "", belt=belt, direction=direction))
        else:
            speak(_NOT_FOUND_REPLY)

    elif confirmation == "no":
        runner_state.reset()
        speak(_CANCEL_REPLY)

    # Any other utterance: stay in AWAITING_CONFIRMATION, say nothing.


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
    """Connect to the robot and start the guidance loop.

    Blocks until the event loop is stopped (e.g. KeyboardInterrupt).
    """
    asyncio.run(_async_run(schedule_path))


async def _async_run(schedule_path: str) -> None:
    schedule = FlightSchedule(schedule_path)
    runner_state = _RunnerState()
    speak = _make_tts_speaker()

    connected = await _connect_robot()
    if not connected:
        logger.error("Could not connect to robot; aborting guidance runner.")
        return

    observe = ObserveSpeechRecognise()  # type: ignore[name-defined]
    handler = build_speech_handler(runner_state, schedule, speak)
    observe.set_handler(handler)
    observe.start()
    await asyncio.sleep(0)

    logger.info("Guidance runner started. Listening for 'hey mini <flight code>'.")
    print("Guidance runner started. Say 'hey mini <flight code>' to begin.")

    try:
        await asyncio.Event().wait()
    except asyncio.CancelledError:
        pass
    finally:
        observe.stop()
        await _disconnect_robot()
