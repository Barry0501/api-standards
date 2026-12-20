#!/usr/bin/env python3
"""Run on a developer machine the checks that CI runs, with one command.

    # in the service repo root: everything that applies
    python3 <api-standards>/scripts/local_check.py
    # one spec file, e.g. a draft (spec rules only for the spec step)
    python3 <api-standards>/scripts/local_check.py --spec api/orders.openapi.yaml
    # also probe a running, disposable instance (RES-006, RES-007, STS-003, ERR-004, ERR-005, HDR-003, HDR-005, HDR-006, MTH-005, ERR-006)
    python3 <api-standards>/scripts/local_check.py --runtime-url http://localhost:8000

Exit code: 0 pass, 1 violations, 2 a check could not run (bad config or tool error).
A check that applies but cannot run is never counted as passed.

After the steps it writes a report (report.html and report.json, default directory .api-standards/): the result, every
violation with its rule and link, what was NOT checked, and the rules left to the independent review (skill `review`).
--report-dir changes the directory, --no-report skips it. The report never changes the exit code. It also shows, by
module, a probe result of the running API (--probe) and the independent review (--review), when there are.
With runtime.probe_command in the config and a running instance, the runtime stage also runs the service's probes and
they write that probe result; the summary shows a "probes" line, which never changes the exit code.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import toolchain  # noqa: E402

if __name__ == "__main__":
    toolchain.reexec_in_venv(__file__)

import argparse  # noqa: E402
import datetime as dt  # noqa: E402
import json  # noqa: E402
import os  # noqa: E402
import re  # noqa: E402
import subprocess  # noqa: E402

import check_error_codes  # noqa: E402
import engine  # noqa: E402
import gate  # noqa: E402
import project_config  # noqa: E402
import report  # noqa: E402
import runtime_check  # noqa: E402
import trend  # noqa: E402

STANDARDS = toolchain.STANDARDS
PASS, FAIL, ERROR, NOT_APPLICABLE, NOT_RUN = "PASS", "FAIL", "ERROR", "N/A", "NOT RUN"


def run(cmd: list, cwd: Path, env: dict | None = None) -> int:
    return subprocess.run([str(c) for c in cmd], cwd=cwd, env={**os.environ, **(env or {})}).returncode


def verdict(code: int) -> tuple[str, str]:
    return (PASS, "") if code == 0 else (FAIL, f"exit {code}")


# ---------- steps ----------

def step_spec(root: Path, args, runtime_on: bool, project_on: bool = False, coverage_on: bool = False,
              probe_out: Path | None = None):
    """check.py, once: the spec stages, base.coverage when the config has service.routes_command, base.runtime when a
    base URL is known, and the project stages when the config has project_rules.
    Returns (spec result, runtime result, project result, coverage result)."""
    cmd = [sys.executable, STANDARDS / "scripts" / "check.py", "--root", root]
    for s in args.spec:
        cmd += ["--spec", s]
    if args.spec:
        cmd += ["--stage", "spec"] + (["--stage", "runtime"] if runtime_on else []) + (["--stage", "project"] if project_on else [])
    if args.runtime_url:
        cmd += ["--runtime-url", args.runtime_url]
    if runtime_on and probe_out is not None:
        cmd += ["--probe-out", probe_out]
    run_file = root / "findings" / "_run.json"
    if run_file.exists():
        run_file.unlink()   # so findings of an earlier run are never read as this run's
    code = run(cmd, root)
    if run_file.exists():
        spec, rt, prj, cov = split_by_stage(root, code)
    else:   # check.py stopped before writing findings: its exit code is all there is
        spec = rt = prj = cov = (ERROR, "check.py could not run: a config or tool error, printed in the console output of this "
                                  "run") if code == 2 else verdict(code)
    if spec[0] == PASS and args.spec:
        spec = (PASS, "spec rules only; run without --spec for the managed copies and the error catalog")
    if not runtime_on:
        rt = (NOT_RUN, "no running instance: set runtime.base_url or pass --runtime-url (RES-006, STS-003, ERR-004, "
                       "ERR-005, ERR-006, HDR-006, RES-007 and the runtime half of HDR-003, HDR-005 and MTH-005 are then left to the independent review)")
    if not project_on and prj[0] != ERROR:
        prj = (NOT_APPLICABLE, "no project_rules in the config")
    if args.spec:
        cov = (NOT_RUN, "--spec checks one file; run without --spec to compare the code's routes with every spec")
    elif not coverage_on:
        cov = (NOT_RUN, "no service.routes_command in the config: nothing compared the routes the code serves with "
                        "the spec (GEN-001 is then left to the independent review)")
    return spec, rt, prj, cov


COVERAGE_IDS = ("route-not-in-spec", "spec-not-served")
BREAKING_STAGE = "framework.breaking"


def is_breaking(f: dict) -> bool:
    """A finding of stage framework.breaking (API-11, oasdiff): the summary shows it on its own line."""
    return f.get("tool") == "oasdiff" or f.get("target") == f"tool:{BREAKING_STAGE}"
PROJECT_PROBLEM = re.compile(r"^project rules:|stage project\.|findings/project\.")


def is_project(f: dict) -> bool:
    """A finding of a project stage: the project ruleset, the witness, or a project check command."""
    return str(f.get("tool", "")).startswith("project")


def split_by_stage(root: Path, code: int):
    """check.py gives one exit code for all its stages; the summary shows the spec stages, base.runtime and the
    project stages apart."""
    crashed = (ERROR, "check.py could not run: a config or tool error, printed in the console output of this run")
    if code not in (0, 1, 2):
        return (crashed,) * 4
    try:
        cfg, _ = project_config.load_full(project_config.config_path(root))
        res = gate.evaluate(root, cfg, root / "findings", dt.date.today())
    except Exception:  # noqa: BLE001
        return (crashed,) * 4 if code == 2 else (verdict(code),) * 4

    def status(items, problems):
        if problems or any(f.get("engine_error") for f in items):
            eng = [f for f in items if f.get("engine_error")]
            fails = sum(1 for f in items if f["status"] == "fail" and not f.get("engine_error"))
            if not problems and eng and all(str(f.get("message", "")).startswith("not checked") for f in eng):
                return ERROR, (f"{fails} violation(s), and part of it not checked: the requests did not reach the "
                               "handler (the tool did not fail); the report says why for each operation")
            return ERROR, "a check could not run: see the console output and the report"
        return (FAIL, f"{sum(1 for f in items if f['status'] == 'fail')} violation(s)") if any(
            f["status"] == "fail" for f in items) else (PASS, "")

    is_rt = lambda f: f.get("tool") in (runtime_check.TOOL, "runtime-canary")  # noqa: E731
    is_cov = lambda f: f.get("tool_id") in COVERAGE_IDS or f.get("tool") == "base.coverage"  # noqa: E731
    rt_problems = [p for p in res["problems"] if "base.runtime" in p]
    cov_problems = [p for p in res["problems"] if "base.coverage" in p]
    brk_problems = [p for p in res["problems"] if BREAKING_STAGE in p]
    prj_problems = [p for p in res["problems"] if PROJECT_PROBLEM.search(p) and p not in rt_problems]
    other_problems = [p for p in res["problems"] if p not in rt_problems + cov_problems + prj_problems + brk_problems]
    return (status([f for f in res["findings"] if not is_rt(f) and not is_project(f) and not is_cov(f) and not is_breaking(f)],
                   other_problems),
            status([f for f in res["findings"] if is_rt(f)], rt_problems),
            status([f for f in res["findings"] if is_project(f)], prj_problems),
            status([f for f in res["findings"] if is_cov(f)], cov_problems))


def step_breaking(root: Path, args) -> tuple[str, str]:
    """API-11, stage framework.breaking: the specs against the merge base. NOT RUN is never a pass; it is an error only
    when the config lists the stage in required_stages (the gate says so in its problems)."""
    if args.spec:
        return NOT_RUN, "--spec checks one file; run without --spec to compare the specs with the merge base (API-11)"
    run_file = root / "findings" / engine.RUN_FILE
    if not run_file.exists():   # check.py stopped first: the spec line already says so, and nothing was compared
        return NOT_RUN, "check.py wrote no result, so no spec was compared with the merge base"
    try:
        cfg, _ = project_config.load_full(project_config.config_path(root))
        run_info = json.loads(run_file.read_text(encoding="utf-8"))
        res = gate.evaluate(root, cfg, root / "findings", dt.date.today())
    except Exception:  # noqa: BLE001
        return ERROR, "check.py left no result for the breaking-change stage: see the console output of this run"
    problems = [p for p in res["problems"] if BREAKING_STAGE in p]
    reason = (run_info.get("not_run") or {}).get(BREAKING_STAGE)
    if reason and not problems:
        return NOT_RUN, f"{reason}; API-11 is then left to the independent review"
    items = [f for f in res["findings"] if is_breaking(f)]
    if problems or any(f.get("engine_error") for f in items):
        return ERROR, problems[0] if problems else "the comparison could not run: see the console output and the report"
    summary = run_info.get("breaking") or {}
    detail = f"{summary['classification']} change" if summary.get("classification") else "compared"
    fails = sum(1 for f in items if f["status"] == "fail")
    if fails:
        return FAIL, f"{fails} unapproved breaking change(s) ({detail})"
    return PASS, f"{detail}; {summary.get('approved', 0)} approved" if summary else ""


def step_error_codes(specs: list[Path], root: Path, catalog: Path, has_command: bool = False) -> tuple[str, str]:
    """ERR-002 on the codes the specs declare (x-error-codes). With no code to read, this step checked nothing, so
    it says NOT RUN instead of PASS. The codes in the service's code are read by check.py (service.error_codes_command)."""
    found = [s for s in specs if s.is_file()]
    if not found:
        return NOT_APPLICABLE, "no spec file"
    try:
        declared = sum(len(check_error_codes.spec_codes(s)) for s in found)
    except Exception:  # noqa: BLE001 - an unreadable spec is reported by the spec step; let the command say more
        declared = -1
    if declared == 0 and not has_command:
        return NOT_RUN, ("the specs declare no error code (x-error-codes) and the config has no "
                         "service.error_codes_command: no error code was checked (ERR-002 is left to the independent review)")
    shared = STANDARDS / "errors" / "catalog.yaml"
    # Run inside api-standards itself (the samples): the default service catalog is the shared one, which holds no
    # business code. The samples' business codes are in the service template, docs/catalog.example.yaml.
    in_standards = catalog.resolve() == shared.resolve()
    if in_standards:
        catalog = STANDARDS / "docs" / "catalog.example.yaml"
    cmd = [sys.executable, STANDARDS / "scripts" / "check_error_codes.py", "--catalog", catalog,
           "--shared-catalog", shared]
    for s in found:
        cmd += ["--spec", s]
    status, note = verdict(run(cmd, root))
    if status == PASS and not has_command:
        note = "spec codes only: no service.error_codes_command, so the codes in the service's code were not read"
    if in_standards:
        note = f"{note}; " if note else ""
        note += "run in api-standards: business codes read from docs/catalog.example.yaml"
    return status, note


