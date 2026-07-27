import asyncio
import unittest
from types import SimpleNamespace

import fixed_forward_demo as demo


class FakeSdk:
    class RobotType:
        EDU = "EDU"

    def __init__(self, events):
        self.events = events

    def set_robot_type(self, robot_type):
        self.events.append(("set_robot_type", robot_type))

    async def get_device_by_name(self, serial, timeout):
        self.events.append(("get_device_by_name", serial, timeout))
        return "device"

    async def connect(self, device):
        self.events.append(("connect", device))
        return True

    async def enter_program(self):
        self.events.append("enter_program")

    async def quit_program(self):
        self.events.append("quit_program")

    async def release(self):
        self.events.append("release")


class FixedForwardDemoTests(unittest.TestCase):
    def test_steps_are_positive_integer_and_bounded(self):
        for value in (0, -1, True, 1.5, 121):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    demo.validate_steps(value)  # type: ignore[arg-type]
        demo.validate_steps(1)
        demo.validate_steps(120)

    def test_sends_one_forward_command_with_requested_steps(self):
        commands = []
        events = []
        sdk = FakeSdk(events)

        class MoveRobot:
            def __init__(self, **kwargs):
                commands.append(kwargs)

            async def execute(self):
                return SimpleNamespace(isSuccess=True)

        response = asyncio.run(
            demo.move_forward(
                "robot-1", 7, sdk_loader=lambda: (sdk, MoveRobot, SimpleNamespace(FORWARD="FORWARD"))
            )
        )
        self.assertTrue(response.isSuccess)
        self.assertEqual(commands, [{"direction": "FORWARD", "step": 7}])
        self.assertEqual(
            events,
            [
                ("set_robot_type", "EDU"),
                ("get_device_by_name", "robot-1", 10),
                ("connect", "device"),
                "enter_program",
                "quit_program",
                "release",
            ],
        )

    def test_failed_command_still_closes_sdk(self):
        events = []
        sdk = FakeSdk(events)

        class MoveRobot:
            def __init__(self, **kwargs):
                pass

            async def execute(self):
                events.append("execute")
                raise RuntimeError("command failed")

        with self.assertRaises(RuntimeError):
            asyncio.run(
                demo.move_forward(
                    "robot-1", 1, sdk_loader=lambda: (sdk, MoveRobot, SimpleNamespace(FORWARD="FORWARD"))
                )
            )
        self.assertEqual(events[-2:], ["quit_program", "release"])


if __name__ == "__main__":
    unittest.main()
