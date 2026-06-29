# Learnings

## 2026-06-26 — flight_data.py (task-1)

- mtime-based reload is reliable and cheap: `os.path.getmtime()` costs a single syscall and avoids unnecessary JSON parsing on every lookup.
- When a reload fails, updating `_mtime` to the bad file's mtime is important — without it the module would re-attempt the failing parse on every `lookup()` call, wasting cycles.
- Spoken digit normalisation (`"one one five"` → `"115"`) must run before whitespace collapse, so that digit-word boundaries are still word-separated when the regex fires.
- `tempfile.mkstemp` + explicit `os.utime` is the correct pattern for deterministic mtime-sensitive tests; relying on wall-clock differences causes flakiness on fast machines.
- stdlib `unittest` is fully capable of covering hot-reload scenarios without pytest; no extra dependencies are needed.

## 2026-06-26 — nanosecond mtime fix (task-1 patch)

- APFS stores mtime at microsecond resolution. `os.path.getmtime()` returns a float whose sub-microsecond digits are fabricated by the Python runtime, not the filesystem. Restoring that float via `os.utime(path, (t, t))` writes a value the FS immediately truncates to a different microsecond boundary, so the round-trip is never exact.
- `os.stat().st_mtime_ns` returns the integer nanoseconds the FS actually stores. Two consecutive reads of an unmodified file return the same integer.
- The correct test pattern for "no reload" on APFS: pin the file to a microsecond-aligned ns constant before constructing the schedule, snapshot `st_mtime_ns` after the `utime` call, then restore to that snapshot value. This guarantees the module's stored ns and the restored ns are identical integers.
- `os.utime(path, ns=(a, b))` (keyword `ns=`) is the stdlib API for nanosecond-precision utime; the positional tuple form only accepts float seconds.

## 2026-06-26 — speech_logic.py (task-2)

- ASR from `SpeechRecogniseResponse.text` returns free-form strings; token splitting on whitespace is the right first step before any matching.
- Digit-word normalisation ("one two three" → "123") is necessary because the Alpha Mini ASR renders spoken numbers as English words, not digits.
- Joining all tokens after the wake phrase (rather than taking only the first token) handles the common ASR split case ("tr 123" → "TR123").
- `frozenset` for affirmative/negative vocabularies is the correct choice: O(1) lookup, immutable, no hidden mutation risk.
- The `tests/` directory needed an `__init__.py` for `unittest discover` to find the module when invoked from the project root with `-s tests`.
- Python 3.9 (the venv interpreter) supports `dict[str, str]` and `list[str]` as built-in generics in type hints only at runtime with `from __future__ import annotations`; that import was added to speech_logic.py accordingly.

## 2026-06-26 — guidance_robot.py (task-3)

- SDK imports must be guarded with `try/except ImportError` and all SDK references annotated with `# type: ignore[name-defined]` so the module imports cleanly in test environments without the Alpha Mini SDK. Setting fallback names to `None` instead causes the type checker to emit errors on every use site; the correct pattern is to omit the fallback and let the guard flag `_SDK_AVAILABLE`.
- `callable` (lowercase) in string annotations is not a valid type expression in basedpyright; `Callable[[str], None]` from `typing` is required.
- The sync callback registered with `ObserveSpeechRecognise.set_handler()` must return immediately. Any awaitable work (TTS) must be launched with `asyncio.create_task()` inside the callback, not awaited directly.
- Passing `msg: Any` (not `msg: object`) to the handler avoids attribute-access type errors when reading `.text` on a SpeechRecogniseResponse-shaped object. Using `hasattr(msg, "text")` before access makes the handler accept both real SDK messages and plain strings used in tests.
- The event loop pattern from `demo_speech_recognize.py` is: `observe.start()` + `await asyncio.sleep(0)` to yield control, then `asyncio.get_event_loop().run_forever()` to keep alive. This must not be wrapped in `run_in_executor`; calling `run_forever()` inside an already-running loop raises a RuntimeError.
- Keeping all runner state in a `@dataclass` (`_RunnerState`) rather than module-level globals makes the handler fully testable: each test instantiates a fresh state object with no cross-test interference.
- `build_speech_handler()` returning a closure is the correct pattern for injecting `schedule` and `speak` into the sync callback without making them global. The closure captures the live `FlightSchedule` instance so hot-reload works automatically.
