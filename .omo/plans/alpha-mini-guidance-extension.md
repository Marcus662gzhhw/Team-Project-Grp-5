# alpha-mini-guidance-extension - Work Plan

## TL;DR (For humans)
**What you'll get:** Proof that the finished guidance robot actually talks to the powered-on Alpha Mini over Wi-Fi, plus a clear written record that the flight-to-belt list uses numbered belts. This milestone lives on its own branch so the team can see exactly what was checked.

**Why this approach:** The speech/confirm/hot-reload code was already built and unit-tested in the previous milestone. The honest next step is not to rewrite it but to verify it against the real robot on the network and lock in the belt-numbering decision before anyone edits the flight list.

**What it will NOT do:** It will not move the robot, will not add belt navigation, and will not switch belts from numbers to letters.

**Effort:** Short
**Risk:** Low - no product-code rewrite; the schema decision is the only real fork.
**Decisions to sanity-check:** Belts stay as numbers (not letters A/B/C). The live speech test needs a human at the robot.

Your next move: confirm the numbered-belt decision and tell me when you're at the robot for the spoken test.

---

> TL;DR (machine): short effort, low risk; live-link verification + numeric-belt contract lock + branch/PR visibility. No product-code rewrite.

## Scope
### Must have
- A green regression baseline: `unittest` suite still passes on this branch.
- Proof the Alpha Mini SDK imports and the PC can discover + connect + release the powered-on robot over LAN.
- A recorded decision that `flights.json` belts are integers (the contract `flight_data.py` already enforces).
- This milestone committed to the `alpha-mini-guidance-extension` branch and pushed so it is visible on GitHub.

### Must NOT have (guardrails, anti-slop, scope boundaries)
- No robot motion, walking, turning, or belt-navigation behavior.
- No switch from numeric belts to letter belts unless the user explicitly approves the schema change.
- No new third-party dependencies; no `pytest`.
- No code upload to the robot; PC-side WebSocket model only.
- No rewrite of the already-verified guidance core modules.

## Verification strategy
> Zero human intervention for automated checks; the spoken test is the one human-in-the-loop step and is gated on the user being at the robot.
- Test decision: tests-after (stdlib `unittest`); reuse existing suite as regression gate.
- Automated commands: `./.venv/bin/python -m unittest discover -s tests -p "test_*.py"`
- Live link command: `./.venv/bin/python alpha_mini_connection_check.py`
- Evidence: `.omo/evidence/task-ext-1-regression.txt`, `.omo/evidence/task-ext-2-live-connect.txt`

## Execution strategy
### Parallel execution waves
Wave 1 (independent, parallel):
- Regression baseline (unit tests).
- SDK import + live discover/connect/release against the robot.

Wave 2 (depends on Wave 1):
- Record the numeric-belt contract decision and milestone evidence.

Wave 3 (depends on Wave 2):
- Commit + push the branch for GitHub visibility.
- Human-in-the-loop live speech/TTS run at the robot.

### Dependency matrix
| Todo | Depends on | Blocks | Can parallelize with |
| --- | --- | --- | --- |
| 1 | none | 3 | 2 |
| 2 | none | 3 | 1 |
| 3 | 1, 2 | 4, 5 | none |
| 4 | 3 | none | 5 |
| 5 | 3 | none | 4 |

## Todos
> Implementation + Test = ONE todo. Never separate.
<!-- APPEND TASK BATCHES BELOW THIS LINE WITH edit/apply_patch - never rewrite the headers above. -->
- [x] 1. Regression baseline: run the full unittest suite on this branch and confirm OK
  What to do / Must NOT do: Run the stdlib suite from the project root using the project `.venv`. Do not modify tests or product code. The malformed-JSON fallback tests intentionally log "Schedule reload failed"; that is expected output, not a failure.
  Parallelization: Wave 1 | Blocked by: none | Blocks: 3
  References: `tests/test_flight_data.py`, `tests/test_speech_logic.py`, `tests/test_guidance_robot.py`
  Acceptance criteria (agent-executable): `./.venv/bin/python -m unittest discover -s tests -p "test_*.py"` ends with `OK` and 100 tests.
  QA scenarios: happy `Bash: ./.venv/bin/python -m unittest discover -s tests -p "test_*.py"`; Evidence `.omo/evidence/task-ext-1-regression.txt`
  Commit: No | n/a

