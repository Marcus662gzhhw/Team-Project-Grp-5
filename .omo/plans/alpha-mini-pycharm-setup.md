# Alpha Mini PyCharm Setup Plan

## TL;DR

> **Quick Summary**: Set up this macOS/PyCharm project so it can run the UBTech Alpha Mini Python SDK, discover the robot on the local network, connect, enter programming mode, and shut down cleanly.
>
> **Deliverables**:
> - PyCharm uses the correct project interpreter/virtual environment.
> - `alphamini` is installed and importable from that interpreter.
> - The official `mini_demo` connection flow is copied, configured with the user's robot type and serial suffix, and runnable from PyCharm.
> - Robot discovery, connection, programming mode, and clean release are verified with captured evidence.
>
> **Estimated Effort**: Short
> **Parallel Execution**: YES - 3 setup waves plus final verification
> **Critical Path**: Task 1 → Task 10 → Task 11 → Task 12 → Task 13 → F1-F4

---

## Context

### Original Request
The user wants a plan to set up Alpha Mini on this computer using PyCharm and provided the official SDK site: `https://docs.ubtrobot.com/alphamini/python-sdk-en/`.

### Interview Summary
**Key Discussions**:
- The task is setup-focused, not custom robot application development.
- Current workspace appears to already be a PyCharm/Python project with `.idea/`, `.venv/`, `main.py`, and `mini_demo/`.
- Robot serial suffix and robot type are unknown; these are setup-time variables the plan must collect before running demos.

**Research Findings**:
- UBTech docs install the SDK with `pip install alphamini`, inspect it with `pip show alphamini`, and uninstall with `pip uninstall alphamini`.
- UBTech docs require the computer and Alpha Mini to be on the same LAN and recommend robot software version V1.4.0+ for overseas educational robots.
- UBTech docs point to `https://github.com/marklogg/mini_demo.git` and instruct switching to the `oversea_develop` branch for English comments.
- The SDK discovery flow needs the correct `RobotType` (`EDU`, `DEDU`, or `MINI`) and the robot serial suffix.
- The FAQ says discovery failures usually come from LAN mismatch, robot version/type mismatch, or firewall/network restrictions; SDK logs can be enabled with `MiniSdk.set_log_level(logging.DEBUG)`.

### Metis Review
**Identified Gaps** (addressed):
- Robot type and serial suffix are mandatory setup variables; added Task 1 to capture them before demo execution.
- Existing `.venv` may use an unsupported/undocumented Python version; added a branch to reuse only if import checks pass, otherwise recreate with Python 3.8.
- Demo files may contain hardcoded placeholder robot type and serial values; added copy-before-edit guardrail.
- macOS firewall can block robot discovery; added network/firewall baseline and troubleshooting tasks.
- Packaging/deployment and advanced demos are explicitly excluded from initial setup.

---

## Work Objectives

### Core Objective
Prepare this computer and PyCharm project to run the Alpha Mini Python SDK and verify a first safe connection to the robot.

### Concrete Deliverables
- Confirmed robot setup variables: robot type, firmware/version, serial suffix, and same-LAN connection.
- Confirmed PyCharm project interpreter and virtual environment.
- Installed/importable `alphamini` package.
- Copied and configured connection smoke-test script based on the official demo.
- Captured evidence for package import, robot discovery, connection, programming mode, and clean shutdown.

### Definition of Done
- [ ] `.venv/bin/pip show alphamini` prints `Name: alphamini` and the package location is inside this project environment.
- [ ] `.venv/bin/python -c "import mini.mini_sdk as MiniSdk; print('OK')"` prints `OK` without `ImportError`.
- [ ] The configured connection script discovers a `WiFiDevice` with a non-empty IP and port.
- [ ] The script connects, enters programming mode, exits programming mode, and releases SDK resources without exceptions.
- [ ] Evidence files exist under `.omo/evidence/` for every setup verification step.

### Must Have
- Use PyCharm with the project interpreter pointing at the same environment used for all terminal `pip` and `python` commands.
- Confirm robot type before running discovery: `EDU` for overseas educational, `DEDU` for China educational, `MINI` for China standard.
- Replace any demo serial suffix placeholder with the suffix printed on the user's Alpha Mini.
- Keep computer and robot on the same Wi-Fi/LAN before discovery.
- Copy demo code before editing; do not modify original `mini_demo` files directly.

### Must NOT Have (Guardrails)
- Do not build a custom robot application in this setup plan.
- Do not package/install code onto the robot using `setup.py`, `wheel`, `twine`, or SDK package tools.
- Do not run advanced face/speech/sensor/action demos until the connection smoke test passes.
- Do not assume `RobotType.EDU` or `RobotType.DEDU`; choose based on the physical robot.
- Do not install `alphamini` into system Python if PyCharm uses `.venv`.

---

## Verification Strategy (MANDATORY)

> **ZERO HUMAN INTERVENTION FOR VERIFICATION RECORDS** - Every verification step has a concrete command/output or captured evidence file. Physical setup actions such as powering on the robot and reading the serial suffix are explicitly pre-flight inputs.

### Test Decision
- **Infrastructure exists**: N/A for environment setup.
- **Automated tests**: None.
- **Framework**: None.
- **Reason**: The goal is local environment + hardware SDK verification, not application behavior.

### QA Policy
Every task includes agent-executable QA scenarios where possible. Hardware-dependent tasks capture command output, screenshots, or terminal logs to `.omo/evidence/task-{N}-{scenario-slug}.{ext}`.

- **Setup checks**: Use Bash commands against `.venv/bin/python` and `.venv/bin/pip`.
- **PyCharm checks**: Capture screenshots or exported interpreter/run-configuration details.
- **Robot checks**: Run the configured demo from terminal/PyCharm and capture output showing discovery, connection, programming mode, and release.

---

## Execution Strategy

### Parallel Execution Waves

```
Wave 1 (Start Immediately - independent pre-flight and inventory):
├── Task 1: Capture robot identity and network pre-flight [quick]
├── Task 2: Confirm PyCharm installation and project open state [quick]
├── Task 3: Inventory Python interpreter and virtual environment [quick]
├── Task 4: Verify mini_demo repository and branch [quick]
├── Task 5: Baseline macOS network/firewall readiness [quick]
└── Task 6: Prepare evidence/log capture folders [quick]

Wave 2 (After Wave 1 - configure local development path):
├── Task 7: Align PyCharm interpreter with project venv (depends: 2, 3) [quick]
├── Task 8: Install and import-check AlphaMini SDK (depends: 7) [quick]
├── Task 9: Copy official connection demo for safe editing (depends: 4, 6) [quick]
└── Task 10: Configure robot type, serial suffix, and debug logging (depends: 1, 9) [quick]

Wave 3 (After Wave 2 - hardware smoke test):
├── Task 11: Run SDK import and discovery smoke checks (depends: 5, 8, 10) [unspecified-high]
├── Task 12: Run connect/programming-mode/release check (depends: 11) [unspecified-high]
├── Task 13: Mirror successful run through PyCharm UI (depends: 7, 10, 12) [quick]
└── Task 14: Apply targeted troubleshooting if discovery fails (conditional depends: 11 or 12 failure) [unspecified-high]

Wave FINAL (After ALL tasks — 4 parallel reviews, then user okay):
├── Task F1: Plan compliance audit (oracle)
├── Task F2: Setup quality review (unspecified-high)
├── Task F3: Real hardware QA evidence audit (unspecified-high)
└── Task F4: Scope fidelity check (deep)

Critical Path: Task 1 → Task 10 → Task 11 → Task 12 → Task 13 → F1-F4
Parallel Speedup: ~55% faster than fully sequential setup
Max Concurrent: 6 (Wave 1)
```