def step_migrations(root: Path, migrations: Path, config: Path) -> tuple[str, str]:
    """REL-002 on the SQL migrations. No directory, or no CREATE TABLE in it, is NOT RUN, never PASS."""
    if not migrations.is_dir():
        return NOT_RUN, (f"no directory {migrations.relative_to(root) if migrations.is_relative_to(root) else migrations}/: "
                         "pass --migrations <dir> if the SQL migrations live elsewhere (REL-002 audit columns are then "
                         "left to the independent review)")
    cmd = [sys.executable, STANDARDS / "scripts" / "check_migrations.py", "--dir", migrations, "--config", config]
    exempt = migrations / ".audit-exempt"
    if exempt.is_file():
        cmd += ["--exempt", exempt]
    code = run(cmd, root)
    if code == 3:
        return NOT_RUN, ("no CREATE TABLE in the .sql files: the schema lives elsewhere (an ORM?); REL-002 audit "
                         "columns are left to the independent review")
    if code == 2:
        return ERROR, "some tables could not be read or the config is invalid: see the console output"
    return verdict(code)


# ---------- main ----------

def exit_code(results: list[tuple[str, str, str]]) -> int:
    statuses = {status for _, status, _ in results}
    return 1 if FAIL in statuses else 2 if ERROR in statuses else 0


