# Fixed Forward Demo Scope

This demonstration connects the existing flight-guidance speech flow to one
predefined Alpha Mini `FORWARD` command after speech has stopped and the speech
connection has closed.

The demonstration does not use the IR sensor, obstacle detection, obstacle
avoidance, localisation, or automatic rerouting. Those behaviours are out of
scope and must not be represented as project functionality.

The temporary forward amount is supplied as `--forward-steps` (1 through 120).
It is a test parameter for a clear, supervised demo area, not a production
navigation route or safety guarantee.

Before a live run, first verify the command without an SDK:

```powershell
.\.venv\Scripts\python.exe end_to_end_guidance.py --dry-run --flight BA115 --belt A --forward-steps 1
```

Then perform the first live movement with one step only, with the robot charged,
the travel area clear, and a person ready to stop the demonstration.