### Dependency Matrix

- **1**: blocked by none; blocks 10, 11, 14.
- **2**: blocked by none; blocks 7, 13.
- **3**: blocked by none; blocks 7, 8.
- **4**: blocked by none; blocks 9.
- **5**: blocked by none; blocks 11, 14.
- **6**: blocked by none; blocks 9 and evidence capture for all later tasks.
- **7**: blocked by 2, 3; blocks 8, 13.
- **8**: blocked by 7; blocks 11.
- **9**: blocked by 4, 6; blocks 10.
- **10**: blocked by 1, 9; blocks 11, 12, 13.
- **11**: blocked by 5, 8, 10; blocks 12 and conditional 14.
- **12**: blocked by 11; blocks 13 and conditional 14.
- **13**: blocked by 7, 10, 12; blocks final verification.
- **14**: conditional on 11/12 failure; blocks final verification when used.

### Agent Dispatch Summary

- **Wave 1**: 6 tasks — Tasks 1-6 → `quick`.
- **Wave 2**: 4 tasks — Tasks 7-10 → `quick`.
- **Wave 3**: 4 tasks — Tasks 11-12 and 14 → `unspecified-high`, Task 13 → `quick`.
- **FINAL**: 4 tasks — F1 → `oracle`, F2-F3 → `unspecified-high`, F4 → `deep`.

---

## TODOs

> Implementation + verification = ONE Task. Never separate.
> EVERY task MUST have: Recommended Agent Profile + Parallelization info + QA Scenarios.
> **FORMAT**: Task labels MUST use bare numbers: `1.`, `2.`, `3.` — NOT `T1.`, `Task 1.`, or `Phase 1:`.

- [x] 1. Capture robot identity and network pre-flight

  **What to do**:
  - Record the Alpha Mini robot type: `EDU`, `DEDU`, or `MINI`.
  - Record the serial suffix printed on the robot; use at least 5 trailing characters for accurate matching.
  - Confirm robot firmware/software version meets the SDK requirement for the robot type, especially V1.4.0+ for overseas educational robots.
  - Confirm Mac and robot are connected to the same Wi-Fi/LAN.

  **Must NOT do**:
  - Do not guess the robot type from demo defaults.
  - Do not use the demo placeholder serial suffix.

  **Recommended Agent Profile**:
  - **Category**: `quick`
    - Reason: Small checklist and evidence capture task.
  - **Skills**: none.
  - **Skills Evaluated but Omitted**: `security-research` because this is local setup, not a security audit.

  **Parallelization**:
  - **Can Run In Parallel**: YES
  - **Parallel Group**: Wave 1 with Tasks 2, 3, 4, 5, 6
  - **Blocks**: 10, 11, 14
  - **Blocked By**: None

  **References**:
  - `https://docs.ubtrobot.com/alphamini/python-sdk-en/guide.html#prepare-one-alphamini` - Official same-LAN and version prerequisite.
  - `https://docs.ubtrobot.com/alphamini/python-sdk-en/qa.html#run-the-demo-can-t-find-the-robot` - Robot type/version troubleshooting and `EDU`/`DEDU`/`MINI` meanings.

  **Acceptance Criteria**:
  - [ ] Evidence file records robot type, serial suffix length, firmware/version check result, Mac Wi-Fi network name, and robot Wi-Fi network name.
  - [ ] Robot type is one of `EDU`, `DEDU`, or `MINI`.
  - [ ] Serial suffix is not the demo placeholder and has at least 5 characters.

  **QA Scenarios**:
  ```
  Scenario: Happy path - robot setup variables are complete
    Tool: Bash
    Preconditions: User has read robot type, firmware/version, serial suffix, and network from the robot/mobile app.
    Steps:
      1. Save values to .omo/evidence/task-1-robot-preflight.txt.
      2. Run: test -s .omo/evidence/task-1-robot-preflight.txt && grep -E "RobotType=(EDU|DEDU|MINI)" .omo/evidence/task-1-robot-preflight.txt
      3. Run: grep -E "SerialSuffix=.{5,}" .omo/evidence/task-1-robot-preflight.txt
    Expected Result: Commands exit 0 and the evidence file contains a valid robot type and 5+ character suffix.
    Failure Indicators: Missing robot type, suffix shorter than 5 characters, or suffix equals a demo placeholder.
    Evidence: .omo/evidence/task-1-robot-preflight.txt

  Scenario: Failure path - robot type or serial suffix missing
    Tool: Bash
    Preconditions: Evidence file exists but robot type or suffix is blank/invalid.
    Steps:
      1. Run: grep -E "RobotType=(EDU|DEDU|MINI)" .omo/evidence/task-1-robot-preflight.txt
      2. Run: grep -E "SerialSuffix=.{5,}" .omo/evidence/task-1-robot-preflight.txt
    Expected Result: Invalid evidence fails fast before any robot discovery command runs.
    Evidence: .omo/evidence/task-1-robot-preflight-error.txt
  ```

  **Evidence to Capture**:
  - [ ] `.omo/evidence/task-1-robot-preflight.txt`

  **Commit**: NO

