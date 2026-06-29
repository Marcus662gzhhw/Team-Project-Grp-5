# Problems

## 2026-06-26 — flight_data.py (task-1)

- No problems encountered. Implementation was straightforward; stdlib mtime + JSON approach matched all plan requirements without needing workarounds.

## 2026-06-26 — nanosecond mtime fix (task-1 patch)

- APFS nanosecond truncation caused `test_no_reload_without_mtime_change` to fail even after switching from float to `st_mtime_ns`. Three probe rounds were needed to understand the filesystem behavior before arriving at the microsecond-aligned constant approach. The fix is deterministic and does not depend on wall-clock timing.

## 2026-06-26 — speech_logic.py (task-2)

- No blocking problems encountered during this task. The module is pure stdlib, the venv Python is 3.9, and all 50 tests passed on the first run.

## 2026-06-26 — guidance_robot.py (task-3)

- **First write of guidance_robot.py had two type-annotation bugs**: `callable` (lowercase) used as a generic type expression in function signatures (should be `Callable` from `typing`), and SDK fallback names set to `None` causing the type checker to report errors on every use site. The `write` tool rejected the corrected version because the file already existed. The `edit` tool failed to match because the file content used Unicode arrow characters (`→`) in the docstring that did not match the ASCII arrows in the replacement string. Resolved by using a shell heredoc (`cat >`) to overwrite the file cleanly, bypassing both issues.
- **No other blocking problems**: All 25 tests passed on first run after the file was corrected; the smoke harness confirmed the three observable sequences without any further iteration.
