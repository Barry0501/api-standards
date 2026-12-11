#!/usr/bin/env python3
"""api-standards tier 1: check a service's API contract against the conventions.

Run from the service repo root, with a checkout of api-standards at the version the service declares:

    python3 <api-standards>/scripts/check.py                       # stages 0-2 + gate
    python3 <api-standards>/scripts/check.py --format json         # for AI agents and CI
    python3 <api-standards>/scripts/check.py --emit-only           # write findings/, no verdict (framework: make verify)
    python3 <api-standards>/scripts/check.py --spec /tmp/draft.yaml --stage spec      # any spec, no config needed
    python3 <api-standards>/scripts/check.py --spec public=api/public.yaml --spec admin=api/admin.yaml
    python3 <api-standards>/scripts/check.py --runtime-url http://localhost:8000   # also probe a running instance

Stages, each writing findings/<stage>.jsonl:
    base.preflight  every spec exists and is readable YAML (GEN-001)
    base.spec       Spectral: OpenAPI structure + the conventions ruleset, per spec; plus the canary
    base.copies     managed copies: api/common.yaml (GEN-002), AGENTS.md, PR template, CODEOWNERS (ENG-003)
    base.catalog    error codes: spec + service code vs the shared and the service catalog, and vs the catalog
                    at the merge base with base_branch (ERR-002, ERR-003)
    base.runtime    a running, disposable instance of the service, probed with requests generated from the spec
                    (RES-006, STS-003, ERR-004, ERR-005); plus its canary. Runs when runtime.base_url is set or
                    --runtime-url is given; list it in required_stages to make it mandatory

Exit code: 0 pass, 1 violations, 2 configuration or tool error.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import toolchain  # noqa: E402

if __name__ == "__main__":
    toolchain.reexec_in_venv(__file__)

import argparse  # noqa: E402
import datetime as dt  # noqa: E402
import io  # noqa: E402
import json  # noqa: E402
import os  # noqa: E402
import re  # noqa: E402
import shutil  # noqa: E402
import signal  # noqa: E402
import subprocess  # noqa: E402
import tarfile  # noqa: E402
import tempfile  # noqa: E402
import time  # noqa: E402
import traceback  # noqa: E402

import yaml  # noqa: E402

import check_error_codes  # noqa: E402
import engine  # noqa: E402
import gate  # noqa: E402
import project_config  # noqa: E402
import resolve_spec  # noqa: E402
import run_tool  # noqa: E402
import runtime_canary  # noqa: E402
import runtime_check  # noqa: E402
import sync_copies  # noqa: E402

STANDARDS = toolchain.STANDARDS
STAGES = ("spec", "copies", "catalog", "runtime")
DEFAULT_STAGES = ("spec", "copies", "catalog")   # runtime joins them when a base URL is known
CANARY_SPEC = STANDARDS / "examples" / "bad.openapi.yaml"
CANARY_EXPECTED = STANDARDS / "examples" / "bad.expected-rules.txt"


class Ctx:
    """Everything a stage needs; built once per run."""

    def __init__(self, root: Path, cfg: dict, specs: list[dict], work: Path, runtime_url: str | None = None):
        self.root = root
        self.runtime_url = runtime_url
        self.cfg = cfg
        self.specs = specs          # [{name, path (Path, absolute), rel (str)}]
        self.work = work            # temporary directory for this run
        self.notes: list[str] = []
        self.registry = engine.load_registry()
        self._base = None           # cached base-branch resolution
        self.specs_ok: list[dict] = []

    def rel(self, p) -> str:
        p = Path(p)
        try:
            return str(p.resolve().relative_to(self.root))
        except ValueError:
            return str(p)


# ---------- spec selection (§4.1) ----------

def parse_cli_specs(values: list[str]) -> list[dict]:
    specs, names = [], set()
    for v in values:
        name, sep, path = v.partition("=")
        if not sep:
            path = v
            stem = re.sub(r"[^a-z0-9_-]+", "-", Path(v).stem.lower()).strip("-") or "api"
            name = stem if stem[0].isalpha() else f"s-{stem}"
            if name in names:
                i = 2
                while f"{name}-{i}" in names:
                    i += 1
                name = f"{name}-{i}"
        specs.append({"name": name, "path": path})
        names.add(name)
    return project_config.validate_specs(specs)


# ---------- git ----------

def git(ctx: Ctx, *args, binary=False):
    return subprocess.run(["git", "-C", str(ctx.root), *args], capture_output=True, text=not binary)


def base_ref(ctx: Ctx) -> tuple[str | None, str | None]:
    """(ref to compare with, None) or (None, reason). reason 'not-git' means: skip with a note (§3.1)."""
    if ctx._base is not None:
        return ctx._base
    if shutil.which("git") is None or git(ctx, "rev-parse", "--is-inside-work-tree").returncode != 0:
        ctx._base = (None, "not-git")
        return ctx._base
    branch = ctx.cfg["base_branch"]

    def resolve():
        for cand in (branch, f"origin/{branch}"):
            if git(ctx, "rev-parse", "--verify", "--quiet", f"{cand}^{{commit}}").returncode == 0:
                return cand
        return None

    ref = resolve()
    if ref is None and git(ctx, "remote").stdout.split():
        git(ctx, "fetch", "--quiet", "origin", branch)
        ref = resolve()
        if ref is None and git(ctx, "rev-parse", "--verify", "--quiet", "FETCH_HEAD^{commit}").returncode == 0:
            ref = "FETCH_HEAD"
    if ref is None:
        ctx._base = (None, f"base_branch '{branch}' cannot be resolved in this git repo (tried {branch}, origin/{branch}, "
                           f"and one git fetch); set base_branch in api-standards.config.yaml or fetch the branch")
        return ctx._base
    mb = git(ctx, "merge-base", "HEAD", ref)
    sha = mb.stdout.strip() if mb.returncode == 0 and mb.stdout.strip() else git(ctx, "rev-parse", ref).stdout.strip()
    ctx._base = (sha, None)
    return ctx._base


def base_failure(ctx: Ctx, why: str) -> list[dict]:
    """ENG-001 for an unresolvable base branch, reported by the first stage that needs it only."""
    if getattr(ctx, "_base_reported", False):
        return []
    ctx._base_reported = True
    return [engine.engine_failure("git", why)]


def base_tree(ctx: Ctx, sha: str) -> Path:
    """The repo at the base commit, extracted once into the work dir."""
    dest = ctx.work / f"base-{sha[:12]}"
    if dest.exists():
        return dest
    top = Path(git(ctx, "rev-parse", "--show-toplevel").stdout.strip())
    p = git(ctx, "archive", "--format=tar", sha, binary=True)
    if p.returncode != 0:
        raise run_tool.ToolFailure(f"git archive {sha} failed: {p.stderr.decode(errors='replace')[-500:]}")
    dest.mkdir(parents=True)
    with tarfile.open(fileobj=io.BytesIO(p.stdout)) as tar:
        tar.extractall(dest, filter="data")
    # paths below are relative to the service root, which may be a subdirectory of the git top level
    sub = ctx.root.resolve().relative_to(top.resolve())
    return dest / sub


# ---------- stage 0: preflight ----------

def stage_preflight(ctx: Ctx) -> list[dict]:
    out = []
    usable = []
    for s in ctx.specs:
        loc = s["rel"]
        if not s["path"].is_file():
            out.append(engine.finding("GEN-001", "api-standards", "spec-missing", s["name"], f"{s['name']}:",
                                      loc, f"spec '{s['name']}' not found at {loc}: the OpenAPI spec is written before the code"))
            continue
        try:
            doc = yaml.safe_load(s["path"].read_text(encoding="utf-8"))
        except (yaml.YAMLError, UnicodeDecodeError) as e:
            out.append(engine.finding("GEN-001", "api-standards", "spec-unreadable", s["name"], f"{s['name']}:",
                                      loc, f"spec '{s['name']}' is not readable YAML: {str(e).splitlines()[0]}"))
            continue
        if not isinstance(doc, dict) or "openapi" not in doc:
            out.append(engine.finding("GEN-001", "api-standards", "spec-not-openapi", s["name"], f"{s['name']}:",
                                      loc, f"spec '{s['name']}' ({loc}) has no 'openapi' field: it is not an OpenAPI document"))
            continue
        usable.append(s)
    ctx.specs_ok = usable
    return out


# ---------- stage 1: spec (Spectral) ----------

def spectral_findings(ctx: Ctx, spec_name: str, spec_path: Path, ruleset: Path, label: str) -> list[dict]:
    out_file = ctx.work / f"spectral-{spec_name}-{label}.json"
    cmd = [str(toolchain.spectral_bin()), "lint", str(spec_path), "--ruleset", str(ruleset),
           "--format", "json", "--output", str(out_file), "--fail-severity", "hint", "--quiet"]
    code, results = run_tool.run("spectral", cmd, valid_exits={0, 1}, output=out_file, cwd=ctx.root)
    if not isinstance(results, list):
        raise run_tool.ToolFailure(f"spectral: expected a JSON list, got {type(results).__name__}")
    if (code == 0) != (len(results) == 0):
        raise run_tool.ToolFailure(f"spectral exited {code} with {len(results)} result(s): exit code and output disagree")
    out = []
    for r in results:
        tool_id = str(r.get("code", ""))
        rng = (r.get("range") or {}).get("start") or {}
        loc = f"{ctx.rel(r.get('source') or spec_path)}:{int(rng.get('line', 0)) + 1}:{int(rng.get('character', 0)) + 1}"
        target = engine.spec_target(spec_name, r.get("path") or [])
        rule = ctx.registry.map_tool_id("spectral", tool_id)
        if rule is None:
            out.append(engine.finding("ENG-001", "spectral", tool_id, spec_name, target, loc,
                                      f"Spectral result id '{tool_id}' is not in rules/registry.yaml tool_ids.spectral: "
                                      f"add it with its rule code. Message: {r.get('message')}"))
        else:
            out.append(engine.finding(rule, "spectral", tool_id, spec_name, target, loc, str(r.get("message", ""))))
    return out


def stage_spec(ctx: Ctx) -> list[dict]:
    toolchain.ensure_spectral()
    structure = STANDARDS / "spectral" / "oas-structure.yaml"
    project_rs = ctx.work / "ruleset.project.mjs"
    project_rs.write_text(project_config.ruleset_module(ctx.cfg, str(STANDARDS / "spectral" / "rules.mjs")),
                          encoding="utf-8")
    out = []
    for s in ctx.specs_ok:
        for label, rs in (("structure", structure), ("conventions", project_rs)):
            try:
                out += spectral_findings(ctx, s["name"], s["path"], rs, label)
            except run_tool.ToolFailure as e:
                out.append(engine.engine_failure("spectral", str(e), s["name"], s["rel"]))
    out += canary(ctx)
    return out


def canary(ctx: Ctx) -> list[dict]:
    """§8.3: the known-bad spec must fail through the same Spectral → findings → gate chain, with exactly the
    expected rule codes. Otherwise the chain is broken and nothing it says can be trusted (ENG-001)."""
    expected = {l.split("#")[0].strip() for l in CANARY_EXPECTED.read_text(encoding="utf-8").splitlines()} - {""}
    found = []
    try:
        for label, rs in (("structure", STANDARDS / "spectral" / "oas-structure.yaml"),
                          ("conventions", STANDARDS / "spectral" / "ruleset.mjs")):
            found += spectral_findings(ctx, "canary", CANARY_SPEC, rs, f"canary-{label}")
    except run_tool.ToolFailure as e:
        return [engine.engine_failure("canary", f"canary run failed: {e}")]
    got = {f["rule"] for f in found}
    verdict = gate.judge(found, ctx.registry, {}, dt.date.today())
    problems = []
    if got != expected:
        missing, extra = sorted(expected - got), sorted(got - expected)
        problems.append(f"rule codes differ from {ctx.rel(CANARY_EXPECTED)}: missing {missing or '-'}, unexpected {extra or '-'}")
    if not any(v["status"] == "fail" for v in verdict):
        problems.append("the gate does not fail the known-bad spec")
    if problems:
        return [engine.engine_failure("canary", f"canary {ctx.rel(CANARY_SPEC)}: " + "; ".join(problems))]
    return []


# ---------- stage 1: managed copies ----------

def stage_copies(ctx: Ctx) -> list[dict]:
    ref = ctx.cfg["standards_version"] or toolchain.version()
    repo = ctx.cfg["standards_repo"]
    root = ctx.root
    agents = sync_copies.first_existing(root, ["AGENTS.md", "CLAUDE.md"])
    template = sync_copies.first_existing(root, [".github/pull_request_template.md", ".github/PULL_REQUEST_TEMPLATE.md",
                                                 "pull_request_template.md", "docs/pull_request_template.md"])
    codeowners = sync_copies.first_existing(root, [".github/CODEOWNERS", "CODEOWNERS", "docs/CODEOWNERS"])
    common = root / ctx.cfg["paths"]["common_schema"]
    checks = [
        ("GEN-002", "common-schema", common,
         sync_copies.exact("shared schemas", STANDARDS / "schemas/v1/common.yaml", common, ref, False)),
        ("ENG-003", "agents-md", agents,
         sync_copies.managed_block("guide for AI agents and developers", STANDARDS / "AGENTS.md", agents, repo, ref, False)),
        ("ENG-003", "pr-template", template,
         sync_copies.managed_block("PR checklist", STANDARDS / "docs/pull_request_template.md", template, repo, ref, False)),
        ("ENG-003", "codeowners", codeowners,
         sync_copies.protected_paths("review gate", STANDARDS / "docs/CODEOWNERS.example", codeowners, repo, ref, False,
                                     [s["rel"] for s in ctx.specs if not Path(s["rel"]).is_absolute()])),
    ]
    fix = (f"to fix: python3 {STANDARDS}/scripts/sync_copies.py --write --repo {repo} --ref {ref}, "
           "then review and commit")
    out = []
    for rule, tool_id, path, problems in checks:
        for p in problems:
            msg = p.removeprefix("GEN-002: ")
            out.append(engine.finding(rule, "sync_copies", tool_id, None, f"src:{ctx.rel(path)}", ctx.rel(path),
                                      f"{msg}; {fix}"))
    return out


# ---------- stage 2: error code catalog ----------

def stage_catalog(ctx: Ctx) -> list[dict]:
    shared = check_error_codes.load_catalog(STANDARDS / "errors" / "catalog.yaml")
    own_rel = ctx.cfg["paths"]["catalog"]
    try:
        own = check_error_codes.load_catalog(ctx.root / own_rel)
    except yaml.YAMLError as e:
        return [engine.finding("ERR-002", "api-standards", "catalog-unreadable", None, "catalog:", own_rel,
                               f"{own_rel} is not valid YAML: {str(e).splitlines()[0]}")]
    out = []
    used: list[check_error_codes.Usage] = []
    for s in ctx.specs_ok:
        resolve_spec._cache.clear()
        try:
            doc = resolve_spec.resolve(resolve_spec.load(s["path"]), s["path"])
        except Exception as e:  # a broken $ref is GEN-001, reported by base.spec; still read the root file
            ctx.notes.append(f"base.catalog: could not resolve $ref in {s['rel']} ({e}); reading the root file only")
            doc = resolve_spec.load(s["path"])
        for code, path in check_error_codes.walk_codes(doc):
            used.append(check_error_codes.Usage(code, s["rel"], engine.spec_target(s["name"], path)))

    cmd = ctx.cfg["service"]["error_codes_command"]
    if cmd:
        try:
            _, data = run_tool.run("error_codes_command", cmd, valid_exits={0}, cwd=ctx.root, shell=True)
            if not isinstance(data, list) or not all(isinstance(d, dict) and isinstance(d.get("code"), str) for d in data):
                raise run_tool.ToolFailure('error_codes_command must print a JSON list of {"code": ..., "location": ...}')
            for d in data:
                loc = str(d.get("location") or "")
                file = loc.rsplit(":", 1)[0] if re.search(r":\d+$", loc) else loc
                used.append(check_error_codes.Usage(d["code"], loc or "(service code)", f"src:{file}"))
        except run_tool.ToolFailure as e:
            out.append(engine.engine_failure("error_codes_command", str(e)))
    else:
        print("api-standards: no service.error_codes_command in the config: ERR-002 is checked on the spec and "
              "the catalog only, not on the service's code", file=sys.stderr)

    base = None
    sha, why = base_ref(ctx)
    if sha is not None:
        try:
            base_file = base_tree(ctx, sha) / own_rel
            base = check_error_codes.load_catalog(base_file) if base_file.exists() else {}
        except (run_tool.ToolFailure, yaml.YAMLError) as e:
            out.append(engine.engine_failure("git", f"reading {own_rel} at {sha[:12]}: {e}"))
    elif why == "not-git":
        ctx.notes.append("base.catalog: not a git repo, so ERR-003 (released codes are kept) is not compared")
    else:
        out += base_failure(ctx, why)

    notes: list[str] = []
    for p in check_error_codes.check(shared, own, own_rel, used, base, notes):
        out.append(engine.finding(p.rule, "api-standards", p.rule.lower(), None if p.target.startswith(("catalog:", "src:")) else p.target.split(":")[0],
                                  p.target, p.location, p.message))
    ctx.notes += [f"base.catalog: {n}" for n in notes]
    return out


# ---------- stage 3: runtime ----------

def resolved(path: Path) -> dict:
    resolve_spec._cache.clear()
    return resolve_spec.resolve(resolve_spec.load(path), path)


def runtime_canary_check() -> list[dict]:
    """The runtime checks must find exactly the planted faults of the fake service (runtime_canary.py); otherwise
    nothing they say can be trusted (ENG-001)."""
    doc = resolved(STANDARDS / "examples" / "orders.openapi.yaml")
    with runtime_canary.FakeService(doc, runtime_canary.FAULTS) as url:
        found, _ = runtime_check.check_spec(doc, "canary", runtime_check.Client(url, None, None, 10), {})
    got = {f["rule"] for f in found}
    if got != runtime_canary.CANARY_RULES:
        missing, extra = sorted(runtime_canary.CANARY_RULES - got), sorted(got - runtime_canary.CANARY_RULES)
        return [engine.engine_failure("runtime-canary", f"the runtime checks against the faulty fake service found "
                                      f"different rules: missing {missing or '-'}, unexpected {extra or '-'}")]
    return []


def start_service(ctx: Ctx, client) -> subprocess.Popen:
    """runtime.start_command, in its own process group, until the base URL accepts connections."""
    rt = ctx.cfg["runtime"]
    log = ctx.work / "runtime-service.log"
    with open(log, "wb") as fh:
        proc = subprocess.Popen(rt["start_command"], shell=True, cwd=ctx.root, stdout=fh, stderr=subprocess.STDOUT,
                                start_new_session=True)
    deadline = time.monotonic() + float(rt["start_timeout_seconds"])
    while True:
        try:
            runtime_check.preflight(client)
            return proc
        except runtime_check.RuntimeConfigError:
            if proc.poll() is not None or time.monotonic() > deadline:
                stop_service(proc)
                tail = log.read_text(encoding="utf-8", errors="replace")[-800:].strip()
                why = f"exited with {proc.returncode}" if proc.returncode is not None else \
                    f"did not listen on {client.url('')} within {rt['start_timeout_seconds']} s"
                raise runtime_check.RuntimeConfigError(f"runtime.start_command {why}. Its last output: {tail or '(none)'}")
            time.sleep(0.5)


def stop_service(proc: subprocess.Popen) -> None:
    if proc.poll() is None:
        try:
            os.killpg(proc.pid, signal.SIGTERM)
            proc.wait(timeout=10)
        except (ProcessLookupError, subprocess.TimeoutExpired):
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass


def stage_runtime(ctx: Ctx) -> list[dict]:
    rt = ctx.cfg["runtime"]
    proc = None
    try:
        client = runtime_check.client_from_config(rt, ctx.runtime_url, os.environ)
        if rt["start_command"] and not ctx.runtime_url:
            proc = start_service(ctx, client)
        runtime_check.preflight(client)
    except runtime_check.RuntimeConfigError as e:
        return [engine.engine_failure(runtime_check.TOOL, str(e))]
    try:
        return probe_all(ctx, client)
    finally:
        if proc is not None:
            stop_service(proc)


def probe_all(ctx: Ctx, client) -> list[dict]:
    rt = ctx.cfg["runtime"]
    if not client.cookie:
        ctx.notes.append(f"base.runtime: no session in ${rt['cookie_env']}: requests are sent without a cookie")
    out = runtime_canary_check()
    for s in ctx.specs_ok:
        try:
            doc = resolved(s["path"])
        except Exception as e:  # a broken $ref is GEN-001, reported by base.spec
            out.append(engine.engine_failure(runtime_check.TOOL, f"cannot resolve $ref in {s['rel']}: {e}", s["name"], s["rel"]))
            continue
        found, notes = runtime_check.check_spec(doc, s["name"], client, rt["path_params"])
        out += found
        ctx.notes += notes
    return out


# ---------- main ----------

STAGE_FUNCS = {"spec": stage_spec, "copies": stage_copies, "catalog": stage_catalog, "runtime": stage_runtime}


def run_stage(ctx: Ctx, name: str, func) -> list[dict]:
    """A stage always produces its findings file; an unexpected error becomes ENG-001, never a silent pass."""
    try:
        return func(ctx)
    except toolchain.ToolchainError:
        raise
    except Exception as e:  # noqa: BLE001
        tb = traceback.format_exc().strip().splitlines()[-3:]
        return [engine.engine_failure(f"base.{name}", f"stage crashed: {e} | {' | '.join(tb)}")]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--root", type=Path, default=Path("."), help="service repo root (default: current directory)")
    ap.add_argument("--config", type=Path, help="default: <root>/api-standards.config.yaml")
    ap.add_argument("--spec", action="append", default=[], metavar="[NAME=]PATH",
                    help="spec to check, repeatable; replaces 'specs' of the config")
    ap.add_argument("--stage", action="append", choices=STAGES, default=[],
                    help="run only these stages (preflight always runs); the verdict is then partial")
    ap.add_argument("--runtime-url", metavar="URL",
                    help="base URL of a running, disposable instance (overrides runtime.base_url); adds base.runtime")
    ap.add_argument("--emit-only", action="store_true", help="write findings/ and stop, without a verdict")
    ap.add_argument("--findings-dir", type=Path, help="default: <root>/findings (emptied at the start)")
    ap.add_argument("--format", choices=("text", "json"), default="text")
    args = ap.parse_args()

    root = args.root.resolve()
    config_path = args.config or root / project_config.DEFAULT_PATH
    try:
        cfg, source = project_config.load_full(config_path)
        if args.spec:
            cfg["specs"] = parse_cli_specs(args.spec)
    except project_config.ConfigError as e:
        print(f"api-standards config error: {e}", file=sys.stderr)
        return 2

    mine = toolchain.version()
    if cfg["standards_version"] is None:
        why = "no config file" if source == "defaults" else "config version 1; move to version 2"
        print(f"api-standards: {why}, so standards_version is not declared; checking with {mine}", file=sys.stderr)
    elif cfg["standards_version"] != mine:
        print(f"api-standards version mismatch: the service declares standards_version {cfg['standards_version']} "
              f"in {config_path}, but this checkout is {mine}.\n"
              f"  Check out the declared version:  git -C {STANDARDS} checkout {cfg['standards_version']}\n"
              f"  or, to move the service to {mine}: set standards_version: {mine} and run sync_copies.py --write",
              file=sys.stderr)
        return 2

    try:
        toolchain.require_commands("node", "npm", "git")
        toolchain.ensure_python()
    except toolchain.ToolchainError as e:
        print(f"api-standards: tool error: {e}", file=sys.stderr)
        return 2

    findings_dir = (args.findings_dir or root / "findings").resolve()
    findings_dir.mkdir(parents=True, exist_ok=True)
    for old in list(findings_dir.glob("*.jsonl")) + [findings_dir / engine.RUN_FILE]:
        if old.exists():
            old.unlink()

    specs = []
    for s in cfg["specs"]:
        p = (root / s["path"]).resolve() if not Path(s["path"]).is_absolute() else Path(s["path"])
        specs.append({**s, "path": p, "rel": str(p.relative_to(root)) if p.is_relative_to(root) else str(p)})

    runtime_on = bool(args.runtime_url or cfg["runtime"]["base_url"])
    defaults = DEFAULT_STAGES + (("runtime",) if runtime_on else ())
    selected = [st for st in STAGES if (st in args.stage if args.stage else st in defaults)]
    with tempfile.TemporaryDirectory(prefix="api-standards-") as work:
        ctx = Ctx(root, cfg, specs, Path(work), args.runtime_url)
        ran = []
        try:
            stage_results = {"preflight": run_stage(ctx, "preflight", stage_preflight)}
            ran.append("base.preflight")
            for st in selected:
                stage_results[st] = run_stage(ctx, st, STAGE_FUNCS[st])
                ran.append(f"base.{st}")
        except toolchain.ToolchainError as e:
            print(f"api-standards: tool error: {e}", file=sys.stderr)
            return 2
        for st, found in stage_results.items():
            engine.write_findings(findings_dir / f"base.{st}.jsonl", found)

    run_info = {
        "standards_version": mine,
        "standards_repo": cfg["standards_repo"],
        "config": source,
        "specs": [{"name": s["name"], "path": s["rel"]} for s in specs],
        "stages": ran,
        "partial": bool(args.stage),
        "notes": ctx.notes,
    }
    (findings_dir / engine.RUN_FILE).write_text(json.dumps(run_info, indent=2) + "\n", encoding="utf-8")

    if args.emit_only:
        total = sum(len(v) for v in stage_results.values())
        print(f"api-standards {mine}: wrote {total} finding(s) for {', '.join(ran)} to {findings_dir}; "
              f"run gate.py for the verdict", file=sys.stderr)
        return 0

    res = gate.evaluate(root, cfg, findings_dir, dt.date.today(), run_info)
    print(json.dumps(res, ensure_ascii=False, indent=2, default=str) if args.format == "json" else gate.render_text(res))
    return res["exit_code"]


if __name__ == "__main__":
    sys.exit(main())