- [x] 2. Confirm PyCharm installation and project open state

  **What to do**:
  - Verify PyCharm is installed; install Community Edition from JetBrains if missing.
  - Open `/Users/marcus/Desktop/team project` as the project root.
  - Confirm PyCharm sees the existing `.idea/`, `.venv/`, `main.py`, and `mini_demo/` project structure.

  **Must NOT do**:
  - Do not create a new unrelated project folder.
  - Do not change source code while checking the IDE.

  **Recommended Agent Profile**:
  - **Category**: `quick`
    - Reason: IDE installation/open-project verification.
  - **Skills**: none.
  - **Skills Evaluated but Omitted**: `visual-engineering` because no UI design work is needed.

  **Parallelization**:
  - **Can Run In Parallel**: YES
  - **Parallel Group**: Wave 1 with Tasks 1, 3, 4, 5, 6
  - **Blocks**: 7, 13
  - **Blocked By**: None

  **References**:
  - `https://docs.ubtrobot.com/alphamini/python-sdk-en/guide.html#install-pycharm` - Official PyCharm install reference.
  - `/Users/marcus/Desktop/team project` - Target project root already containing PyCharm and Python project files.

  **Acceptance Criteria**:
  - [ ] PyCharm opens `/Users/marcus/Desktop/team project` as the project root.
  - [ ] Evidence shows `.venv/`, `main.py`, and `mini_demo/` visible in the project tree or filesystem listing.

  **QA Scenarios**:
  ```
  Scenario: Happy path - PyCharm is installed and project root is correct
    Tool: Bash
    Preconditions: PyCharm is installed or has been installed from JetBrains.
    Steps:
      1. Run: test -d "/Users/marcus/Desktop/team project/.idea"
      2. Run: test -d "/Users/marcus/Desktop/team project/.venv"
      3. Run: test -d "/Users/marcus/Desktop/team project/mini_demo" && test -f "/Users/marcus/Desktop/team project/main.py"
      4. Save command output/status to .omo/evidence/task-2-pycharm-project.txt.
    Expected Result: All required project paths exist and PyCharm can open that root.
    Failure Indicators: Project opened from a parent folder, missing `.venv`, or missing `mini_demo`.
    Evidence: .omo/evidence/task-2-pycharm-project.txt

  Scenario: Failure path - PyCharm opens wrong folder
    Tool: Bash
    Preconditions: User reports PyCharm project tree does not show `.venv`, `main.py`, and `mini_demo` together.
    Steps:
      1. Close the wrong project.
      2. Reopen `/Users/marcus/Desktop/team project` via PyCharm Open Project.
      3. Re-run the path checks.
    Expected Result: Correct root shows all expected project entries.
    Evidence: .omo/evidence/task-2-pycharm-project-error.txt
  ```

  **Evidence to Capture**:
  - [ ] `.omo/evidence/task-2-pycharm-project.txt`

  **Commit**: NO

- [x] 3. Inventory Python interpreter and virtual environment

  **What to do**:
  - Check `.venv/bin/python --version` and `.venv/bin/pip --version`.
  - Prefer reusing `.venv` only if SDK import checks pass later.
  - If Python 3.9+ causes SDK import/runtime issues, recreate the virtual environment with Python 3.8 because UBTech docs and robot runtime emphasize Python 3.8-era support.

  **Must NOT do**:
  - Do not delete `.venv` until version/import evidence shows it is necessary.
  - Do not use system Python as the project interpreter.

  **Recommended Agent Profile**:
  - **Category**: `quick`
    - Reason: Simple version/path verification.
  - **Skills**: none.
  - **Skills Evaluated but Omitted**: `librarian` because official SDK version requirements are already captured.

  **Parallelization**:
  - **Can Run In Parallel**: YES
  - **Parallel Group**: Wave 1 with Tasks 1, 2, 4, 5, 6
  - **Blocks**: 7, 8
  - **Blocked By**: None

  **References**:
  - `https://docs.ubtrobot.com/alphamini/python-sdk-en/guide.html#download-and-install-python` - Official Python/pip verification step.
  - `https://docs.ubtrobot.com/alphamini/python-sdk-en/guide.html#iii-command-line-tools` - Robot-side environment note that the robot supports Python 3.8.
  - `.venv/` - Existing project virtual environment to verify.

  **Acceptance Criteria**:
  - [ ] Evidence includes `.venv/bin/python --version`, `.venv/bin/pip --version`, and both executable paths.
  - [ ] If Python is not 3.8, evidence records that reuse is conditional on Task 8 import success.

  **QA Scenarios**:
  ```
  Scenario: Happy path - venv Python and pip are usable
    Tool: Bash
    Preconditions: `.venv/` exists in project root.
    Steps:
      1. Run: .venv/bin/python --version
      2. Run: .venv/bin/pip --version
      3. Run: .venv/bin/python -c "import sys; print(sys.executable)"
      4. Save output to .omo/evidence/task-3-python-inventory.txt.
    Expected Result: Python and pip both run from `/Users/marcus/Desktop/team project/.venv/`.
    Failure Indicators: Commands missing, paths outside `.venv`, or Python too new and later import fails.
    Evidence: .omo/evidence/task-3-python-inventory.txt

  Scenario: Failure path - venv is missing or unusable
    Tool: Bash
    Preconditions: `.venv/bin/python` or `.venv/bin/pip` fails.
    Steps:
      1. Record the failure output.
      2. Create a replacement Python 3.8 venv only after confirming Python 3.8 is installed.
      3. Repeat version/path checks.
    Expected Result: Replacement venv has working Python/pip under project root.
    Evidence: .omo/evidence/task-3-python-inventory-error.txt
  ```

  **Evidence to Capture**:
  - [ ] `.omo/evidence/task-3-python-inventory.txt`

  **Commit**: NO

- [x] 4. Verify `mini_demo` repository and branch

  **What to do**:
  - Confirm `mini_demo/` exists and contains the official demo files.
  - Check whether it is on `oversea_develop`; switch to that branch if available and not already active.
  - Do not edit demo files in place.

  **Must NOT do**:
  - Do not edit files under `mini_demo/` directly.
  - Do not run every demo file; initial verification only uses the connection demo.

  **Recommended Agent Profile**:
  - **Category**: `quick`
    - Reason: Small repository/branch verification task.
  - **Skills**: none.
  - **Skills Evaluated but Omitted**: `git-master` because no commit/branch publishing is needed.

  **Parallelization**:
  - **Can Run In Parallel**: YES
  - **Parallel Group**: Wave 1 with Tasks 1, 2, 3, 5, 6
  - **Blocks**: 9
  - **Blocked By**: None

  **References**:
  - `https://docs.ubtrobot.com/alphamini/python-sdk-en/guide.html#download-the-demo-and-run-it` - Official demo repository and `oversea_develop` branch instruction.
  - `mini_demo/` - Existing local demo checkout.
  - `mini_demo/test/test_connect.py` - Official connection smoke-test source to copy from.

  **Acceptance Criteria**:
  - [ ] Evidence records current `mini_demo` branch or notes if branch metadata is unavailable.
  - [ ] Evidence confirms `mini_demo/test/test_connect.py` exists.
  - [ ] Original `mini_demo/test/test_connect.py` remains unmodified.

  **QA Scenarios**:
  ```
  Scenario: Happy path - demo repo and connection test exist
    Tool: Bash
    Preconditions: `mini_demo/` is present.
    Steps:
      1. Run in `mini_demo`: git branch --show-current
      2. Run: test -f mini_demo/test/test_connect.py
      3. Save output to .omo/evidence/task-4-demo-branch.txt.
    Expected Result: Branch is `oversea_develop` or switchable to it; connection test file exists.
    Failure Indicators: Missing repo, missing connection test, or unavailable `oversea_develop` branch.
    Evidence: .omo/evidence/task-4-demo-branch.txt

  Scenario: Failure path - branch is wrong or unavailable
    Tool: Bash
    Preconditions: `git branch --show-current` is not `oversea_develop`.
    Steps:
      1. Run: git -C mini_demo branch -a
      2. If `oversea_develop` exists, switch to it.
      3. If not, record branch list and continue using existing demo only after noting risk.
    Expected Result: `oversea_develop` active, or evidence clearly records why not.
    Evidence: .omo/evidence/task-4-demo-branch-error.txt
  ```

  **Evidence to Capture**:
  - [ ] `.omo/evidence/task-4-demo-branch.txt`

  **Commit**: NO

