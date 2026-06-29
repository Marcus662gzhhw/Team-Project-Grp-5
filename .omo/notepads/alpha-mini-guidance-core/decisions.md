# Decisions

## 2026-06-26 — flight_data.py (task-1)

- **Flat JSON object** (`{"BA115": 5}`) chosen over a list or nested structure — simplest schema, easy to hand-edit, trivially validated.
- **`lookup()` returns `Optional[int]`** rather than raising — callers (robot speech loop) should never crash on a bad code; they get `None` and can speak a "not found" response.
- **Normalization at both ingest and query time** — keys stored in the in-memory dict are already normalized, so `lookup()` only needs to normalize the query string once.
- **`_DIGIT_WORDS` regex compiled at module load** — avoids recompiling on every `normalize_code()` call; regex is module-level and immutable.
- **No external dependencies** — `json`, `os`, `re`, `logging` from stdlib only; keeps the module deployable without any pip install step.

## 2026-06-26 — nanosecond mtime fix (task-1 patch)

- **`st_mtime_ns` over `getmtime()`** — integer nanoseconds give exact equality on every filesystem; float seconds are unreliable on APFS due to truncation at the microsecond boundary.
- **`_APFS_SAFE_NS` constant in tests** — a hardcoded microsecond-aligned epoch value used to pin file mtimes in setUp. Avoids dependence on wall-clock time and makes the no-reload test deterministic on any macOS filesystem.

## 2026-06-26 — speech_logic.py (task-2)

- **Wake phrase matching via `in` substring search, not `startswith`**: ASR often prepends filler words ("um", "uh"); substring search handles that without special-casing.
- **`extract_flight_code` joins all tokens after the wake phrase**: Rather than returning only the first token, all trailing tokens are normalised and joined. This produces a stable code from "tr 123" just as from "TR123". The runner can do exact matching against the normalised string.
- **`classify_confirmation` is strict (exact word match only)**: "yes please" → None. This avoids false positives from compound utterances; the caller can decide whether to retry or prompt again.
- **Stdlib only, no third-party dependencies**: Keeps the module portable to any Python 3.9+ environment including the robot's onboard runtime, with no install step required.
- **`normalize_flight_code` exposed as a separate public function**: The runner may receive a code from a source other than the wake-phrase flow (e.g. a displayed code re-spoken); a standalone normaliser lets it produce a canonical form without re-triggering the full extraction pipeline.

## 2026-06-26 — guidance_robot.py (task-3)

- **State machine as a `@dataclass` (`_RunnerState`)**: Two states (`IDLE`, `AWAITING_CONFIRMATION`) held in a dataclass rather than ad hoc module globals. Each test constructs a fresh instance; no cross-test bleed. Methods `reset()` and `await_confirmation()` keep transitions explicit and named.
- **`build_speech_handler()` factory pattern**: Returns a closure capturing `runner_state`, `schedule`, and `speak`. Keeps the sync SDK callback thin and makes the entire dialog logic testable without the SDK. The handler accepts `Any` to work with both real `SpeechRecogniseResponse` objects (`.text` attribute) and plain strings (test convenience).
- **`try/except ImportError` for SDK, no `None` fallbacks**: Setting SDK names to `None` when unavailable causes the type checker to report errors on every use site. The correct pattern is to omit the fallback entirely, guard with `_SDK_AVAILABLE`, and annotate each SDK call with `# type: ignore[name-defined]`.
- **Live `FlightSchedule.lookup()` on every confirmation, not on wake**: The runner does not cache the belt number at wake-phrase time. It calls `schedule.lookup(code)` only when `yes` is confirmed, so a code removed or updated between wake and confirm is correctly reflected without restart.
- **`asyncio.create_task()` in `_make_tts_speaker()`**: The sync callback registered with `set_handler()` must not block. TTS is fire-and-forget via `create_task`; the callback returns immediately.
- **`run_forever()` called directly, not via `run_in_executor`**: Wrapping `run_forever()` inside `run_in_executor` inside an already-running event loop causes a RuntimeError. The production `_async_run` calls `asyncio.get_event_loop().run_forever()` directly, matching the demo pattern exactly.
- **Connection reused from `alpha_mini_connection_check.py`**: Serial suffix `"30000181"`, `RobotType.EDU`, sequence `get_device_by_name` -> `connect` -> `enter_program` with a 6-second sleep for the TTS announcement.
- **Lowercase `callable` forbidden in type annotations**: Must use `Callable[[str], None]` from `typing`; lowercase `callable` is a built-in function and not a valid generic type expression.
