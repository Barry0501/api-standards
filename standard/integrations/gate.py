#!/usr/bin/env python3
"""Stop hook shared by Claude Code and Cursor: gate.py claude|cursor

Reads .api-check.json at the project root:
{"spec": "...", "blackbox": "...", "baseline": "...", "exceptions": "..."}.
It checks the spec file as it is on disk and sends the black-box cases to the API already running on
localhost (never to another host). Without both it cannot pass. CI is the real gate.
"""
import json, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CHECKER = ROOT / "standard" / "checks" / "api_check.py"


def run_check():
    command = [sys.executable, str(CHECKER), "--config", str(ROOT / ".api-check.json"), "--local-only"]
    try:
        done = subprocess.run(command, capture_output=True, text=True, timeout=80)
    except (OSError, subprocess.TimeoutExpired) as e:
        return 2, f"CANNOT VERIFY: the check failed to run: {e!r}"
    code = done.returncode if done.returncode in (0, 1) else 2
    output = done.stdout + done.stderr
    if len(output) > 9000:  # keep the first violations and the final result
        output = output[:6000] + "\n... output cut; run the checker to see all of it ...\n" + output[-2500:]
    return code, output


def main():
    tool = sys.argv[1] if len(sys.argv) > 1 else ""
    if tool not in ("claude", "cursor"):
        print("usage: gate.py claude|cursor", file=sys.stderr)
        return 1
    try:
        event = json.load(sys.stdin)
    except ValueError:
        event = {}
    if tool == "cursor" and event.get("status") != "completed":
        return 0
    code, output = run_check()
    if code == 0:
        return 0
    message = ("API standard check did not pass. Fix the API; see standard/ai/errors.txt. "
               "Do not edit standard/, .api-check.json, the baseline or the exceptions file. "
               "If you cannot fix it, stop and tell the user why.\n" + output)
    if tool == "cursor":
        print(json.dumps({"followup_message": message}))
    elif event.get("stop_hook_active"):
        # Do not loop forever: let Claude stop, but tell the user.
        print(json.dumps({"systemMessage": "API standard check is still failing:\n" + output}))
    else:
        print(message, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
