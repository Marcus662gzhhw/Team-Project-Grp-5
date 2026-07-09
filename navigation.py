"""Node-11 destination-acquisition handoff contract.

Controller retains destination acquisition end to end: ASR -> has_wake_phrase ->
extract_flight_code -> confirm (yes/no) -> schedule.lookup_belt_and_direction(code)
-> _routes.get(belt). The controller then hands the nav module three separate
arguments: route: _Route (fields turn_deg and distance_m only), belt_id: str
(the _routes dict key), and direction: str (controller state _pending_direction).
_Route does not carry belt_id or direction.

Nav owns movement only for nodes 11-21 and emits no TTS. The controller speaks
the arrival and return prompts at nodes 16 and 21; nav signals back to the
controller.

Obstacle checks at nodes 14 and 19 are a controller-provided hook that the nav
loop calls. Obstacle logic stays in the controller.
"""

from __future__ import annotations

import inspect
from collections.abc import Awaitable, Callable
from typing import Protocol, cast

from sim.simcore.config import SimConfig
from sim.simcore.results import RunSummary
from sim.simcore.world import FORWARD, LEFTWARD, RIGHTWARD, SimWorld


class RouteLike(Protocol):
    turn_deg: int
    distance_m: float


def turn_steps(degrees: float, degrees_per_turn_step: float) -> int:
    return round(abs(float(degrees)) / float(degrees_per_turn_step))


def distance_to_steps(distance_m: float, step_distance_m: float) -> int:
    return max(0, int(round(float(distance_m) / float(step_distance_m))))


def heading_delta(target_deg: float, heading_deg: float) -> float:
    return (float(target_deg) - float(heading_deg) + 180.0) % 360.0 - 180.0


