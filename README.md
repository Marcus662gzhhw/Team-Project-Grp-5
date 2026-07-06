# Alpha Mini Airport Guidance Robot — Handoff / Status

Last updated during live robot testing. This file is the resume point.

## What this project is
A PC-side Python app that drives an Alpha Mini robot (EDU, serial suffix `30000181`)
over Wi-Fi to guide airport passengers: a passenger says a flight code and the robot
announces the baggage belt and its direction. Continuous loop — it handles one flight,
then returns to listening for the next.

The SDK is a WebSocket **client** — code runs on the PC, nothing is uploaded to the
robot. So `flights.json` can be edited live and the robot picks it up without a
restart (hot reload).

## Architecture
| File | Role |
| --- | --- |
| `flight_data.py` | `FlightSchedule`: loads/validates `flights.json`, hot-reload on mtime change, last-good fallback on bad edits. Lookups return belt letter + direction. |
| `speech_logic.py` | Pure parsing: wake-word detection, flight-code extraction (with-wake and bare), ASR-tolerant. No SDK imports. |
| `guidance_robot.py` | Async runner: wires `ObserveSpeechRecognise` + `StartPlayTTS` into the IDLE → AWAITING_CODE cycle, with echo/native-prompt suppression, exit-back recovery, and auto-reconnect. |
| `main.py` | Launcher (PyCharm run target). |
| `flights.json` | Editable schedule. **Schema below.** |
| `alpha_mini_connection_check.py` | Known-good discover/connect smoke script. |
| `tests/` | stdlib `unittest` (NO pytest). 98 tests, all passing. |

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

## Interaction cycle (no yes/no confirmation)
```
IDLE
  "hello"                 -> ask "Which flight are you looking for?" (AWAITING_CODE)
  "hello BA115" (one shot) -> announce belt, back to IDLE
AWAITING_CODE
  flight code   -> announce belt + direction, back to IDLE
  "hello" again -> re-ask
  too many non-code utterances -> give up, back to IDLE ("Let's start over...")
```
Announcement: `"Flight {code} is at belt {belt}, to my {direction}. Let's go."`
e.g. *"Flight SQ318 is at belt C, to my right. Let's go."*

The confirmation step was dropped because every extra spoken turn is another chance
for the noisy ASR to fail; wake -> code -> announce is more reliable.

---

## LIVE TEST FINDINGS (real robot)

### Confirmed working
- `hello` -> "Which flight?" -> flight code -> "belt X, to my <direction>" -> cycles back to IDLE.
- **User-confirmed: the robot hears, confirms, and matches ALL flight codes
  (BA115/EK120/SQ318) to the correct belt + direction, handling them in sequence.**

### Hardware learnings baked into the code
1. **Programming mode kills speech recognition.** The robot must stay OUT of program
   mode for `ObserveSpeechRecognise` to fire. `_connect_robot()` does NOT call
   `enter_program()` by default. Override with env `ALPHA_MINI_ENTER_PROGRAM=1`.
2. **Wake word is "hello", not "hey mini".** The robot's built-in assistant owns
   "hey mini" (it emits "I didn't hear you / please louder" and hijacks the mic).
   "hello" avoids that collision. Variants matched: `hello`, `hallo`, `hullo`.
3. **Real STT is messy.** ASR appends punctuation ("ba115.", "Hello.") and often
   splits "hello EK120" into two events ("Hello." then "EK 120."). `speech_logic.py`
   tolerates this: punctuation stripped, wake variants, and a bare-code path
   (`extract_bare_flight_code`) for the split case.
4. **The robot echoes its own TTS + native prompts into the mic.** The runner
   suppresses its own recent TTS and native-assistant prompts ("I didn't hear",
   "louder") so the loop only reacts to the passenger.

### Connection drops — MITIGATED
The robot sometimes cleanly closes the websocket (`ConnectionClosedOK`). Status:
- **Main cause was a competing session:** the Alpha Mini phone app connected to the
  robot at the same time. Only ONE controller may hold the robot (PC OR phone).
  With the phone disconnected, sessions lasted minutes (a ~471s session observed)
  instead of ~10s.
- **Mitigation in code:** the runner **auto-reconnects** (see `run()`) — on a drop it
  waits 3s and reconnects instead of crashing; a healthy session resets the
  fast-failure counter; it gives up only after repeated immediate drops.
- Occasional short drops can still occur, but they auto-recover, so end-to-end
  flight guidance works. Not treated as a blocker.
- A keepalive (periodic sensor read) was tried and did NOT help, so it was removed.
- `cmd=4, cmd no handlers` in the log is just an unmatched TTS response, harmless.

### Debug aid
`ALPHA_MINI_DEBUG_ASR=1` prints every raw transcription: `[ASR] heard='...' state=...`.

---

## HOW TO RUN (live)
Robot powered on, on the same LAN as the PC.
```bash
cd "team project"
ALPHA_MINI_DEBUG_ASR=1 ./.venv/bin/python -u main.py
```
Wait for "Guidance runner started. Say 'hello' to begin." then speak:
`hello` → (robot asks) → `<flight code>` → (robot announces belt + direction).

### Live test matrix
- [x] SQ318 → "belt C, to my right" (verified live)
- [x] Cycle exits back and accepts the next `hello` (verified live)
- [ ] EK120 → "belt B, to my left" (blocked by ~10s connection drops)
- [ ] BA115 → "belt A, to my front"
- [ ] Belt D hot-swap: say QR845 (not found) → add `"QR845": "D"` to `flights.json`
      while running → say QR845 again → "belt D, to my back" (proves live hot reload)

## Verify offline anytime
```bash
./.venv/bin/python -m unittest discover -s tests -p "test_*.py"   # expect: 98 OK
./.venv/bin/python alpha_mini_connection_check.py                 # expect: connect success
```

## Scope guardrails (do NOT cross without asking)
- No robot motion / walking / belt navigation — speech + announcement only.
- No new third-party dependencies; stdlib `unittest` only.
- Belt D stays unassigned until the hot-swap test.