def layer_file(given: Path | None, root: Path, report_dir: Path, name: str) -> Path | None:
    """--probe / --review, or the file of that name in the report directory when it exists."""
    if given is not None:
        return given if given.is_absolute() else Path.cwd() / given
    default = root / report_dir / name
    return default if default.is_file() else None


def probe_line(cfg: dict, runtime_on: bool, probe_out: Path | None) -> tuple[str, str]:
    """How runtime.probe_command ended, for the summary. Never part of the exit code: the probes are a report layer."""
    if not cfg["runtime"]["probe_command"]:
        return NOT_APPLICABLE, "no runtime.probe_command in the config"
    if probe_out is None:
        return NOT_RUN, "--no-report or --probe: the probes write the report's probe layer"
    if not runtime_on:
        return NOT_RUN, "needs a running instance: runtime.base_url or --runtime-url"
    status_file = probe_out.parent / "probe-run.json"
    if not status_file.is_file():
        return NOT_RUN, "base.runtime did not reach the probes (it could not start or reach the instance)"
    st = json.loads(status_file.read_text(encoding="utf-8"))
    if not st.get("written"):
        return ERROR, f"no probe result: {st.get('note', '')}"
    try:
        res = json.loads(probe_out.read_text(encoding="utf-8")).get("results", [])
    except ValueError:
        return ERROR, f"{probe_out.name} is not JSON"
    failed = sum(1 for r in res if r.get("kind") == "fail")
    return "INFO", (f"{len(res)} checks, {failed} failed; shown in the report, the exit code is the gate's"
                    + (f" (the command exited {st['exit']})" if st.get("exit") not in (0, None) else ""))


