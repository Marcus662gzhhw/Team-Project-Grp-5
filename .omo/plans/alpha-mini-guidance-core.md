# alpha-mini-guidance-core - Work Plan

## TL;DR (For humans)
**What you'll get:** A small, live-updatable guidance core for the Alpha Mini that can hear a flight code, confirm it, and speak the right belt from an editable schedule.

**Why this approach:** The robot code runs on the computer, so the schedule can hot-reload safely while the robot stays connected; splitting the logic from the robot I/O makes the core easy to verify.

**What it will NOT do:** It will not move the robot, add new dependencies, or expand into the later belt-navigation phase.

**Effort:** Medium
**Risk:** Medium - speech recognition can mangle alphanumeric flight codes, so the matching rules and confirmation flow need to stay strict.
**Decisions to sanity-check:** JSON schedule file, exact wake phrase `hey mini`, exact `yes`/`no` confirmation, and using `main.py` as the launcher.

Your next move: execute the first implementation wave, then live-smoke the hot-reload flow on the robot.

---

> TL;DR (machine): medium effort, medium risk, flight-data hot reload + speech confirmation core + runnable launcher.

## Scope
### Must have
- A `flight_data.py` module that loads `flights.json`, caches the last-good schedule, and reloads when the file changes.
- A `speech_logic.py` module that finds `hey mini TR123`, normalizes the code, and parses `yes` / `no` responses.
- A `guidance_robot.py` runner that listens for speech, confirms the flight, and speaks the belt without blocking the event loop.
- A `main.py` launcher that starts the runner from PyCharm.
- Stdlib `unittest` coverage for the pure-logic modules and the runner seam.

### Must NOT have (guardrails, anti-slop, scope boundaries)
- No robot motion or belt-navigation behavior.
- No new dependencies such as `pytest`.
- No uploading code onto the robot.
- No persistent state other than the editable schedule file.
- No multi-robot abstractions or generic plugin systems.

## Verification strategy
> Zero human intervention - all verification is agent-executed.
- Test decision: tests-after + `unittest.IsolatedAsyncioTestCase` / `unittest.TestCase`
- Evidence: `.omo/evidence/task-1-flight-data.txt`, `.omo/evidence/task-2-speech-logic.txt`, `.omo/evidence/task-3-guidance-robot.txt`, `.omo/evidence/task-4-live-smoke.txt`
- Automated commands: `./.venv/bin/python -m unittest discover -s tests -p "test_*.py"`
- Manual smoke command: `./.venv/bin/python main.py`

## Execution strategy
### Parallel execution waves
> Target 5-8 todos per wave. Fewer than 3 (except the final) means you under-split.

Wave 1 (independent, parallel):
- Flight data store + hot reload.
- Speech parsing helpers.

Wave 2 (depends on Wave 1):
- Guidance runner wiring the two pure-logic modules into the Alpha Mini SDK callbacks.

Wave 3 (depends on Wave 2):
- Launcher update and live robot smoke test, including schedule edit while the robot keeps running.

### Dependency matrix
| Todo | Depends on | Blocks | Can parallelize with |
| --- | --- | --- | --- |
| 1 | none | 2, 3, 4 | 2 |
| 2 | none | 3, 4 | 1 |
| 3 | 1, 2 | 4 | none |
| 4 | 3 | final verification | none |

## Todos
> Implementation + Test = ONE todo. Never separate.
<!-- APPEND TASK BATCHES BELOW THIS LINE WITH edit/apply_patch - never rewrite the headers above. -->
- [x] 1. `flight_data.py` and `flights.json`: load the editable schedule, reload on mtime change, and keep the last-good mapping on parse failure - expect old codes to reject after an update
  What to do / Must NOT do: Create a small schedule store in the project root that reads `flights.json`, normalizes lookup keys, reloads only when the file changes, and never replaces live data with a bad parse. Do not add `pytest`, do not move into robot motion, and do not hide the schedule inside the robot runner.
  Parallelization: Wave 1 | Blocked by: none | Blocks: 3, 4
  References (executor has NO interview context - be exhaustive): `mini_demo/test/test_connect.py:39-76`, `mini_demo/test/demo_speech_recognize.py:11-67`, `.venv/lib/python3.9/site-packages/mini/mini_sdk.py:245-298`
  Acceptance criteria (agent-executable): `./.venv/bin/python -m unittest discover -s tests -p "test_flight_data.py"` passes; a lookup for `TR123` returns the expected belt; editing the file and re-running lookup returns the new belt without restarting the process; malformed JSON leaves the prior mapping intact.
  QA scenarios (name the exact tool + invocation): happy `Bash: ./.venv/bin/python -m unittest discover -s tests -p "test_flight_data.py"`; failure `Bash: ./.venv/bin/python -c "from flight_data import FlightSchedule; ..."` with malformed JSON fixture and expected last-good lookup preserved; Evidence `.omo/evidence/task-1-flight-data.txt`
  Commit: No | n/a (do not commit unless the user asks)