- [x] 5. Baseline macOS network and firewall readiness

  **What to do**:
  - Confirm Mac Wi-Fi is enabled and connected to the same network as the robot.
  - Confirm VPN/proxy tools are disabled during discovery unless required by the school/lab network.
  - Check macOS Firewall settings and be ready to allow Python/PyCharm incoming/local network access if discovery fails.

  **Must NOT do**:
  - Do not change network security settings permanently without documenting the original state.
  - Do not troubleshoot SDK code before confirming same-LAN and firewall basics.

  **Recommended Agent Profile**:
  - **Category**: `quick`
    - Reason: Local network checklist and evidence capture.
  - **Skills**: none.
  - **Skills Evaluated but Omitted**: `security-research` because this is network setup, not vulnerability analysis.

  **Parallelization**:
  - **Can Run In Parallel**: YES
  - **Parallel Group**: Wave 1 with Tasks 1, 2, 3, 4, 6
  - **Blocks**: 11, 14
  - **Blocked By**: None

  **References**:
  - `https://docs.ubtrobot.com/alphamini/python-sdk-en/qa.html#run-the-demo-can-t-find-the-robot` - Official same-Wi-Fi and firewall troubleshooting guidance.

  **Acceptance Criteria**:
  - [ ] Evidence records current Wi-Fi network and whether VPN/proxy/firewall may affect local discovery.
  - [ ] If firewall is enabled, evidence notes that Python/PyCharm may need local network allowance after first discovery failure.

  **QA Scenarios**:
  ```
  Scenario: Happy path - Mac network baseline is captured
    Tool: Bash
    Preconditions: Mac is connected to Wi-Fi.
    Steps:
      1. Run: networksetup -getairportnetwork en0 || networksetup -getairportnetwork en1
      2. Run: scutil --dns | grep -E "nameserver|resolver" | head -20
      3. Save output and firewall/VPN notes to .omo/evidence/task-5-network-baseline.txt.
    Expected Result: Evidence shows active Wi-Fi/LAN context before robot discovery.
    Failure Indicators: No Wi-Fi network detected, VPN routes all traffic, or firewall blocks Python without note.
    Evidence: .omo/evidence/task-5-network-baseline.txt

  Scenario: Failure path - robot discovery likely blocked by network state
    Tool: Bash
    Preconditions: Discovery later returns no device.
    Steps:
      1. Compare Mac Wi-Fi network against robot Wi-Fi network from Task 1.
      2. Temporarily disable VPN/proxy or allow Python/PyCharm through firewall if safe.
      3. Capture before/after network state.
    Expected Result: Network mismatch or firewall blocker is either resolved or explicitly ruled out.
    Evidence: .omo/evidence/task-5-network-baseline-error.txt
  ```

  **Evidence to Capture**:
  - [ ] `.omo/evidence/task-5-network-baseline.txt`

  **Commit**: NO

- [x] 6. Prepare evidence and setup log capture folders

  **What to do**:
  - Create `.omo/evidence/` if it does not exist.
  - Prepare a single setup log file to collect command outputs.
  - Keep evidence files out of commits unless explicitly requested.

  **Must NOT do**:
  - Do not store robot serial number or IP address in a public commit.
  - Do not overwrite existing evidence files without archiving or noting replacement.

  **Recommended Agent Profile**:
  - **Category**: `quick`
    - Reason: Small setup housekeeping task.
  - **Skills**: none.
  - **Skills Evaluated but Omitted**: `writing` because no formal documentation is needed yet.

  **Parallelization**:
  - **Can Run In Parallel**: YES
  - **Parallel Group**: Wave 1 with Tasks 1, 2, 3, 4, 5
  - **Blocks**: 9 and all evidence-producing tasks
  - **Blocked By**: None

  **References**:
  - `.omo/evidence/` - Required evidence destination for setup verification.
  - `.omo/plans/alpha-mini-pycharm-setup.md` - This plan defines evidence paths per task.

  **Acceptance Criteria**:
  - [ ] `.omo/evidence/` exists.
  - [ ] A setup log file exists and includes a timestamp/project root line.

  **QA Scenarios**:
  ```
  Scenario: Happy path - evidence directory is ready
    Tool: Bash
    Preconditions: Project root is `/Users/marcus/Desktop/team project`.
    Steps:
      1. Run: mkdir -p .omo/evidence
      2. Run: printf "ProjectRoot=%s\nStarted=%s\n" "$PWD" "$(date -Iseconds)" > .omo/evidence/setup-log.txt
      3. Run: test -d .omo/evidence && test -s .omo/evidence/setup-log.txt
    Expected Result: Evidence directory and setup log exist.
    Failure Indicators: Missing `.omo/evidence/` or empty setup log.
    Evidence: .omo/evidence/task-6-evidence-ready.txt

  Scenario: Failure path - evidence path cannot be created
    Tool: Bash
    Preconditions: `mkdir -p .omo/evidence` fails.
    Steps:
      1. Record current working directory with pwd.
      2. Record permissions with ls -ld . .omo 2>/dev/null.
      3. Stop setup until path/permissions are corrected.
    Expected Result: Failure cause is recorded and later tasks do not run without evidence capture.
    Evidence: .omo/evidence/task-6-evidence-ready-error.txt
  ```

  **Evidence to Capture**:
  - [ ] `.omo/evidence/setup-log.txt`
  - [ ] `.omo/evidence/task-6-evidence-ready.txt`

  **Commit**: NO

