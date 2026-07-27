"""Pure speech-belt to physical-route mapping for the finite demo."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping

EXPECTED_BELT_DIRECTIONS = {"A": "front", "B": "left", "C": "right", "D": "back"}


@dataclass(frozen=True)
class RouteSpec:
    belt_id: str
    speech_direction: str
    approach_right_steps: int

    @property
    def return_restore_right_steps(self) -> int:
        return (-(self.approach_right_steps + 5)) % 10

    def validate(self) -> None:
        if self.belt_id not in EXPECTED_BELT_DIRECTIONS:
            raise ValueError(f"unsupported belt id: {self.belt_id}")
        if self.speech_direction != EXPECTED_BELT_DIRECTIONS[self.belt_id]:
            raise ValueError(f"direction mismatch for belt {self.belt_id}")
        if not isinstance(self.approach_right_steps, int) or not 0 <= self.approach_right_steps <= 9:
            raise ValueError("approach_right_steps must be an integer from 0 through 9")
        if (self.approach_right_steps + 5 + self.return_restore_right_steps) % 10 != 0:
            raise ValueError("route heading does not close in 10 turn steps")


ROUTES = {
    "A": RouteSpec("A", "front", 0),
    "B": RouteSpec("B", "left", 3),
    "C": RouteSpec("C", "right", 8),
    "D": RouteSpec("D", "back", 5),
}
for _route in ROUTES.values():
    _route.validate()


def validate_belt_mapping(mapping: Mapping[str, str]) -> None:
    normalised = {str(key).strip().upper(): str(value).strip().lower() for key, value in mapping.items()}
    if normalised != EXPECTED_BELT_DIRECTIONS:
        raise ValueError(f"schedule belts must be exactly {EXPECTED_BELT_DIRECTIONS}")


def route_for_belt(belt_id: str) -> RouteSpec:
    key = belt_id.strip().upper()
    try:
        route = ROUTES[key]
    except KeyError as exc:
        raise ValueError(f"unsupported belt id: {belt_id}") from exc
    route.validate()
    return route