- [x] 2. `speech_logic.py`: parse the wake phrase, normalize flight codes, and classify `yes` / `no` replies - expect the runner to know when to confirm and when to idle
  What to do / Must NOT do: Implement pure text helpers that detect `hey mini`, extract the first flight code token, normalize spaces/case/spoken digits, and identify confirmation replies. Do not call the SDK from this module and do not make the matching fuzzy.
  Parallelization: Wave 1 | Blocked by: none | Blocks: 3, 4
  References (executor has NO interview context - be exhaustive): `mini_demo/test/demo_speech_recognize.py:17-67`, `.venv/lib/python3.9/site-packages/mini/apis/api_observe.py:20-71`, `.venv/lib/python3.9/site-packages/mini/apis/api_sound.py:34-72`
  Acceptance criteria (agent-executable): `./.venv/bin/python -m unittest discover -s tests -p "test_speech_logic.py"` passes; `hey mini TR123` normalizes to `TR123`; non-trigger text is ignored; `yes` and `no` are classified deterministically.
  QA scenarios (name the exact tool + invocation): happy `Bash: ./.venv/bin/python -m unittest discover -s tests -p "test_speech_logic.py"`; failure `Bash: ./.venv/bin/python -c "from speech_logic import extract_flight_code; ..."` with trigger-free text returning no match; Evidence `.omo/evidence/task-2-speech-logic.txt`
  Commit: No | n/a (do not commit unless the user asks)

- [x] 3. `guidance_robot.py`: wire `ObserveSpeechRecognise` and `StartPlayTTS` into a confirmation state machine - expect the robot to echo the flight, wait for `yes`, and then speak the belt
  What to do / Must NOT do: Build the async runner that keeps the event loop alive, creates TTS tasks from the speech handler, and asks for confirmation before speaking the belt. Do not add robot movement, do not block inside the handler, and do not read the schedule directly from the handler.
  Parallelization: Wave 2 | Blocked by: 1, 2 | Blocks: 4
  References (executor has NO interview context - be exhaustive): `mini_demo/test/demo_speech_recognize.py:11-67`, `mini_demo/test/test_connect.py:1-93`, `.venv/lib/python3.9/site-packages/mini/apis/api_observe.py:20-71`, `.venv/lib/python3.9/site-packages/mini/apis/api_sound.py:34-72`
  Acceptance criteria (agent-executable): `./.venv/bin/python -m unittest discover -s tests -p "test_guidance_robot.py"` passes with mocked SDK callbacks; a `hey mini TR123` event causes a confirmation TTS; a `yes` event causes a belt announcement; unknown flights produce the scheduled rejection phrase.
  QA scenarios (name the exact tool + invocation): happy `Bash: ./.venv/bin/python -m unittest discover -s tests -p "test_guidance_robot.py"`; failure `Bash: ./.venv/bin/python -c "from guidance_robot import ..."` with a mocked no-confirmation path staying in idle; Evidence `.omo/evidence/task-3-guidance-robot.txt`
  Commit: No | n/a (do not commit unless the user asks)

- [x] 4. `main.py`: replace the sample PyCharm script with the guidance launcher and prove a live schedule update while the robot stays connected - expect the old code to be rejected after the file edit and the new code to be accepted
  What to do / Must NOT do: Turn `main.py` into the runnable launcher, start the guidance runner, then run a live robot smoke test that edits `flights.json` mid-session and confirms the next recognition uses the new data. Do not add motion, do not change the robot connection model, and do not leave the robot listener running after the test.
  Parallelization: Wave 3 | Blocked by: 3 | Blocks: final verification
  References (executor has NO interview context - be exhaustive): `main.py:1-16`, `alpha_mini_connection_check.py:85-95`, `mini_demo/test/demo_speech_recognize.py:11-67`
  Acceptance criteria (agent-executable): `./.venv/bin/python main.py` starts the guidance loop; on the robot, `hey mini TR123` is echoed, `yes` speaks the belt, updating `flights.json` while the process keeps running changes the next belt response, and an old removed code is rejected.
  QA scenarios (name the exact tool + invocation): happy `Bash: ./.venv/bin/python main.py`; failure `Bash: edit flights.json while main.py keeps running, then repeat the old flight code and observe a rejection`; Evidence `.omo/evidence/task-4-live-smoke.txt`
  Commit: No | n/a (do not commit unless the user asks)

## Final verification wave
> Runs in parallel after ALL todos. ALL must APPROVE. Surface results and wait for the user's explicit okay before declaring complete.
- [x] F1. Plan compliance audit
- [x] F2. Code quality review
- [x] F3. Real manual QA
- [x] F4. Scope fidelity

## Commit strategy
No git commit in this session unless the user explicitly asks for one. Keep the working tree available for review and follow-up fixes.

## Success criteria
- `flight_data.py`, `speech_logic.py`, `guidance_robot.py`, `flights.json`, and `main.py` exist and match the plan.
- `./.venv/bin/python -m unittest discover -s tests -p "test_*.py"` passes.
- `./.venv/bin/python main.py` can run the robot guidance loop.
- A live smoke test proves the schedule can change while the robot keeps running.
- Final verification wave returns four approvals with no scope creep into motion/navigation.
