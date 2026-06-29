# Alpha Mini Airport Guidance Robot — Handoff / Status

Last updated during a live robot test session. This file is the resume point.

## What this project is
A PC-side Python app that drives an Alpha Mini robot (EDU, serial suffix `30000181`)
over Wi-Fi to guide airport passengers: passenger says a flight code, the robot
confirms it, then announces the baggage belt and its direction.

The SDK is a WebSocket **client** — code runs on the PC, nothing is uploaded to the
robot. So `flights.json` can be edited live and the robot picks it up without a
restart (hot reload).

## Architecture
| File | Role |
| --- | --- |
| `flight_data.py` | `FlightSchedule`: loads/validates `flights.json`, hot-reload on mtime change, last-good fallback on bad edits. Lookups return belt letter + direction. |
| `speech_logic.py` | Pure parsing: wake-phrase detection, flight-code extraction, yes/no classification. ASR-tolerant (see below). No SDK imports. |
| `guidance_robot.py` | Async runner: wires `ObserveSpeechRecognise` + `StartPlayTTS` into an IDLE → AWAITING_CONFIRMATION state machine. |
| `main.py` | Launcher (PyCharm run target). |
| `flights.json` | Editable schedule. **Schema below.** |
| `alpha_mini_connection_check.py` | Known-good discover/connect smoke script. |
| `tests/` | stdlib `unittest` (NO pytest). 117 tests, all passing. |

## flights.json schema (letter belts + directions)
```json
{
  "belts":   { "A": "front", "B": "left", "C": "right", "D": "back" },
  "flights": { "BA115": "A", "EK120": "B", "SQ318": "C" }
}
```
- 4 belts = 4 directions around the robot: A=front, B=left, C=right, **D=back**.
- Only 3 active at a time. **Belt D (back) is intentionally UNASSIGNED** — reserved
  for demonstrating the hot-swap feature live.
- `flight_data.py` validates: exactly `belts`+`flights` keys, direction must be one
  of front/back/left/right, every flight must point at a defined belt.

## Robot announcement
On "yes" the robot says:
`"Flight {code} is at belt {belt}, to my {direction}. Let's go."`
e.g. *"Flight BA115 is at belt A, to my front. Let's go."*

---

## LIVE TEST STATUS (important findings from the robot)

### CONFIRMED WORKING end-to-end on the real robot
```
[ASR] heard='Hey, Minnie ba115.'  → [TTS] Did you say flight BA115?
[ASR] heard='Yes.'                → [TTS] Flight BA115 is at belt A, to my front. Let's go.
```
BA115 → belt A (front) was verified live: discover → connect → wake → confirm →
belt+direction TTS.

### Two hardware learnings baked into the code
1. **Programming mode kills speech recognition.** The robot must stay OUT of
   programming mode for `ObserveSpeechRecognise` to fire. `_connect_robot()` no
   longer calls `enter_program()` by default.
   - Override: set env `ALPHA_MINI_ENTER_PROGRAM=1` to re-enable program mode.
2. **Real STT is messy.** The robot transcribes "hey mini" as **"hey minnie"** and
   appends punctuation ("ba115.", "Yes.", "No,"). `speech_logic.py` was hardened to
   tolerate this:
   - Wake variants: `hey mini`, `hey minnie`, `hi mini`, `hi minnie`.
   - Punctuation stripped + whitespace collapsed before matching.
   - `classify_confirmation` strips punctuation so "Yes." / "No," classify correctly.
   - 14 regression tests added in `tests/test_speech_logic.py::TestRealAsrTolerance`.

### Debug aid
Set env `ALPHA_MINI_DEBUG_ASR=1` to print every raw transcription:
`[ASR] heard='...' state=...` — invaluable for diagnosing recognition issues.

---

## HOW TO RUN THE LIVE TEST (resume here)
Robot powered on, on the same LAN as the PC.

```bash
cd "team project"
# default = out of programming mode (speech active), with raw ASR echo:
ALPHA_MINI_DEBUG_ASR=1 ./.venv/bin/python -u main.py
```
Wait for "Guidance runner started." then speak.

### Test matrix — REMAINING (needs a human at the robot)
- [x] BA115 → "belt A, to my front"  (DONE, verified live)
- [ ] EK120 → "belt B, to my left"
- [ ] SQ318 → "belt C, to my right"
- [ ] **Belt D hot-swap demo** (the headline feature):
  1. Before: say "hey mini QR845" → "yes" → robot says *not in today's schedule*
     (QR845 is unassigned).
  2. While the runner is STILL RUNNING, edit `flights.json` and add `"QR845": "D"`
     to the `flights` block (D already defined as "back").
  3. After: say "hey mini QR845" → "yes" → robot says *belt D, to my back* — proving
     live hot reload with no restart.
  - Decision still open: for "only 3 active at a time", either ADD QR845→D (4 active
    briefly) or REASSIGN an existing flight to D. Default chosen for demo: ADD.

## Verify offline anytime
```bash
./.venv/bin/python -m unittest discover -s tests -p "test_*.py"   # expect: 117 OK
./.venv/bin/python alpha_mini_connection_check.py                 # expect: connect success
```

## Branches / PRs
- `belt-direction-mapping` — letter-belt schema + ASR-tolerance fixes (PR #2).
- This handoff is being merged to `main` so the team has the latest.

## Scope guardrails (do NOT cross without asking)
- No robot motion / walking / belt navigation — speech + announcement only.
- No new third-party dependencies; stdlib `unittest` only.
- Belt D stays unassigned until the hot-swap test.