- [x] 7. Align PyCharm interpreter with project virtual environment

  **What to do**:
  - In PyCharm, set Project Interpreter to `/Users/marcus/Desktop/team project/.venv/bin/python` if Task 3 showed it is usable.
  - If `.venv` later fails SDK import/runtime checks, create/select a Python 3.8 virtual environment and repeat package installation.
  - Confirm the PyCharm terminal uses the same interpreter path or explicitly run `.venv/bin/python` and `.venv/bin/pip`.

  **Must NOT do**:
  - Do not install packages into one interpreter and run PyCharm with another.
  - Do not silently switch to system Python.

  **Recommended Agent Profile**:
  - **Category**: `quick`
    - Reason: IDE interpreter configuration task.
  - **Skills**: none.
  - **Skills Evaluated but Omitted**: `visual-engineering` because this is IDE configuration, not UI implementation.

  **Parallelization**:
  - **Can Run In Parallel**: NO
  - **Parallel Group**: Wave 2
  - **Blocks**: 8, 13
  - **Blocked By**: 2, 3

  **References**:
  - `https://docs.ubtrobot.com/alphamini/python-sdk-en/guide.html#download-and-install-python` - Python/pip verification guidance.
  - `.venv/bin/python` - Target interpreter path for this project.
  - PyCharm Settings: `Project > Python Interpreter` - Where the executor/user selects the environment.

  **Acceptance Criteria**:
  - [ ] PyCharm interpreter path matches `.venv/bin/python` or a documented Python 3.8 replacement venv.
  - [ ] Terminal evidence shows the same executable path used for Python commands.

  **QA Scenarios**:
  ```
  Scenario: Happy path - PyCharm and terminal agree on interpreter
    Tool: Bash + PyCharm screenshot/export
    Preconditions: PyCharm has project open.
    Steps:
      1. In PyCharm, set Project Interpreter to `.venv/bin/python` or the documented replacement venv.
      2. Run: .venv/bin/python -c "import sys; print(sys.executable)"
      3. Capture PyCharm interpreter screen or settings summary.
    Expected Result: PyCharm and command output point to the same project-local interpreter.
    Failure Indicators: PyCharm points to `/usr/bin/python`, Homebrew Python outside the project, or a different venv.
    Evidence: .omo/evidence/task-7-pycharm-interpreter.txt

  Scenario: Failure path - interpreter mismatch
    Tool: Bash + PyCharm
    Preconditions: PyCharm package list differs from `.venv/bin/pip list`.
    Steps:
      1. Record PyCharm interpreter path.
      2. Record `.venv/bin/python -c "import sys; print(sys.executable)"`.
      3. Update PyCharm interpreter and repeat.
    Expected Result: Mismatch is corrected before SDK install/import tests.
    Evidence: .omo/evidence/task-7-pycharm-interpreter-error.txt
  ```

  **Evidence to Capture**:
  - [ ] `.omo/evidence/task-7-pycharm-interpreter.txt`

  **Commit**: NO

- [x] 8. Install and import-check AlphaMini SDK

  **What to do**:
  - Run `.venv/bin/pip show alphamini` first to see whether the SDK is already installed.
  - If missing, install with `.venv/bin/pip install alphamini`.
  - Verify import using `.venv/bin/python -c "import mini.mini_sdk as MiniSdk; print('OK')"`.
  - If import fails on current Python, recreate/select Python 3.8 venv and repeat install/import.

  **Must NOT do**:
  - Do not run plain `pip install alphamini` unless `pip` is proven to be the project venv pip.
  - Do not continue to robot discovery if SDK import fails.

  **Recommended Agent Profile**:
  - **Category**: `quick`
    - Reason: Package installation and import verification.
  - **Skills**: none.
  - **Skills Evaluated but Omitted**: `librarian` because the official install command is already cited.

  **Parallelization**:
  - **Can Run In Parallel**: NO
  - **Parallel Group**: Wave 2
  - **Blocks**: 11
  - **Blocked By**: 7

  **References**:
  - `https://docs.ubtrobot.com/alphamini/python-sdk-en/guide.html#install-uninstall-alphamini-sdk` - Official `pip install alphamini` and `pip show alphamini` instructions.
  - `.venv/bin/pip` - Package installer that must match PyCharm interpreter.
  - `.venv/bin/python` - Runtime used for import verification.

  **Acceptance Criteria**:
  - [ ] `.venv/bin/pip show alphamini` prints `Name: alphamini` and location inside project venv.
  - [ ] `.venv/bin/python -c "import mini.mini_sdk as MiniSdk; print('OK')"` prints `OK`.
  - [ ] If Python 3.8 fallback was needed, evidence records the old failure and new success.

  **QA Scenarios**:
  ```
  Scenario: Happy path - SDK is installed and importable
    Tool: Bash
    Preconditions: Task 7 interpreter alignment is complete.
    Steps:
      1. Run: .venv/bin/pip show alphamini || .venv/bin/pip install alphamini
      2. Run: .venv/bin/pip show alphamini
      3. Run: .venv/bin/python -c "import mini.mini_sdk as MiniSdk; print('OK')"
      4. Save output to .omo/evidence/task-8-sdk-install-import.txt.
    Expected Result: `Name: alphamini` appears and import prints `OK`.
    Failure Indicators: `ImportError`, package location outside `.venv`, or pip install failure.
    Evidence: .omo/evidence/task-8-sdk-install-import.txt

  Scenario: Failure path - SDK import fails on existing Python
    Tool: Bash
    Preconditions: Install succeeds but import fails, or Python version is outside supported range and runtime errors occur.
    Steps:
      1. Capture failing import output.
      2. Create/select Python 3.8 venv.
      3. Reinstall `alphamini` and rerun import check.
    Expected Result: Python 3.8 path passes SDK import before discovery continues.
    Evidence: .omo/evidence/task-8-sdk-install-import-error.txt
  ```

  **Evidence to Capture**:
  - [ ] `.omo/evidence/task-8-sdk-install-import.txt`

  **Commit**: NO

- [x] 9. Copy official connection demo for safe editing

  **What to do**:
  - Copy `mini_demo/test/test_connect.py` to a project-local scratch/check file outside `mini_demo/`, for example `alpha_mini_connection_check.py`.
  - Preserve the original demo file as a reference only.
  - Add a note in evidence that all edits happen in the copied file.

  **Must NOT do**:
  - Do not edit `mini_demo/test/test_connect.py` directly.
  - Do not copy or commit robot serial numbers into shared documentation.

  **Recommended Agent Profile**:
  - **Category**: `quick`
    - Reason: File copy and setup safety task.
  - **Skills**: none.
  - **Skills Evaluated but Omitted**: `writing` because this is not documentation authoring.

  **Parallelization**:
  - **Can Run In Parallel**: YES after Task 4 and Task 6
  - **Parallel Group**: Wave 2 with Tasks 7 and 8 where dependencies permit
  - **Blocks**: 10
  - **Blocked By**: 4, 6

  **References**:
  - `mini_demo/test/test_connect.py` - Official connection demo source.
  - `https://docs.ubtrobot.com/alphamini/python-sdk-en/test.test_connect.html` - Official connection API test documentation.

  **Acceptance Criteria**:
  - [ ] Copied connection check file exists outside `mini_demo/`.
  - [ ] `git -C mini_demo status --short` shows no modifications from setup edits.
  - [ ] Evidence records copied source path and destination path.

  **QA Scenarios**:
  ```
  Scenario: Happy path - connection demo is copied safely
    Tool: Bash
    Preconditions: `mini_demo/test/test_connect.py` exists and `.omo/evidence/` exists.
    Steps:
      1. Copy `mini_demo/test/test_connect.py` to `alpha_mini_connection_check.py`.
      2. Run: test -f alpha_mini_connection_check.py
      3. Run: git -C mini_demo status --short
      4. Save outputs to .omo/evidence/task-9-copy-demo.txt.
    Expected Result: Copied file exists and original demo repo has no setup-related modifications.
    Failure Indicators: Copied file missing or `mini_demo` shows edited `test_connect.py`.
    Evidence: .omo/evidence/task-9-copy-demo.txt

  Scenario: Failure path - original demo was edited by mistake
    Tool: Bash
    Preconditions: `git -C mini_demo status --short` shows `test/test_connect.py` modified.
    Steps:
      1. Save `git -C mini_demo diff -- test/test_connect.py` to evidence.
      2. Move needed edits to `alpha_mini_connection_check.py`.
      3. Restore `mini_demo/test/test_connect.py` to its original state only after confirming edits are preserved in the copy.
    Expected Result: Original demo returns clean and copied file contains the intended setup changes.
    Evidence: .omo/evidence/task-9-copy-demo-error.txt
  ```

  **Evidence to Capture**:
  - [ ] `.omo/evidence/task-9-copy-demo.txt`

  **Commit**: Optional only if the copied script should be kept.