class NavModule:
    def __init__(
        self,
        *,
        world: SimWorld,
        config: SimConfig,
        move_robot: Callable[[int, int], object] | None = None,
        turn_degrees: Callable[[int], object] | None = None,
        walk_route_steps: Callable[..., object] | None = None,
        handle_obstacle: Callable[[str], object] | None = None,
        abort_guidance: Callable[[str], RunSummary] | None = None,
        make_summary: Callable[..., RunSummary] | None = None,
        signal_return_complete: Callable[[], None] | None = None,
        trace_pose: Callable[..., object] | None = None,
    ) -> None:
        self.world: SimWorld = world
        self.config: SimConfig = config
        self._move_robot: Callable[[int, int], object] | None = move_robot
        self._turn_degrees: Callable[[int], object] | None = turn_degrees
        self._walk_route_steps: Callable[..., object] | None = walk_route_steps
        self._handle_obstacle: Callable[[str], object] | None = handle_obstacle
        self._abort_guidance: Callable[[str], RunSummary] | None = abort_guidance
        self._make_summary_hook: Callable[..., RunSummary] | None = make_summary
        self._signal_return_complete: Callable[[], None] | None = signal_return_complete
        self._trace_pose: Callable[..., object] | None = trace_pose

        self._route: RouteLike | None = None
        self._route_steps: int = 0
        self._belt_id: str | None = None
        self._direction: str | None = None
        self._initial_heading_deg: float = float(world.heading_deg)

        self.arrival_signaled: bool = False
        self.return_complete_signaled: bool = False

    async def start_guidance(
        self,
        route: RouteLike,
        belt_id: str,
        direction: str | None,
    ) -> None:
        self._route = route
        self._route_steps = self._distance_to_steps(route.distance_m)
        self._belt_id = belt_id
        self._direction = direction
        self._initial_heading_deg = float(self.world.heading_deg)
        self.arrival_signaled = False
        self.return_complete_signaled = False

    async def move_outbound(
        self,
        *,
        route: RouteLike | None = None,
        route_steps: int | None = None,
        belt_id: str | None = None,
        direction: str | None = None,
    ) -> RunSummary | None:
        self._store_guidance(route=route, route_steps=route_steps, belt_id=belt_id, direction=direction)
        current_route = self._require_route()

        turned = await self._turn(current_route.turn_deg)
        if not turned:
            return self._abort_or_summary("motion_unavailable")
        self._trace("outbound", "after_turn")

        walked = await self._walk(self._route_steps, leg="outbound")
        if not walked:
            return self._abort_or_summary("motion_unavailable")
        self._trace("outbound", "after_walk")

        _ = self.arrival_distance_within_tolerance(self._route_steps)
        self.arrival_signaled = True
        return None

    async def turn_to_origin(self) -> RunSummary | None:
        turned = await self._turn(180)
        if not turned:
            return self._abort_or_summary("motion_unavailable")
        self._trace("return", "after_turn")
        return None

    async def move_return(
        self,
        *,
        route_steps: int | None = None,
        initial_heading_deg: float | None = None,
    ) -> RunSummary:
        if route_steps is not None:
            self._route_steps = max(0, int(route_steps))
        if initial_heading_deg is not None:
            self._initial_heading_deg = float(initial_heading_deg)

        walked = await self._walk(self._route_steps, leg="return")
        if not walked:
            return self._abort_or_summary("motion_unavailable")

        if self.world.distance_to_origin() > float(self.config.return_tolerance_m):
            return self._abort_or_summary("return_tolerance_exceeded")

        heading_error = self._heading_delta_to(self._initial_heading_deg)
        if abs(heading_error) > float(self.config.return_tolerance_deg):
            correction_deg = int(round(heading_error / 90.0)) * 90
            if correction_deg:
                turned = await self._turn(correction_deg)
                if not turned:
                    return self._abort_or_summary("motion_unavailable")

        self._trace("return", "complete")
        self.return_complete_signaled = True
        if self._signal_return_complete is not None:
            self._signal_return_complete()
        return self._make_summary(state="idle", failure_reason=None)

    def arrival_distance_within_tolerance(self, route_steps: int | None = None) -> bool:
        if route_steps is None:
            route_steps = self._route_steps

        expected_distance_m = int(route_steps) * float(self.config.step_distance_m)
        actual_distance_m = float(self.world.distance_travelled_m)
        distance_error = abs(actual_distance_m - expected_distance_m)
        if distance_error <= float(self.config.return_tolerance_m):
            self.world.record("navigation", "arrived_at_belt_within_tolerance")
            return True

        self.world.record("navigation", f"belt_arrival_drift_{distance_error:.2f}m")
        return False

    def origin_within_tolerance(self, initial_heading_deg: float | None = None) -> bool:
        if initial_heading_deg is None:
            initial_heading_deg = self._initial_heading_deg

        return (
            self.world.distance_to_origin() <= float(self.config.return_tolerance_m)
            and abs(self._heading_delta_to(initial_heading_deg))
            <= float(self.config.return_tolerance_deg)
        )

    def _store_guidance(
        self,
        *,
        route: RouteLike | None,
        route_steps: int | None,
        belt_id: str | None,
        direction: str | None,
    ) -> None:
        if route is not None:
            self._route = route
        if self._route is not None and route_steps is None and self._route_steps <= 0:
            self._route_steps = self._distance_to_steps(self._route.distance_m)
        if route_steps is not None:
            self._route_steps = max(0, int(route_steps))
        if belt_id is not None:
            self._belt_id = belt_id
        if direction is not None:
            self._direction = direction

    async def _turn(self, degrees: int) -> bool:
        if self._turn_degrees is not None:
            result = await _maybe_await(self._turn_degrees(int(degrees)))
            return bool(result)

        total_steps = turn_steps(int(degrees), self.config.degrees_per_turn_step)
        if total_steps == 0:
            return True
        if self._move_robot is None:
            raise RuntimeError("NavModule requires move_robot or turn_degrees")

        direction = LEFTWARD if int(degrees) > 0 else RIGHTWARD
        result = await _maybe_await(self._move_robot(direction, total_steps))
        return bool(result)

    async def _walk(self, steps: int, *, leg: str) -> bool:
        total_steps = max(0, int(steps))
        if self._walk_route_steps is not None:
            result = await _maybe_await(self._walk_route_steps(total_steps, leg=leg))
            return bool(result)

        if self._move_robot is None:
            raise RuntimeError("NavModule requires move_robot or walk_route_steps")
        if self._handle_obstacle is not None:
            clear = await _maybe_await(self._handle_obstacle(leg))
            if not bool(clear):
                return False

        result = await _maybe_await(self._move_robot(FORWARD, total_steps))
        return bool(result)

    def _trace(self, leg: str, phase: str) -> None:
        if self._trace_pose is None:
            return
        try:
            _ = self._trace_pose(leg, phase)
            return
        except TypeError:
            pass

        _ = self._trace_pose()

    def _make_summary(self, *, state: str, failure_reason: str | None) -> RunSummary:
        if self._make_summary_hook is not None:
            return self._make_summary_hook(state=state, failure_reason=failure_reason)

        outcome = "success" if failure_reason is None else "failed"
        return RunSummary(
            final_state=state,
            final_pose=(float(self.world.x), float(self.world.y)),
            final_heading_deg=float(self.world.heading_deg),
            battery_pct=float(self.world.battery_pct),
            distance_travelled_m=float(self.world.distance_travelled_m),
            commands_issued=0,
            tts_utterances=[str(event["detail"]) for event in self.world.log if event["kind"] == "tts"],
            outcome=outcome,
            failure_reason=failure_reason,
        )

    def _abort_or_summary(self, reason: str) -> RunSummary:
        if self._abort_guidance is not None:
            return self._abort_guidance(reason)
        return self._make_summary(state="aborted", failure_reason=reason)

    def _require_route(self) -> RouteLike:
        if self._route is None:
            raise RuntimeError("current route is not set")
        return self._route

    def _distance_to_steps(self, distance_m: float) -> int:
        return distance_to_steps(distance_m, self.config.step_distance_m)

    def _heading_delta_to(self, target_deg: float) -> float:
        return heading_delta(target_deg, self.world.heading_deg)


async def _maybe_await(value: object) -> object:
    if inspect.isawaitable(value):
        return await cast(Awaitable[object], value)
    return value


__all__ = ["NavModule", "distance_to_steps", "heading_delta", "turn_steps"]