def write_report(root: Path, cfg: dict, results: list, code: int, report_dir: Path, specs: list,
                 probe: Path | None = None, review: Path | None = None) -> None:
    """A report problem is a warning: the verdict was decided before and must not change."""
    try:
        model = report.build(root, cfg, results, code, root / "findings", specs,
                             probe=layer_file(probe, root, report_dir, report.PROBE_FILE),
                             review=layer_file(review, root, report_dir, report.REVIEW_FILE))
        line = trend.report_line(model, root / report_dir / trend.HISTORY_FILE)
        if line:
            model["trend"] = line
        model["dir"] = report_dir.as_posix()
        md, _ = report.write(root / report_dir, model)
        print(f"Report: {md.relative_to(root) if md.is_relative_to(root) else md}")
    except Exception as e:
        print(f"warning: the report could not be written: {e}", file=sys.stderr)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--root", type=Path, default=Path("."), help="service repo root (default: current directory)")
    ap.add_argument("--spec", action="append", default=[], help="spec file, repeatable; default: 'specs' of the config")
    ap.add_argument("--runtime-url", metavar="URL",
                    help="base URL of a running, disposable instance of the service; overrides runtime.base_url")
    ap.add_argument("--migrations", default="migrations", help="migrations directory (default: migrations)")
    ap.add_argument("--report-dir", type=Path,
                    help="where report.html and report.json are written (default: api-standards/out, or "
                         f"{report.DEFAULT_DIR} in a service without api-standards/config.yaml)")
    ap.add_argument("--no-report", action="store_true", help="do not write the report")
    ap.add_argument("--probe", type=Path, help=f"probe result to show in the report (default: <report dir>/{report.PROBE_FILE} "
                    "when it exists); never changes the exit code")
    ap.add_argument("--review", type=Path, help=f"independent review result to show in the report (default: <report dir>/"
                    f"{report.REVIEW_FILE} when it exists); never changes the exit code")
    args = ap.parse_args(argv)

    root = args.root.resolve()
    args.report_dir = args.report_dir or project_config.output_dir(root)
    try:
        config = project_config.config_path(root)
        cfg, _ = project_config.load_full(config)
    except project_config.ConfigError as e:
        print(f"api-standards config error: {e}", file=sys.stderr)
        return 2
    specs = [root / s for s in args.spec] if args.spec else [root / s["path"] for s in cfg["specs"]]

    runtime_on = bool(args.runtime_url or cfg["runtime"]["base_url"])
    print("\n=== spec" + (" + runtime" if runtime_on else "") + (" + project rules" if cfg.get("project_rules") else ""),
          flush=True)
    project_on = bool(cfg.get("project_rules"))
    coverage_on = bool(cfg["service"]["routes_command"])
    # runtime.probe_command writes the report's probe layer; not with --no-report, nor when --probe names another file
    probe_out = (None if args.no_report or args.probe or not cfg["runtime"]["probe_command"]
                 else (root / args.report_dir / report.PROBE_FILE).resolve())
    if probe_out is not None:
        (probe_out.parent / "probe-run.json").unlink(missing_ok=True)
    spec, rt, prj, cov = step_spec(root, args, runtime_on, project_on, coverage_on, probe_out)
    results = ([("spec", *spec), ("breaking", *step_breaking(root, args)), ("route coverage", *cov), ("runtime", *rt)]
               + ([("project rules", *prj)] if project_on or prj[0] == ERROR else []))
    steps = [
        ("error codes", lambda: step_error_codes(specs, root, root / cfg["paths"]["catalog"],
                                                 bool(cfg["service"]["error_codes_command"]))),
        ("migrations", lambda: step_migrations(root, root / args.migrations, config)),
    ]
    for name, step in steps:
        print(f"\n=== {name}", flush=True)
        results.append((name, *step()))

    print("\n=== summary")
    for name, status, note in results:
        print(f"{status:8} {name:14} {note}".rstrip())
    probe = probe_line(cfg, runtime_on, probe_out)
    if probe[0] != NOT_APPLICABLE:
        print(f"{probe[0]:8} {'probes':14} {probe[1]}".rstrip())
    print("\nThis command does not read the handler code or run the project's tests"
          + ("." if runtime_on else ", and it did not call a running instance of the API."))
    code = exit_code(results)
    print(f"\nResult: {('PASS', 'FAIL', 'INCOMPLETE')[code]} (exit {code})")
    if not args.no_report:
        write_report(root, cfg, results, code, args.report_dir, specs, args.probe, args.review)
    return code


if __name__ == "__main__":
    sys.exit(main())