- [x] 10. Configure robot type, serial suffix, and debug logging

  **What to do**:
  - In the copied connection script, set `MiniSdk.set_robot_type(MiniSdk.RobotType.<TYPE>)` using the value from Task 1.
  - Replace any demo serial suffix such as `00879` with the user's recorded suffix.
  - Enable setup logging with `MiniSdk.set_log_level(logging.INFO)`; use `logging.DEBUG` only for troubleshooting.
  - Prefer source-authoritative connect/programming flow from the demo; do not mix incompatible snippets from docs.

  **Must NOT do**:
  - Do not leave `RobotType.DEDU` or `RobotType.EDU` just because the demo/docs used it.
  - Do not hardcode a placeholder suffix.
  - Do not continue if the robot type and serial suffix evidence from Task 1 is missing.

  **Recommended Agent Profile**:
  - **Category**: `quick`
    - Reason: Small configuration edit to copied setup script.
  - **Skills**: none.
  - **Skills Evaluated but Omitted**: `ultrabrain` because no complex algorithmic work is involved.

  **Parallelization**:
  - **Can Run In Parallel**: NO
  - **Parallel Group**: Wave 2
  - **Blocks**: 11, 12, 13
  - **Blocked By**: 1, 9

  **References**:
  - `https://docs.ubtrobot.com/alphamini/python-sdk-en/guide.html#scan-for-robots-on-a-lan` - Official `MiniSdk.set_robot_type()` and discovery guidance.
  - `https://docs.ubtrobot.com/alphamini/python-sdk-en/qa.html#run-the-demo-can-t-find-the-robot` - Robot type meanings and discovery troubleshooting.
  - `alpha_mini_connection_check.py` - Copied script to configure, not an original demo file.

  **Acceptance Criteria**:
  - [ ] Copied script contains exactly one chosen robot type from Task 1.
  - [ ] Copied script contains the user's serial suffix and not demo placeholder `00879` unless that is genuinely the user's suffix and documented.
  - [ ] Copied script enables log output at `INFO` or `DEBUG` for setup.

  **QA Scenarios**:
  ```
  Scenario: Happy path - copied script contains real setup values
    Tool: Bash
    Preconditions: Task 1 values are recorded and Task 9 copied file exists.
    Steps:
      1. Update `alpha_mini_connection_check.py` with `RobotType=<recorded type>` and `SerialSuffix=<recorded suffix>`.
      2. Run: grep -E "RobotType\.(EDU|DEDU|MINI)" alpha_mini_connection_check.py
      3. Run: grep -F "<recorded suffix>" alpha_mini_connection_check.py
      4. Save sanitized output to .omo/evidence/task-10-configure-connection.txt.
    Expected Result: Script uses the recorded robot type and serial suffix.
    Failure Indicators: Placeholder suffix remains, robot type mismatches Task 1, or no log level is set.
    Evidence: .omo/evidence/task-10-configure-connection.txt

  Scenario: Failure path - placeholder values remain
    Tool: Bash
    Preconditions: Copied script still includes demo defaults.
    Steps:
      1. Run: grep -n "00879\|RobotType\.DEDU\|RobotType\.EDU" alpha_mini_connection_check.py
      2. Compare matches against Task 1 evidence.
      3. Replace only values that do not match Task 1.
    Expected Result: Script no longer uses unintended demo defaults.
    Evidence: .omo/evidence/task-10-configure-connection-error.txt
  ```

  **Evidence to Capture**:
  - [ ] `.omo/evidence/task-10-configure-connection.txt`

  **Commit**: Optional only if the copied script should be kept.

- [x] 11. Run SDK import and discovery smoke checks

  **What to do**:
  - Re-run the SDK import smoke check using the same interpreter PyCharm will use.
  - Run the copied connection script through the discovery stage.
  - Confirm output shows a `WiFiDevice` with non-empty name/IP/port.

  **Must NOT do**:
  - Do not attempt advanced robot commands if discovery returns `None` or an empty list.
  - Do not switch robot type repeatedly without recording which value was used.

  **Recommended Agent Profile**:
  - **Category**: `unspecified-high`
    - Reason: Hardware/network smoke test can fail for environment-specific reasons.
  - **Skills**: none.
  - **Skills Evaluated but Omitted**: `security-research` because troubleshooting is operational, not security-focused.

  **Parallelization**:
  - **Can Run In Parallel**: NO
  - **Parallel Group**: Wave 3
  - **Blocks**: 12 and conditional 14
  - **Blocked By**: 5, 8, 10

  **References**:
  - `https://docs.ubtrobot.com/alphamini/python-sdk-en/guide.html#scan-for-robots-on-a-lan` - Official LAN discovery flow.
  - `https://docs.ubtrobot.com/alphamini/python-sdk-en/test.test_connect.html#test.test_connect.test_get_device_by_name` - Official serial suffix discovery behavior.
  - `alpha_mini_connection_check.py` - Configured smoke-test script.

  **Acceptance Criteria**:
  - [ ] Import command prints `OK`.
  - [ ] Discovery output contains `WiFiDevice` and non-empty IP/port.
  - [ ] If discovery fails, Task 14 is triggered before any connection/programming command.

  **QA Scenarios**:
  ```
  Scenario: Happy path - robot is discovered on LAN
    Tool: Bash
    Preconditions: Robot is powered on, same LAN is confirmed, SDK imports successfully, copied script is configured.
    Steps:
      1. Run: .venv/bin/python -c "import mini.mini_sdk as MiniSdk; print('OK')"
      2. Run: .venv/bin/python alpha_mini_connection_check.py
      3. Inspect output for `WiFiDevice`, `ip=`, and `port=`.
      4. Save output to .omo/evidence/task-11-discovery.txt.
    Expected Result: The configured script discovers the target robot with a non-empty IP and port.
    Failure Indicators: `None`, empty device list, timeout, `ImportError`, wrong robot type, or no IP/port.
    Evidence: .omo/evidence/task-11-discovery.txt

  Scenario: Failure path - no robot discovered
    Tool: Bash
    Preconditions: Import succeeds but discovery returns no device.
    Steps:
      1. Save full debug output with `MiniSdk.set_log_level(logging.DEBUG)`.
      2. Verify robot type from Task 1 matches the configured script.
      3. Trigger Task 14 before attempting connection.
    Expected Result: Failure is fully captured and routed to troubleshooting.
    Evidence: .omo/evidence/task-11-discovery-error.txt
  ```

  **Evidence to Capture**:
  - [ ] `.omo/evidence/task-11-discovery.txt`
  - [ ] `.omo/evidence/task-11-discovery-error.txt` if discovery fails

  **Commit**: NO

