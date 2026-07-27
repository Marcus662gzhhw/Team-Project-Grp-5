import asyncio
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from end_to_end_guidance import EndToEndFailure, FrozenDestination, main, run_transaction
from flight_data import FlightSchedule


class FakeSpeech:
    def __init__(self, utterances, events, close_success=True):
        self.utterances = utterances
        self.events = events
        self.close_success = close_success
        self.callback = None

    async def open(self):
        self.events.append("speech-open")

    def start(self, callback):
        self.events.append("speech-start")
        self.callback = callback
        for utterance in self.utterances:
            callback(utterance)

    def stop(self):
        self.events.append("speech-stop")

    async def speak(self, text):
        self.events.append(("announce", text))

    async def close(self):
        self.events.append("speech-close")
        return self.close_success


def make_schedule():
    handle = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8")
    json.dump({
        "belts": {"A": "front", "B": "left", "C": "right", "D": "back"},
        "flights": {"BA115": "A", "EK120": "B", "SQ318": "C", "QR845": "D"},
    }, handle)
    handle.close()
    return Path(handle.name)


class EndToEndGuidanceTests(unittest.TestCase):
    def run_async(self, awaitable):
        return asyncio.run(awaitable)

    def test_one_message_flow_closes_speech_before_frozen_motion(self):
        path = make_schedule()
        try:
            events = []
            speech = FakeSpeech(["hello BA115"], events)
            destinations = []

            async def motion(destination):
                events.append("motion")
                destinations.append(destination)
                return {"success": True}

            result = self.run_async(run_transaction(FlightSchedule(str(path)), lambda: speech, motion, 1))
            self.assertEqual(result, {"success": True})
            self.assertLess(events.index(("announce", "Flight BA115 is at belt A, to my front. Let's go.")), events.index("speech-stop"))
            self.assertLess(events.index("speech-close"), events.index("motion"))
            self.assertEqual(destinations[0], FrozenDestination("BA115", "A", "front", destinations[0].route))
        finally:
            path.unlink()

    def test_split_wake_and_code_flow(self):
        path = make_schedule()
        try:
            events = []
            speech = FakeSpeech(["hello", "EK 120"], events)
            destinations = []

            async def motion(destination):
                destinations.append(destination)

            self.run_async(run_transaction(FlightSchedule(str(path)), lambda: speech, motion, 1))
            self.assertEqual((destinations[0].flight, destinations[0].belt, destinations[0].direction), ("EK120", "B", "left"))
        finally:
            path.unlink()

    def test_unmatched_flight_and_speech_shutdown_fail_before_motion(self):
        path = make_schedule()
        try:
            for utterances, close_success in [(["hello ZZ999"], True), (["hello BA115"], False)]:
                events = []
                speech = FakeSpeech(utterances, events, close_success)
                motion_called = []

                async def motion(destination):
                    motion_called.append(destination)

                with self.assertRaises(EndToEndFailure):
                    self.run_async(run_transaction(FlightSchedule(str(path)), lambda: speech, motion, 1))
                self.assertEqual(motion_called, [])
        finally:
            path.unlink()

    def test_navigation_failure_is_terminal(self):
        path = make_schedule()
        try:
            events = []
            speech = FakeSpeech(["hello SQ318"], events)
            calls = []

            async def motion(destination):
                calls.append(destination)
                raise RuntimeError("navigation failed")

            with self.assertRaises(RuntimeError):
                self.run_async(run_transaction(FlightSchedule(str(path)), lambda: speech, motion, 1))
            self.assertEqual(len(calls), 1)
        finally:
            path.unlink()

    def test_dry_run_is_sdk_free_and_requires_snapshot(self):
        self.assertNotIn("mini", sys.modules)
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(main(["--dry-run", "--flight", "BA115", "--belt", "A"]), 0)
        payload = json.loads(output.getvalue())
        self.assertTrue(payload["dry_run"])
        self.assertEqual(payload["operation"], {"direction": "FORWARD", "steps": 1, "dry_run": True})
        self.assertNotIn("mini", sys.modules)

    def test_dry_run_forward_steps_are_temporary_motion_amount(self):
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(main(["--dry-run", "--flight", "BA115", "--belt", "A", "--forward-steps", "4"]), 0)
        payload = json.loads(output.getvalue())
        self.assertEqual(payload["operation"]["steps"], 4)


if __name__ == "__main__":
    unittest.main()
