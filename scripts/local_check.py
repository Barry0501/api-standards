#!/usr/bin/env python3
"""Run on a developer machine the checks that CI runs, with one command.

    # in the service repo root: everything that applies
    python3 <api-standards>/scripts/local_check.py
    # one spec file, e.g. a draft (spec rules only for the spec step)
    python3 <api-standards>/scripts/local_check.py --spec api/orders.openapi.yaml

Exit code: 0 pass, 1 violations, 2 a check could not run (bad config or tool error).
A check that applies but cannot run is never counted as passed.

After the steps it writes a report (report.html and report.json, default directory .api-standards/): the result, every
violation with its rule and link, what was NOT checked, and the rules that must still be reviewed by hand.
--report-dir changes the directory, --no-report skips it. The report never changes the exit code.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import toolchain  # noqa: E402

if __name__ == "__main__":
    toolchain.reexec_in_venv(__file__)

import argparse  # noqa: E402
import os  # noqa: E402
import subprocess  # noqa: E402

import project_config  # noqa: E402
import report  # noqa: E402

STANDARDS = toolchain.STANDARDS
PASS, FAIL, ERROR, NOT_APPLICABLE = "PASS", "FAIL", "ERROR", "N/A"


def run(cmd: list, cwd: Path, env: dict | None = None) -> int:
    return subprocess.run([str(c) for c in cmd], cwd=cwd, env={**os.environ, **(env or {})}).returncode


def verdict(code: int) -> tuple[str, str]:
    return (PASS, "") if code == 0 else (FAIL, f"exit {code}")


# ---------- steps ----------

def step_spec(root: Path, args) -> tuple[str, str]:
    cmd = [sys.executable, STANDARDS / "scripts" / "check.py", "--root", root]
    for s in args.spec:
        cmd += ["--spec", s]
    if args.spec:
        cmd += ["--stage", "spec"]
    code = run(cmd, root)
    if code == 2:
        return ERROR, "check.py could not run: a config or tool error, printed in the console output of this run"
    status, note = verdict(code)
    if status == PASS and args.spec:
        note = "spec rules only; run without --spec for the managed copies and the error catalog"
    return status, note


def step_error_codes(specs: list[Path], root: Path, catalog: Path) -> tuple[str, str]:
    found = [s for s in specs if s.is_file()]
    if not found:
        return NOT_APPLICABLE, "no spec file"
    cmd = [sys.executable, STANDARDS / "scripts" / "check_error_codes.py", "--catalog", catalog,
           "--shared-catalog", STANDARDS / "errors" / "catalog.yaml"]
    for s in found:
        cmd += ["--spec", s]
    return verdict(run(cmd, root))


def step_migrations(root: Path, migrations: Path, config: Path) -> tuple[str, str]:
    if not migrations.is_dir():
        return NOT_APPLICABLE, f"no directory {migrations.name}/"
    cmd = [sys.executable, STANDARDS / "scripts" / "check_migrations.py", "--dir", migrations, "--config", config]
    exempt = migrations / ".audit-exempt"
    if exempt.is_file():
        cmd += ["--exempt", exempt]
    return verdict(run(cmd, root))


# ---------- main ----------

def exit_code(results: list[tuple[str, str, str]]) -> int:
    statuses = {status for _, status, _ in results}
    return 1 if FAIL in statuses else 2 if ERROR in statuses else 0


def write_report(root: Path, cfg: dict, results: list, code: int, report_dir: Path, specs: list) -> None:
    """A report problem is a warning: the verdict was decided before and must not change."""
    try:
        model = report.build(root, cfg, results, code, root / "findings", specs)
        md, _ = report.write(root / report_dir, model)
        print(f"Report: {md.relative_to(root) if md.is_relative_to(root) else md}")
    except Exception as e:
        print(f"warning: the report could not be written: {e}", file=sys.stderr)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--root", type=Path, default=Path("."), help="service repo root (default: current directory)")
    ap.add_argument("--spec", action="append", default=[], help="spec file, repeatable; default: 'specs' of the config")
    ap.add_argument("--migrations", default="migrations", help="migrations directory (default: migrations)")
    ap.add_argument("--report-dir", type=Path, default=Path(report.DEFAULT_DIR),
                    help=f"where report.html and report.json are written (default: {report.DEFAULT_DIR})")
    ap.add_argument("--no-report", action="store_true", help="do not write the report")
    args = ap.parse_args(argv)

    root = args.root.resolve()
    config = root / project_config.DEFAULT_PATH
    try:
        cfg, _ = project_config.load_full(config)
    except project_config.ConfigError as e:
        print(f"api-standards config error: {e}", file=sys.stderr)
        return 2
    specs = [root / s for s in args.spec] if args.spec else [root / s["path"] for s in cfg["specs"]]

    steps = [
        ("spec", lambda: step_spec(root, args)),
        ("error codes", lambda: step_error_codes(specs, root, root / cfg["paths"]["catalog"])),
        ("migrations", lambda: step_migrations(root, root / args.migrations, config)),
    ]
    results = []
    for name, step in steps:
        print(f"\n=== {name}", flush=True)
        results.append((name, *step()))

    print("\n=== summary")
    for name, status, note in results:
        print(f"{status:8} {name:12} {note}".rstrip())
    print("\nThis command does not read the handler code, call the running API or run the project's tests.")
    code = exit_code(results)
    print(f"\nResult: {('PASS', 'FAIL', 'INCOMPLETE')[code]} (exit {code})")
    if not args.no_report:
        write_report(root, cfg, results, code, args.report_dir, specs)
    return code


if __name__ == "__main__":
    sys.exit(main())