- [x] 2. Live link: confirm SDK import and discover/connect/release against the powered-on robot
  What to do / Must NOT do: Import `mini` from the venv, then run the known-good connection check (RobotType.EDU, suffix 30000181). Do not add motion; the script only connects, briefly enters program mode, and releases.
  Parallelization: Wave 1 | Blocked by: none | Blocks: 3
  References: `alpha_mini_connection_check.py:11-95`, `mini_demo/test/test_connect.py:39-89`
  Acceptance criteria (agent-executable): connection log shows the device found, `connect success`, and a clean close.
  QA scenarios: happy `Bash: ./.venv/bin/python alpha_mini_connection_check.py`; Evidence `.omo/evidence/task-ext-2-live-connect.txt`
  Commit: No | n/a

- [x] 3. Contract lock: record that belts are integers and `flights.json` is the editable schedule
  What to do / Must NOT do: Document the numeric-belt contract in the notepad/plan so a later edit does not introduce letter belts that `flight_data.py` rejects. Do not change `flight_data.py` validation.
  Parallelization: Wave 2 | Blocked by: 1, 2 | Blocks: 4, 5
  References: `flight_data.py:57-78`, `flights.json:1-7`
  Acceptance criteria: this plan records the integer-belt decision and the live-link evidence.
  Commit: No | n/a

- [ ] 4. GitHub visibility: commit milestone artifacts and push the `alpha-mini-guidance-extension` branch
  What to do / Must NOT do: Stage the plan/evidence artifacts and push the branch with upstream tracking so the team can see this milestone. Do not commit `.venv/`, caches, or `.DS_Store`. Do not push to `main`.
  Parallelization: Wave 3 | Blocked by: 3 | Blocks: none
  References: `.gitignore:1-5`
  Acceptance criteria: branch exists on `origin` and a PR/compare link is available.
  Commit: Yes | docs(guidance): record guidance-extension milestone (numeric-belt contract + live-link proof)

- [ ] 5. Live speech/TTS run: human-in-the-loop confirmation at the robot
  What to do / Must NOT do: With the user at the robot, run `main.py`, say "hey mini BA115", then "yes", and confirm the robot speaks belt 5; then edit `flights.json` mid-session and confirm the new belt is used and a removed code is rejected. Do not run this unattended; it needs a person to speak and listen.
  Parallelization: Wave 3 | Blocked by: 3 | Blocks: none
  References: `main.py:1-11`, `guidance_robot.py:280-316`, `mini_demo/test/demo_speech_recognize.py:11-67`
  Acceptance criteria: robot echoes the flight, waits for `yes`, speaks the belt; mid-session schedule edit changes the next answer.
  QA scenarios: happy `Bash: ./.venv/bin/python main.py` + spoken input; Evidence `.omo/evidence/task-ext-5-live-smoke.txt`
  Commit: No | n/a

## Final verification wave
> Runs in parallel after ALL todos. ALL must APPROVE.
- [ ] F1. Plan compliance audit
- [ ] F2. Code quality review
- [ ] F3. Real manual QA
- [ ] F4. Scope fidelity

## Commit strategy
Commit only milestone documentation/evidence on the `alpha-mini-guidance-extension` branch; push with upstream tracking. No product-code changes in this milestone. No commits to `main`.

## Success criteria
- `./.venv/bin/python -m unittest discover -s tests -p "test_*.py"` passes (100 tests, OK).
- Live discover/connect/release against the robot succeeds over LAN.
- The integer-belt contract is recorded so the schedule stays editable without breaking validation.
- The branch is pushed and visible on GitHub for the team.
- The live spoken test is completed with the user, or explicitly deferred.
