# Issues

## 2026-06-26 — flight_data.py (task-1)

- No issues encountered. All 24 tests passed on first run; smoke test confirmed hot-reload without process restart.

## 2026-06-26 — nanosecond mtime fix (task-1 patch)

- `test_no_reload_without_mtime_change` failed after the initial float→ns migration because APFS truncates arbitrary nanosecond values to microsecond resolution, making the `os.utime` round-trip inexact. Resolved by pinning the test fixture to a microsecond-aligned constant before constructing `FlightSchedule`, then restoring to the post-pin snapshot value. All 24 tests pass after the fix.

## 2026-06-26 — speech_logic.py (task-2)

- **Compound digit words not supported**: "twenty-three" or "twelve" are not in `_DIGIT_WORDS`. Flight codes in practice use single digits (e.g. "TR123"), so this is acceptable for now. If multi-digit spoken numbers appear in real ASR output, the normaliser will need extending.
- **No handling of homophones or ASR substitution errors**: ASR may transcribe "TR" as "tea are" or similar. That is a data-collection problem requiring real robot testing to characterise; it cannot be addressed in pure offline logic without empirical samples.
- **`classify_confirmation` vocabulary is minimal (yes/no only)**: The task spec calls for exactly these two words. If the team later needs "correct"/"wrong"/"nope" etc., the `_AFFIRMATIVE`/`_NEGATIVE` frozensets are trivially extended.

## 2026-06-26 — guidance_robot.py (task-3)

- **SDK not available in test environment**: The Alpha Mini SDK (`mini` package) is not importable in the test venv. All tests and the smoke harness run without it; the `_SDK_AVAILABLE` guard ensures `guidance_robot` imports cleanly. Live robot smoke testing requires a real robot on the same network.
- **`asyncio.create_task()` in `_make_tts_speaker()` requires a running loop**: In production this is fine (the loop is running). In tests, `_make_tts_speaker()` is not called — tests inject a plain `list.append` as the `speak` callable, so there is no risk of calling `create_task` outside a loop.
- **`run_forever()` inside `_async_run` is not awaitable**: The production entry point calls `run_forever()` synchronously inside a coroutine. This means `_async_run` never returns normally during live operation; it only exits via `KeyboardInterrupt` or `SystemExit`. This is intentional and matches the demo pattern, but means `_async_run` cannot be awaited in a test without patching the `run_forever` call.
- **No timeout on confirmation window**: If the user says "hey mini BA115" and then says nothing, the runner stays in `AWAITING_CONFIRMATION` indefinitely. A timeout/expiry is not part of the current task spec; it should be added in a future iteration for robustness.
