"""Demo-only fixed forward motion for Alpha Mini.

This module intentionally has no sensor or obstacle-navigation behavior.  The SDK
is imported only when a live command is requested.
"""
from __future__ import annotations

from typing import Any, Callable

MAX_FORWARD_STEPS = 120


def load_sdk() -> tuple[Any, Any, Any]:
    import mini.mini_sdk as MiniSdk
    from mini.apis.api_action import MoveRobot, MoveRobotDirection

    return MiniSdk, MoveRobot, MoveRobotDirection


def validate_steps(steps: int) -> None:
    if not isinstance(steps, int) or isinstance(steps, bool) or steps <= 0:
        raise ValueError("steps must be a positive integer")
    if steps > MAX_FORWARD_STEPS:
        raise ValueError(f"steps exceed safety cap {MAX_FORWARD_STEPS}")


async def connect_robot(serial: str, sdk: Any) -> None:
    sdk.set_robot_type(sdk.RobotType.EDU)
    device = await sdk.get_device_by_name(serial, 10)
    if device is None:
        raise RuntimeError(f"robot not found for serial suffix {serial}")
    if not await sdk.connect(device):
        raise RuntimeError(f"failed to connect to robot {serial}")
    await sdk.enter_program()


async def close_sdk(sdk: Any) -> None:
    try:
        await sdk.quit_program()
    finally:
        await sdk.release()


async def move_forward(
    serial: str,
    steps: int,
    sdk_loader: Callable[[], tuple[Any, Any, Any]] = load_sdk,
) -> Any:
    validate_steps(steps)
    sdk, MoveRobot, MoveRobotDirection = sdk_loader()
    try:
        await connect_robot(serial, sdk)
        response = await MoveRobot(
            direction=MoveRobotDirection.FORWARD,
            step=steps,
        ).execute()
        if getattr(response, "isSuccess", None) is not True:
            raise RuntimeError("forward motion result was unsuccessful or unknown")
        return response
    finally:
        await close_sdk(sdk)