- [x] 12. Run connect, programming-mode, and release check

  **What to do**:
  - After discovery succeeds, let the copied script connect to the discovered `WiFiDevice`.
  - Enter programming mode using the connection demo's source-authoritative function flow.
  - Quit programming mode where supported and call SDK release/shutdown.
  - Capture terminal output and note the robot's audible/visible programming-mode confirmation if observed.

  **Must NOT do**:
  - Do not run motion/action/sensor demos as part of this check.
  - Do not leave the SDK session connected without release/shutdown.

  **Recommended Agent Profile**:
  - **Category**: `unspecified-high`
    - Reason: Hardware integration and shutdown correctness matter.
  - **Skills**: none.
  - **Skills Evaluated but Omitted**: `visual-engineering` because no UI work is involved.

  **Parallelization**:
  - **Can Run In Parallel**: NO
  - **Parallel Group**: Wave 3
  - **Blocks**: 13 and conditional 14
  - **Blocked By**: 11

  **References**:
  - `https://docs.ubtrobot.com/alphamini/python-sdk-en/test.test_connect.html#test.test_connect.test_connect` - Official connect test behavior.
  - `https://docs.ubtrobot.com/alphamini/python-sdk-en/test.test_connect.html#test.test_connect.test_start_run_program` - Official programming-mode test behavior.
  - `https://docs.ubtrobot.com/alphamini/python-sdk-en/test.test_connect.html#test.test_connect.shutdown` - Official release/shutdown behavior.

  **Acceptance Criteria**:
  - [ ] Script output shows successful discovery before connection.
  - [ ] Connection/programming-mode stage completes without `Exception` or traceback.
  - [ ] Shutdown/release stage completes and evidence notes cleanup.

  **QA Scenarios**:
  ```
  Scenario: Happy path - connect and programming mode succeed
    Tool: Bash
    Preconditions: Task 11 discovered the robot.
    Steps:
      1. Run: .venv/bin/python alpha_mini_connection_check.py
      2. Confirm output reaches connect/programming-mode stage without traceback.
      3. Confirm release/shutdown output appears or process exits cleanly with code 0.
      4. Save output to .omo/evidence/task-12-connect-programming-release.txt.
    Expected Result: Robot connects, enters programming mode, and SDK resources release cleanly.
    Failure Indicators: traceback, hanging process, no release/shutdown, or robot disconnects before programming mode.
    Evidence: .omo/evidence/task-12-connect-programming-release.txt

  Scenario: Failure path - connection or programming mode fails after discovery
    Tool: Bash
    Preconditions: Discovery output contains a valid device but later stage fails.
    Steps:
      1. Save full traceback/output.
      2. Confirm robot firmware/version from Task 1.
      3. Trigger Task 14 with failure stage labeled `connect` or `programming-mode`.
    Expected Result: Failure is isolated to connection/programming mode rather than discovery.
    Evidence: .omo/evidence/task-12-connect-programming-release-error.txt
  ```

  **Evidence to Capture**:
  - [ ] `.omo/evidence/task-12-connect-programming-release.txt`
  - [ ] `.omo/evidence/task-12-connect-programming-release-error.txt` if needed

  **Commit**: NO

---

- [x] 13. Mirror successful run through PyCharm UI

  **What to do**:
  - Create or select a PyCharm run configuration for `alpha_mini_connection_check.py`.
  - Confirm the run configuration uses the same interpreter verified in Task 7.
  - Run the copied connection check from PyCharm after terminal success.
  - Capture PyCharm console output showing the same discovery/connect/programming/release success.

  **Must NOT do**:
  - Do not rely only on terminal success if the user intends to use PyCharm.
  - Do not point PyCharm to a different script or interpreter.

  **Recommended Agent Profile**:
  - **Category**: `quick`
    - Reason: IDE run-configuration verification after terminal success.
  - **Skills**: none.
  - **Skills Evaluated but Omitted**: `visual-engineering` because no app UI is being built.

  **Parallelization**:
  - **Can Run In Parallel**: NO
  - **Parallel Group**: Wave 3
  - **Blocks**: Final verification
  - **Blocked By**: 7, 10, 12

  **References**:
  - `https://docs.ubtrobot.com/alphamini/python-sdk-en/guide.html#download-the-demo-and-run-it` - Official instruction to import demo into PyCharm and run a selected `.py` file.
  - `alpha_mini_connection_check.py` - Copied script that should be run from PyCharm.
  - PyCharm Run Configuration: script path + interpreter fields to verify.

  **Acceptance Criteria**:
  - [ ] PyCharm run configuration targets `alpha_mini_connection_check.py`.
  - [ ] PyCharm run configuration uses the same project interpreter as Task 7.
  - [ ] PyCharm console output shows no traceback and matches the successful terminal behavior from Task 12.

  **QA Scenarios**:
  ```
  Scenario: Happy path - PyCharm run matches terminal run
    Tool: PyCharm UI + evidence capture
    Preconditions: Task 12 terminal run succeeded.
    Steps:
      1. Open `alpha_mini_connection_check.py` in PyCharm.
      2. Right-click the file and choose Run, or create a Python run configuration pointing to this file.
      3. Confirm interpreter path matches Task 7.
      4. Save PyCharm console output to .omo/evidence/task-13-pycharm-run.txt.
    Expected Result: PyCharm run discovers/connects/programming-mode/releases without traceback.
    Failure Indicators: PyCharm `ModuleNotFoundError`, different interpreter, wrong script path, or robot not found only in PyCharm.
    Evidence: .omo/evidence/task-13-pycharm-run.txt

  Scenario: Failure path - PyCharm cannot import SDK but terminal can
    Tool: PyCharm UI + Bash
    Preconditions: Task 12 succeeded in terminal but PyCharm run fails with import/interpreter error.
    Steps:
      1. Capture PyCharm error output.
      2. Compare PyCharm interpreter path to `.venv/bin/python` from Task 7.
      3. Update run configuration/interpreter and rerun.
    Expected Result: PyCharm uses the same interpreter and import succeeds.
    Evidence: .omo/evidence/task-13-pycharm-run-error.txt
  ```

  **Evidence to Capture**:
  - [ ] `.omo/evidence/task-13-pycharm-run.txt`
  - [ ] `.omo/evidence/task-13-pycharm-run-error.txt` if needed

  **Commit**: NO

