# Issues

## 2026-06-15
- Robot type and serial suffix are setup-time inputs that must be captured before discovery.
- Python version compatibility may require fallback to Python 3.8 if the existing venv fails import/runtime checks.
- Same-network verification is blocked until the robot's expected SSID/LAN is known; baseline only confirms the Mac is on `Wireless@PSB`.
- Firmware/software version remains unverified; discovery prep can continue with the provided `MINI` / `181` values, but firmware confirmation is still desirable.
- 2026-06-26: USB-C transport is not documented as a supported AlphaMini SDK connection path. Official docs require same-LAN discovery and the installed `alphamini` package connects through `WiFiDevice` + WebSocket; `switch_adb()` exists only as a separate robot-side ADB toggle utility.
- The robot resolves as EDU-class hardware (`Edu_EAA007UBT30000181`) even though the user initially suggested `MINI`.
- No remaining hardware blocker: discovery, connect, programming mode, and shutdown all completed on the EDU device; remaining work is final review only.
- The only discovery blocker was an incorrect initial robot-type/suffix assumption (`MINI`/`181`); once corrected to `EDU`/`30000181`, the workflow succeeded.
