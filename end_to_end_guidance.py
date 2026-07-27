"""Finite speech-to-fixed-forward-motion transaction.

This is the normal integration entrypoint.  Speech and motion sessions are strictly
sequential; no reconnect loop or human checkpoint is used.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
from dataclasses import dataclass
from typing import Any, Awaitable, Callable

from fixed_forward_demo import move_forward, validate_steps
from flight_data import FlightSchedule
from navigation_routes import RouteSpec, route_for_belt, validate_belt_mapping
from speech_logic import best_flight_match, extract_bare_flight_code, extract_flight_code, has_wake_phrase


class EndToEndFailure(RuntimeError):
    pass


@dataclass(frozen=True)
class FrozenDestination:
    flight: str
    belt: str
    direction: str
    route: RouteSpec


def _success(receipt: Any) -> bool:
    if receipt is True:
        return True
    return bool(getattr(receipt, "success", False))


async def _maybe_await(value: Any) -> Any:
    if hasattr(value, "__await__"):
        return await value
    return value


async def capture_flight(session: Any, candidates: list[str], timeout_seconds: float) -> str:
    queue: asyncio.Queue[str] = asyncio.Queue()

    def on_speech(message: Any) -> None:
        text = str(getattr(message, "text", message))
        queue.put_nowait(text)

    await _maybe_await(session.start(on_speech))
    awaiting_code = False
    while True:
        try:
            text = await asyncio.wait_for(queue.get(), timeout_seconds)
        except asyncio.TimeoutError as exc:
            raise EndToEndFailure("speech request timed out") from exc
        if has_wake_phrase(text):
            matched = best_flight_match(text, candidates)
            if matched is not None:
                return matched
            if extract_flight_code(text) is not None:
                raise EndToEndFailure("unrecognized flight request")
            awaiting_code = True
            continue
        if awaiting_code:
            bare = extract_bare_flight_code(text)
            matched = best_flight_match(bare or text, candidates)
            if matched is not None:
                return matched
            raise EndToEndFailure("unrecognized flight request")


async def run_transaction(
    schedule: FlightSchedule,
    speech_session_factory: Callable[[], Any],
    motion_runner: Callable[[FrozenDestination], Awaitable[Any]],
    speech_timeout_seconds: float,
) -> Any:
    """Capture, announce, close speech, then run exactly one frozen route."""
    if speech_timeout_seconds <= 0:
        raise ValueError("speech_timeout_seconds must be positive")
    belt_mapping = {belt: schedule.direction_for_belt(belt) or "" for belt in "ABCD"}
    validate_belt_mapping(belt_mapping)
    session = await _maybe_await(speech_session_factory())
    speech_closed = False
    speech_started = False
    try:
        await _maybe_await(session.open())
        speech_started = True
        flight = await capture_flight(session, list(schedule.mapping.keys()), speech_timeout_seconds)
        lookup = schedule.lookup_belt_and_direction(flight)
        if lookup is None:
            raise EndToEndFailure("flight is not mapped to a belt and direction")
        belt, direction = lookup
        route = route_for_belt(belt)
        destination = FrozenDestination(flight, belt, direction, route)
        await _maybe_await(session.speak(f"Flight {flight} is at belt {belt}, to my {direction}. Let's go."))
        stop_result = await _maybe_await(session.stop())
        if stop_result is not None and not _success(stop_result):
            raise EndToEndFailure("speech observer shutdown was uncertain")
        close_result = await _maybe_await(session.close())
        speech_closed = True
        if not _success(close_result):
            raise EndToEndFailure("speech session shutdown was uncertain")
    except EndToEndFailure:
        if not speech_closed:
            try:
                if speech_started:
                    await _maybe_await(session.stop())
                await _maybe_await(session.close())
            except Exception:
                pass
        raise
    except Exception as exc:
        if not speech_closed:
            try:
                if speech_started:
                    await _maybe_await(session.stop())
                await _maybe_await(session.close())
            except Exception:
                pass
        raise EndToEndFailure("speech transaction failed; motion was not started") from exc
    return await motion_runner(destination)


def load_speech_sdk() -> tuple[Any, Any, Any, Any]:
    import mini.mini_sdk as MiniSdk
    from mini.apis.api_observe import ObserveSpeechRecognise
    from mini.apis.api_sound import StartPlayTTS
    return MiniSdk, ObserveSpeechRecognise, StartPlayTTS, MiniSdk.RobotType.EDU


class AlphaMiniSpeechSession:
    def __init__(self, serial: str, sdk_parts: tuple[Any, Any, Any, Any] | None = None):
        self.serial = serial
        self.sdk, self.observe_type, self.tts_type, self.robot_type = sdk_parts or load_speech_sdk()
        self.observer: Any = None

    async def open(self) -> None:
        self.sdk.set_robot_type(self.robot_type)
        device = await self.sdk.get_device_by_name(self.serial, 10)
        if device is None or not await self.sdk.connect(device):
            raise EndToEndFailure("speech robot connection failed")

    def start(self, callback: Callable[[Any], None]) -> None:
        self.observer = self.observe_type()
        self.observer.set_handler(callback)
        self.observer.start()

    def stop(self) -> None:
        if self.observer is not None:
            self.observer.stop()
            self.observer = None

    async def speak(self, text: str) -> None:
        response = await self.tts_type(text=text).execute()
        if hasattr(response, "isSuccess") and response.isSuccess is not True:
            raise EndToEndFailure("TTS announcement failed")

    async def close(self) -> bool:
        await self.sdk.release()
        return True


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Finite speech-to-fixed-forward guidance demo")
    parser.add_argument("--schedule", default="flights.json")
    parser.add_argument("--serial", default="30000181")
    parser.add_argument("--speech-timeout-seconds", type=float, default=30.0)
    parser.add_argument("--forward-steps", type=int, default=1)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--flight", help="Only for dry-run audit snapshots")
    parser.add_argument("--belt", choices=("A", "B", "C", "D"), help="Only for dry-run audit snapshots")
    return parser


async def run_live(args: argparse.Namespace) -> Any:
    schedule = FlightSchedule(args.schedule)
    validate_steps(args.forward_steps)

    def speech_factory() -> AlphaMiniSpeechSession:
        return AlphaMiniSpeechSession(args.serial)

    async def motion_runner(destination: FrozenDestination) -> Any:
        response = await move_forward(args.serial, args.forward_steps)
        return {
            "dry_run": False,
            "serial": args.serial,
            "operation": {"direction": "FORWARD", "steps": args.forward_steps},
            "result": {"isSuccess": response.isSuccess},
        }

    return await run_transaction(schedule, speech_factory, motion_runner, args.speech_timeout_seconds)


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.dry_run:
            if not args.flight or not args.belt:
                raise ValueError("--dry-run requires --flight and --belt snapshot values")
            validate_steps(args.forward_steps)
            route = route_for_belt(args.belt)
            payload = {
                "dry_run": True,
                "flight": args.flight,
                "destination": {"belt": route.belt_id, "direction": route.speech_direction},
                "operation": {"direction": "FORWARD", "steps": args.forward_steps, "dry_run": True},
            }
        else:
            if args.flight or args.belt:
                raise ValueError("--flight and --belt are dry-run-only; live mode obtains them from speech")
            payload = asyncio.run(run_live(args))
        print(json.dumps(payload))
        return 0
    except (ValueError, RuntimeError, EndToEndFailure) as exc:
        print(str(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