- [x] 14. Apply targeted troubleshooting if discovery or connection fails

  **What to do**:
  - Use this task only if Task 11 or Task 12 fails.
  - Troubleshoot in this order: SDK import, robot type, serial suffix, same LAN, robot firmware/version, macOS firewall/local network permission, VPN/proxy, multiple robots on LAN.
  - Enable `MiniSdk.set_log_level(logging.DEBUG)` temporarily and capture debug output.
  - After each fix, rerun the failed task and save before/after evidence.

  **Must NOT do**:
  - Do not keep randomly changing robot type without evidence.
  - Do not proceed to advanced demos while connection smoke test is failing.
  - Do not permanently weaken firewall/network settings without restoring or documenting them.

  **Recommended Agent Profile**:
  - **Category**: `unspecified-high`
    - Reason: Failure diagnosis may involve SDK, local network, PyCharm, and hardware state.
  - **Skills**: none.
  - **Skills Evaluated but Omitted**: `ultrabrain` because the troubleshooting tree is bounded and documented.

  **Parallelization**:
  - **Can Run In Parallel**: NO
  - **Parallel Group**: Conditional Wave 3 remediation
  - **Blocks**: Final verification when used
  - **Blocked By**: Failure in 11 or 12

  **References**:
  - `https://docs.ubtrobot.com/alphamini/python-sdk-en/qa.html#run-the-demo-can-t-find-the-robot` - Official discovery failure checklist.
  - `https://docs.ubtrobot.com/alphamini/python-sdk-en/qa.html#how-to-turn-on-the-debugging-switch` - Official SDK debug logging instruction.
  - `.omo/evidence/task-11-discovery-error.txt` - Discovery failure evidence.
  - `.omo/evidence/task-12-connect-programming-release-error.txt` - Connection/programming failure evidence.

  **Acceptance Criteria**:
  - [ ] Failure is classified as import, robot type, serial suffix, LAN, firmware, firewall, VPN/proxy, multiple robots, or unknown.
  - [ ] Before/after evidence shows the exact change attempted.
  - [ ] The originally failed Task 11 or Task 12 is rerun and either passes or has a clear remaining blocker.

  **QA Scenarios**:
  ```
  Scenario: Happy path - troubleshooting resolves discovery or connection
    Tool: Bash + macOS settings evidence
    Preconditions: Task 11 or Task 12 failed and saved error evidence.
    Steps:
      1. Classify the failure using the ordered troubleshooting checklist.
      2. Apply one targeted fix, such as correcting `RobotType`, correcting serial suffix, joining same Wi-Fi, or allowing Python/PyCharm through macOS firewall.
      3. Rerun the failed command.
      4. Save before/after outputs to .omo/evidence/task-14-troubleshooting.txt.
    Expected Result: Failed step passes after a documented targeted fix, or the remaining blocker is explicit.
    Failure Indicators: Multiple untracked changes, no before/after evidence, or same failure with no new diagnosis.
    Evidence: .omo/evidence/task-14-troubleshooting.txt

  Scenario: Failure path - troubleshooting cannot resolve blocker
    Tool: Bash + notes
    Preconditions: All checklist items have been attempted or ruled out.
    Steps:
      1. Save final debug output.
      2. Record exact remaining blocker and next owner/action.
      3. Stop setup before advanced demos.
    Expected Result: Plan exits with a clear blocker instead of pretending setup is complete.
    Evidence: .omo/evidence/task-14-troubleshooting-unresolved.txt
  ```

  **Evidence to Capture**:
  - [ ] `.omo/evidence/task-14-troubleshooting.txt` if resolved
  - [ ] `.omo/evidence/task-14-troubleshooting-unresolved.txt` if unresolved

  **Commit**: NO

---

## Final Verification Wave (MANDATORY — after ALL implementation tasks)

> 4 review agents run in PARALLEL. ALL must APPROVE. Present consolidated results to user and get explicit okay before completing.

- [x] F1. **Plan Compliance Audit** — `oracle`
  Read `.omo/plans/alpha-mini-pycharm-setup.md` end-to-end. Verify each Must Have has corresponding evidence in `.omo/evidence/`. Verify each Must NOT Have was avoided: no original `mini_demo` file edits, no packaging/deployment steps, no advanced demo execution before connection passed.
  Output: `Must Have [N/N] | Must NOT Have [N/N] | Evidence [N/N] | VERDICT: APPROVE/REJECT`

- [x] F2. **Setup Quality Review** — `unspecified-high`
  Review captured command outputs for interpreter consistency: `which python`, `.venv/bin/python --version`, `.venv/bin/pip show alphamini`, import smoke check, and demo run output. Reject if package location is outside `.venv` or if Python version fallback was needed but not performed.
  Output: `Interpreter [PASS/FAIL] | SDK [PASS/FAIL] | Demo [PASS/FAIL] | VERDICT`

- [x] F3. **Real Hardware QA Evidence Audit** — `unspecified-high`
  Confirm evidence proves the robot was powered on, on the same LAN, discovered as `WiFiDevice`, connected, entered programming mode, and released cleanly. If troubleshooting was used, verify before/after evidence proves resolution.
  Output: `Discovery [PASS/FAIL] | Connection [PASS/FAIL] | Programming Mode [PASS/FAIL] | Release [PASS/FAIL] | VERDICT`

- [x] F4. **Scope Fidelity Check** — `deep`
  Compare setup results against scope. Reject if the work drifted into custom app development, SDK packaging/deployment, advanced robot demos, or source-file edits outside the safe copied connection script.
  Output: `Scope [PASS/FAIL] | Extra Work [NONE/LIST] | Guardrails [N/N] | VERDICT`

---

## Commit Strategy

- **Default**: No commit. This setup changes local environment, PyCharm configuration, and evidence files rather than application source.
- **If a copied connection script is intentionally kept**: commit only that copied script and any small README-style setup note after final verification.
- **Do not commit**: `.venv/`, PyCharm machine-local settings, robot serial numbers, IP addresses, or `.omo/evidence/` unless explicitly requested.

---

## Success Criteria

### Verification Commands
```bash
.venv/bin/python --version
.venv/bin/pip show alphamini
.venv/bin/python -c "import mini.mini_sdk as MiniSdk; print('OK')"
.venv/bin/python path/to/copied_connection_check.py
```

### Final Checklist
- [ ] PyCharm project interpreter matches `.venv/bin/python` or an intentional Python 3.8 replacement venv.
- [ ] `alphamini` is installed in the same interpreter PyCharm runs.
- [ ] Robot type and serial suffix are recorded in the copied connection script only.
- [ ] Robot discovery returns a `WiFiDevice` with a non-empty IP and port.
- [ ] Connection, programming mode, and SDK release complete without exceptions.
- [ ] Troubleshooting notes are documented if any discovery/network issue was encountered.
