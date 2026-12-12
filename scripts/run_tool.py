#!/usr/bin/env python3
"""Fail-closed wrapper for the check tools.

A tool result is accepted only when:
- the exit code is in the tool's set of valid codes (Spectral: {0, 1});
- the output exists and parses as JSON. Empty output is valid only with exit code 0, and then means "no results".
Anything else raises ToolFailure, which the caller records as finding ENG-001. There is no `|| true` and no
"empty means pass".

Library use (check.py):
    code, data = run_tool.run("spectral", [...], valid_exits={0, 1}, output=Path("out.json"))

Command line, for stages written in other languages (tier 2):
    run_tool.py --valid-exits 0,1 [--output out.json] -- <command...>
prints the parsed JSON on stdout and exits 0, or prints the failure on stderr and exits 2.
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path


class ToolFailure(Exception):
    pass


def _tail(text: str, n: int = 12) -> str:
    lines = (text or "").strip().splitlines()[-n:]
    return "\n  ".join(lines) if lines else "(no output)"


def run(tool: str, cmd: list, *, valid_exits: set, output: Path | None = None, cwd=None,
        timeout: int = 900, shell: bool = False, env=None, empty_ok: bool = True) -> tuple[int, object]:
    """Run a tool and return (exit code, parsed JSON). Raises ToolFailure.
    empty_ok=False: empty output is a failure even with exit 0 (a pipeline whose tool crashed can still exit 0)."""
    if output is not None and output.exists():
        output.unlink()  # never read a stale result
    try:
        p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout, shell=shell, env=env)
    except FileNotFoundError as e:
        raise ToolFailure(f"{tool}: cannot start: {e}") from e
    except subprocess.TimeoutExpired as e:
        raise ToolFailure(f"{tool}: no result after {timeout}s") from e
    if p.returncode not in valid_exits:
        raise ToolFailure(f"{tool} exited {p.returncode} (valid: {', '.join(map(str, sorted(valid_exits)))}):\n  "
                          f"{_tail(p.stderr or p.stdout)}")
    if output is not None:
        if not output.exists():
            raise ToolFailure(f"{tool} exited {p.returncode} but wrote no output file {output}:\n  {_tail(p.stderr or p.stdout)}")
        text = output.read_text(encoding="utf-8")
    else:
        text = p.stdout
    if not text.strip():
        if p.returncode == 0 and empty_ok:
            return p.returncode, []
        raise ToolFailure(f"{tool} exited {p.returncode} with empty output:\n  {_tail(p.stderr)}")
    try:
        return p.returncode, json.loads(text)
    except json.JSONDecodeError as e:
        raise ToolFailure(f"{tool}: output is not JSON ({e}): {text[:300]!r}") from e


def main() -> int:
    if "--" not in sys.argv:
        print(__doc__, file=sys.stderr)
        return 2
    i = sys.argv.index("--")
    ap = argparse.ArgumentParser()
    ap.add_argument("--valid-exits", default="0")
    ap.add_argument("--output", type=Path)
    ap.add_argument("--tool", default=None)
    args = ap.parse_args(sys.argv[1:i])
    cmd = sys.argv[i + 1:]
    if not cmd:
        print("run_tool: no command after --", file=sys.stderr)
        return 2
    try:
        valid = {int(x) for x in args.valid_exits.split(",")}
        _, data = run(args.tool or Path(cmd[0]).name, cmd, valid_exits=valid, output=args.output)
    except (ToolFailure, ValueError) as e:
        print(f"ENG-001: {e}", file=sys.stderr)
        return 2
    json.dump(data, sys.stdout)
    print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
