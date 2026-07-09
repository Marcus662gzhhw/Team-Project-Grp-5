---
type: concept
vault: team-project
sources: ["alpha-mini-simulation/sim/controller/navigation.py", "alpha-mini-simulation/sim/controller/guidance_full_loop.py", "navigation-spec.md", "alpha-mini-simulation/sim/NAV_MODULE_TESTING.md"]
updated: 2026-07-09
tags: [team-project, cw3, coursework, navigation, movement, alpha-mini, contribution]
---

# Navigation Module — Technical Write-up (Riana)

**Source files verified:** `sim/controller/navigation.py`, `sim/controller/guidance_full_loop.py`, `navigation-spec.md`, `sim/NAV_MODULE_TESTING.md`

**Module:** [[CW#3 Group Progress Report 3]] Individual Contribution — Navigation Module (whole module ownership)

---

## Full Technical Account

I designed and implemented the entire navigation module. It handles everything from nodes 11 to 21 in the control diagram: the moment the controller hands over a confirmed destination, through outbound walking, arrival confirmation, the 180-degree turn back, return walking, and the final origin tolerance check. I built it as a standalone file with a clean dependency-injection boundary so it could be tested independently of the controller.

`navigation.py` has no imports from the controller and no TTS calls. It receives all its side-effect capabilities through injected callbacks at construction time. The controller speaks at nodes 16 and 21; the nav module only signals that it has arrived or returned. I did this deliberately so the two halves of the system stay decoupled: speech policy belongs to the controller, movement logic belongs to the nav module.

### The node-11 handoff

The controller owns destination acquisition end to end. It runs ASR, extracts the flight code, asks the passenger to confirm, looks the flight up in the schedule, and resolves the route from the layout file. Only once it has all three things in hand does it call into the nav module:

```python
await self._navigation_handoff(route, belt_id, direction)
# guidance_full_loop.py:283
# delegates to: self._nav_module.start_guidance(route, belt_id, direction)
# guidance_full_loop.py:331-333
```

Three arguments are passed separately by design. `route` is a `_Route` dataclass carrying only `turn_deg` and `distance_m`. `belt_id` is the dict key from `_routes` (the `_pending_belt` field). `direction` is the human-readable label from `_pending_direction`. The `_Route` does not carry either of the other two, so nothing can infer the belt name or direction label from the geometry alone.

```python
@dataclass(frozen=True)
class _Route:
    turn_deg: int
    distance_m: float
# guidance_full_loop.py:68-71
```

`start_guidance` stores all three, computes the step count for the route, and resets the arrival and return signals:

```python
async def start_guidance(self, route, belt_id, direction):
    self._route = route
    self._route_steps = self._distance_to_steps(route.distance_m)
    self._belt_id = belt_id
    self._direction = direction
    self._initial_heading_deg = float(self.world.heading_deg)
    self.arrival_signaled = False
    self.return_complete_signaled = False
# navigation.py:81-93
```

### The belt layout and what the numbers mean

The three belts in the layout are:

| Belt | Direction | Distance | Turn angle | Step count |
|------|-----------|----------|------------|------------|
| 1 | front | 4.0 m | 0° | 80 steps |
| 2 | back | 4.0 m | 180° | 80 steps |
| 3 | right | 5.0 m | -90° | 100 steps |

Step count comes from `distance_m / step_distance_m` where `step_distance_m = 0.05`. So belt 3: `5.0 / 0.05 = 100`. The shared helper in `navigation.py` computes this:

```python
def distance_to_steps(distance_m: float, step_distance_m: float) -> int:
    return max(0, int(round(float(distance_m) / float(step_distance_m))))
# navigation.py:38-39
```

### Turn-then-walk movement

Outbound movement follows a strict turn-then-walk sequence. `move_outbound` turns first, then walks:

```python
async def move_outbound(self, ...):
    turned = await self._turn(current_route.turn_deg)
    if not turned:
        return self._abort_or_summary("motion_unavailable")
    walked = await self._walk(self._route_steps, leg="outbound")
    if not walked:
        return self._abort_or_summary("motion_unavailable")
    _ = self.arrival_distance_within_tolerance(self._route_steps)
    self.arrival_signaled = True
    return None
# navigation.py:95-118
```

The robot faces its destination before it moves. There is no strafing anywhere in this path.

### No strafing — why it matters

The real Alpha Mini has 14 servos with no hip or ankle roll joints. It cannot walk sideways. I made the sim enforce this by having `SimWorld._movement_vector` raise `ValueError` for `LEFTWARD` or `RIGHTWARD` as movement directions. Those direction constants are rotation commands only, routed through `world.turn()` (waist yaw). Any nav implementation that accidentally issued a lateral move instruction would blow up in simulation rather than silently produce wrong coordinates.

The rotation path never touches lateral movement. `_turn` converts a target angle to a step count and issues rotation-direction commands:

```python
direction = LEFTWARD if int(degrees) > 0 else RIGHTWARD
result = await _maybe_await(self._move_robot(direction, total_steps))
# navigation.py:213-214
```

`LEFTWARD` and `RIGHTWARD` here mean "rotate left" and "rotate right" — they are waist-yaw commands, not lateral translation. The `_movement_vector` guard only fires when those same constants are passed to a forward-translation context, which this code never does.

### Discrete 15-degree rotation and why 15 specifically

Rotation is not continuous. Each turn step rotates the heading by exactly `degrees_per_turn_step`, which defaults to 15.0°. The step count formula is:

```python
def turn_steps(degrees: float, degrees_per_turn_step: float) -> int:
    return round(abs(float(degrees)) / float(degrees_per_turn_step))
# navigation.py:34-35
```

So a 90° turn becomes `round(90 / 15) = 6` steps, a 180° turn becomes 12 steps, and belt 3's -90° becomes 6 rightward steps before 100 forward steps.

The 15° value was chosen because the venue uses only 90° and 180° turns, and 15 divides both exactly. The alternative I considered was 12.5°/step. At 12.5°, a 90° turn rounds to 7 steps = 87.5°, leaving 2.5° of heading error. Over an out-and-back trip that accumulates to roughly 0.349 m of position error at the origin — past the 0.3 m return tolerance — and the happy path ABORTs. Other clean values in the real robot's 10-15°/step range that divide 90° exactly are 10.0° (9 steps) and 11.25° (8 steps). I picked 15° because it is the top of the documented range and produces the fewest turn steps for the layouts we have.

### Arrival check (node 15 / D5)

After walking, the module checks whether the distance actually covered matches what the route prescribed. The tolerance is the same 0.3 m used for origin return:

```python
def arrival_distance_within_tolerance(self, route_steps):
    expected_distance_m = int(route_steps) * float(self.config.step_distance_m)
    actual_distance_m = float(self.world.distance_travelled_m)
    distance_error = abs(actual_distance_m - expected_distance_m)
    if distance_error <= float(self.config.return_tolerance_m):
        self.world.record("navigation", "arrived_at_belt_within_tolerance")
        return True
    self.world.record("navigation", f"belt_arrival_drift_{distance_error:.2f}m")
    return False
# navigation.py:159-171
```

The sim is dead-reckoning, so in practice this error is near zero. The check exists so the logic path is correct when the real robot's physical stepping introduces drift.

### Mirrored return leg (nodes 17-21)

After arrival is signaled, the controller speaks the arrival announcement (node 16) and then calls `turn_to_origin()`. The return always turns 180°, regardless of which belt was the destination:

```python
async def turn_to_origin(self):
    turned = await self._turn(180)
    if not turned:
        return self._abort_or_summary("motion_unavailable")
    return None
# navigation.py:120-125
```

Then `move_return` walks the same step count as the outbound leg:

```python
async def move_return(self, ...):
    walked = await self._walk(self._route_steps, leg="return")
    if not walked:
        return self._abort_or_summary("motion_unavailable")
    if self.world.distance_to_origin() > float(self.config.return_tolerance_m):
        return self._abort_or_summary("return_tolerance_exceeded")
    ...
    self.return_complete_signaled = True
    if self._signal_return_complete is not None:
        self._signal_return_complete()
    return self._make_summary(state="idle", failure_reason=None)
# navigation.py:127-157
```

The origin tolerance check at node 20 requires `distance_to_origin() <= 0.3 m` and `abs(heading_error) <= 15°`. If the position is outside tolerance, it aborts with `return_tolerance_exceeded`. If the heading is outside tolerance but the position is fine, it applies a correction rounded to the nearest 90°. In the sim, the dead-reckoning origin return lands within floating-point precision of zero — belt 1 and 2 return within ~5.8e-16 m, belt 3 within ~6.9e-16 m.

The origin check is also exposed as a standalone method:

```python
def origin_within_tolerance(self, initial_heading_deg=None):
    return (
        self.world.distance_to_origin() <= float(self.config.return_tolerance_m)
        and abs(self._heading_delta_to(initial_heading_deg))
            <= float(self.config.return_tolerance_deg)
    )
# navigation.py:173-181
```

### Speech stays in the controller

The nav module emits no TTS at any point. `navigation.py` has no TTS symbols, no speech constants, no `_speak` calls. Arrival (node 16) is spoken by the controller after it reads `nav_module.arrival_signaled`:

```python
if nav_module.arrival_signaled:
    await self._speak(_ARRIVAL_REPLY.format(belt=self._pending_belt or ""))
# guidance_full_loop.py:303-304
```

Return (node 21) is spoken after `return_complete_signaled` is set:

```python
await self._speak(_RETURNED_REPLY)
# guidance_full_loop.py:327
```

The nav module signals by setting a boolean and calling the injected `signal_return_complete` callback. The controller decides when and how to turn those signals into speech. This kept speech policy fully in the controller, where it has access to the full state machine and can interleave belt announcements and error replies without the nav module knowing about them.

### Obstacle checks as a controller hook (nodes 14 and 19)

Obstacle detection is not inside the nav module. The controller injects a `handle_obstacle` callback, and the nav module calls it between movement steps. The IR sensor policy, pause duration, steer-vs-abort decision, and battery-state awareness all live in the controller's `_handle_obstacle_if_needed`. The nav module just calls the hook and treats a falsey return as a reason to stop walking:

```python
if self._handle_obstacle is not None:
    clear = await _maybe_await(self._handle_obstacle(leg))
    if not bool(clear):
        return False
# navigation.py:225-228
```

This means the IR sensor range (500 mm), obstacle timeout behavior, and obstacle_response policy are all controller decisions that the nav module does not need to know about.

### The dependency-injection seam

The constructor accepts every side-effect capability as an optional keyword argument. In production the controller builds the module with its own primitives:

```python
NavModule(
    world=self.world,
    config=self.config,
    move_robot=self._move_robot,
    turn_degrees=self._turn_degrees,
    walk_route_steps=self._walk_route_steps,
    handle_obstacle=self._handle_obstacle_if_needed,
    abort_guidance=self._nav_abort_guidance,
    make_summary=self._nav_make_summary,
    signal_return_complete=self._signal_return_complete,
    trace_pose=self._trace_pose,
)
# guidance_full_loop.py:541-552
```

In tests, each callback is replaced with an inline mock. Because `navigation.py` imports nothing from the controller, the nav module loads cleanly in a test process without any controller imports in scope.

### Testing

The full simulation suite passed 159 tests plus 12 subtests at git HEAD 4eda7a1. All three belt routes were verified with fresh pose traces: each belt returns to within floating-point precision of the origin (0,0) at heading 0°. The belt-3 no-strafe check confirmed that heading steps from 0° through 345°, 330°, ..., 270° with position held at (0,0) throughout the turn, and forward translation only beginning once heading reached 270° (-90° equivalent). These are logic-correctness checks in simulation, not physical accuracy measurements on a walking robot.

---

## Point-Form Version (for expanding into own-words prose)

### Architecture
- One file: `sim/controller/navigation.py`. No controller imports, no TTS.
- Dependency injection: every side-effect (move, turn, walk, obstacle, abort, summary, signal, trace) passed as optional keyword callbacks at construction.
- Standalone: loads and tests without any controller in scope.

### Scope
- Owns nodes 11-21 of the control diagram.
- Controller owns everything before node 11: ASR, confirm, schedule lookup, route resolution.
- Nav owns everything from the handoff call through origin return signal.

### Node-11 handoff
- Three-arg call: `nav.start_guidance(route, belt_id, direction)`.
- `_Route` dataclass carries only `turn_deg` and `distance_m`. Belt name and direction label are separate args.
- Handoff at `guidance_full_loop.py:283` calls `_navigation_handoff` at `:331-333`.
- `start_guidance` stores all three, computes step count, resets `arrival_signaled` and `return_complete_signaled`.

### Belt layout (from `sim/layout.json`)
- Belt 1: front, 4.0 m, 0° turn, 80 steps.
- Belt 2: back, 4.0 m, 180° turn, 80 steps.
- Belt 3: right, 5.0 m, -90° turn, 100 steps.
- Step count = `round(distance_m / 0.05)`.

### Turn-then-walk sequence
- `move_outbound`: turn first, then walk. No exceptions.
- `_turn` converts degrees to step count, issues rotation-direction command (`LEFTWARD` = rotate left, `RIGHTWARD` = rotate right).
- `_walk` issues forward steps one at a time through the injected `walk_route_steps` callback.

### No strafing
- Real Alpha Mini: 14 servos, no hip/ankle roll. Cannot walk sideways.
- `SimWorld._movement_vector` raises `ValueError` for `LEFTWARD`/`RIGHTWARD` in a translation context.
- Nav never issues lateral translation. `LEFTWARD`/`RIGHTWARD` in nav code mean rotation only.

### Discrete 15° rotation
- `degrees_per_turn_step = 15.0` (top of real robot's 10-15°/step range).
- Formula: `round(abs(deg) / 15)` steps. 90° = 6 steps, 180° = 12 steps, -90° = 6 rightward steps.
- Why not 12.5°: `round(90 / 12.5) = 7` steps = 87.5°. Position error at origin = 0.349 m. Exceeds 0.3 m tolerance. Happy path ABORTs.
- 15° divides 90° and 180° exactly. Origin return passes.

### Arrival tolerance check (node 15 / D5)
- `arrival_distance_within_tolerance(route_steps)`: compare `route_steps * 0.05` against `world.distance_travelled_m`.
- Tolerance: 0.3 m (same as return tolerance).
- Records event to world log either way.
- Sets `arrival_signaled = True` after walk completes, regardless of drift value.

### Mirrored return (nodes 17-21)
- `turn_to_origin()`: always turns 180°, no belt-specific logic.
- `move_return()`: walks same step count as outbound leg.
- Origin check: `distance_to_origin() <= 0.3 m` AND `abs(heading_error) <= 15°`.
- Outside position tolerance: abort `return_tolerance_exceeded`.
- Outside heading tolerance only: apply correction `int(round(heading_error / 90)) * 90` degrees.
- Sets `return_complete_signaled = True` and calls `signal_return_complete()` callback on success.
- Sim results: belt 1 and 2 return within ~5.8e-16 m, belt 3 within ~6.9e-16 m (dead-reckoning, floating-point precision).

### Speech: controller-owned throughout
- Nav emits zero TTS. No speech constants in `navigation.py`.
- Arrival announcement at node 16: controller reads `nav_module.arrival_signaled`, speaks `_ARRIVAL_REPLY` (`guidance_full_loop.py:303-304`).
- Return announcement at node 21: controller reads `return_complete_signaled`, speaks `_RETURNED_REPLY` (`guidance_full_loop.py:327`).
- Design reason: controller owns speech so it can interleave belt announcements, error replies, and return prompts without nav knowing about them.

### Obstacle hook (nodes 14 and 19)
- Not in nav. Controller injects `handle_obstacle` callback.
- Nav calls callback between steps and stops walking on falsey return (`navigation.py:225-228`).
- IR policy (500 mm range, pause/steer/abort) stays entirely in controller.

### Testing
- Full suite: 159 passed + 12 subtests at git HEAD 4eda7a1.
- All three belts verified with pose traces: origin return within floating-point precision.
- Belt-3 no-strafe check: heading stepped 0→345→...→270, position stayed (0,0) through full turn, forward translation only after heading reached 270°.
- Logic-correctness validation in simulation; not physical accuracy measurement on a walking robot.

---

## Related

- [[CW#3 Group Progress Report 3]] — the report this contribution feeds
- [[CW3 Navigation Simulation]] — wiki page on the full simulated navigation flow
- [[alpha-mini-simulation Repository]] — simulation codebase containing navigation.py and guidance_full_loop.py
- [[Full-Loop Motion Simulation]] — wiki page on the complete guidance loop (nodes 11-21)
