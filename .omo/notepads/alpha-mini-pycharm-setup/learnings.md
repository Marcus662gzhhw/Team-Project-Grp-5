# Learnings

## 2026-06-15
- Active plan: `alpha-mini-pycharm-setup`.
- Setup target: UBTech Alpha Mini Python SDK in PyCharm on macOS.
- Official docs URL: `https://docs.ubtrobot.com/alphamini/python-sdk/`.
- Baseline network snapshot: Wi-Fi is `Wireless@PSB` on `en0` with IP `10.107.161.32`.
- VPN baseline: `ProtonVPN` is configured but disconnected; proxy settings are empty.
- Firewall baseline: macOS firewall is enabled; no temporary weakening was applied.
- If discovery fails after same-LAN validation, check macOS Local Network permission for Python/PyCharm.
- Task 7: PyCharm is aligned with the project-local `.venv` interpreter; `./.venv/bin/python` resolves to `/Users/marcus/Desktop/team project/.venv/bin/python` and reports Python `3.9.0`.
- Task 7: Python 3.8 fallback was not required because the existing project venv is usable for the interpreter check.
- Copied the official connection demo to `alpha_mini_connection_check.py` for safe editing; the source `mini_demo/test/test_connect.py` stayed untouched.
- Task 8: `alphamini` is installed in the project venv as `1.2.0` at `/Users/marcus/Desktop/team project/.venv/lib/python3.9/site-packages`.
- Task 8: `./.venv/bin/python -c "import mini.mini_sdk as MiniSdk; print('OK')"` succeeded and printed `OK`.
- Robot type `MINI` and serial suffix `181` were provided by the user; firmware/software version still needs confirmation.
- 2026-06-26: AlphaMini SDK transport is LAN/Wi-Fi based, not USB-C based. Official docs say to keep the robot and PC on the same local network and use `get_device_by_name()` / `get_device_list()` with `WiFiDevice`; the installed package connects with `websocket.connect(device.address)` and only exposes `switch_adb()` as a separate robot-side tool, not a device transport path.
- Discovery confirmed an EDU-class robot on the LAN: `Edu_EAA007UBT30000181` at `192.168.0.40:50363`, firmware `Edu-V1.4.4.888`.
- The user-provided `MINI`/`181` guess was not the final match; the SDK requires the longer tail `30000181` and `RobotType.EDU` for this device.
- PyCharm run configuration `Alpha Mini Connection Check` now targets `alpha_mini_connection_check.py` with the project root as working directory.
- Discovery troubleshooting result: `RobotType.MINI`/`181` was a wrong assumption; the real target is `Edu_EAA007UBT30000181` with suffix `30000181`, and once the robot joined the same Wi-Fi network, discovery/connect/programming mode/shutdown succeeded.

## 2026-06-26
- Transport check: the installed `mini` SDK uses LAN discovery plus websocket transport, not USB-C/direct transport. `mini/mini_sdk.py` exposes `get_device_by_name()`, `get_device_list()`, and `connect()` for `WiFiDevice` objects, and `mini/channels/websocket_client.py` connects with `websockets.connect('ws://<ip>:<port>')`.
- Discovery path: `mini/dns/dns_browser.py` scans Zeroconf service types like `*_mini_channel_server._tcp.local.` and builds `WiFiDevice` entries from IP/port data, so the connection path is network-based.
- ADB note: `mini/pkg_tool.py` includes `switch_adb()` / `upload_script()` helpers, but they still resolve a `WiFiDevice` and send messages over the websocket path; they are not a separate USB transport.
- Official docs agree: `guide.html` says the robot and PC must be on the same LAN, and `qa.html` repeats that demo discovery requires the robot Wi‑Fi and PC to be on the same local network.

## F1 Plan Compliance Audit (2026-06-26)
- VERDICT: APPROVE. Must Have [5/5] | Must NOT Have [5/5] | Evidence [7/7].
- Independently verified (not trusting evidence text alone): `git -C mini_demo status --short` is clean and `git -C mini_demo diff HEAD --stat` is empty, so no original `mini_demo/` files were modified.
- Run config verified in `.idea/workspace.xml` line 131/147: configuration `Alpha Mini Connection Check` with `SCRIPT_NAME=$PROJECT_DIR$/alpha_mini_connection_check.py`, `IS_MODULE_SDK=true`.
- Copied script `alpha_mini_connection_check.py` carries `RobotType.EDU` (line 82), suffix `30000181` (line 20), `set_log_level(logging.DEBUG)` (line 80); no `00879` placeholder remains.
- No packaging artifacts at root (no `setup.py`, `*.whl`, `dist/`, `build/`, `*.egg-info`); no packaging/deploy guardrail violation.
- Note: log level is `DEBUG` (Task 10 allows DEBUG for troubleshooting; acceptable given discovery initially failed on the MINI/181 guess before resolving EDU/30000181).
