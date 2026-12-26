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
    base.generate   only with `ontology` in the config, and then required: the ontology is valid (ONT-xxx), and the
                    specs generated from it are exactly what it gives and are listed under `specs` (GEN-001)
    base.spec       Spectral: OpenAPI structure + the conventions ruleset, per spec; plus the canary
    base.copies     managed copies: common.yaml (GEN-002), AGENTS.md, PR template, CODEOWNERS (ENG-003)
    base.catalog    error codes: spec + service code vs the shared and the service catalog, and vs the catalog
                    at the merge base with base_branch (ERR-002, ERR-003)
    framework.breaking  API-11: each spec against the same spec at the merge base (oasdiff, pinned in tools.lock); a breaking
                    change is a finding unless a new major version carries it or breaking-changes.yaml
                    approves it. Tier 2 code, run as a subprocess. Without a merge base or without oasdiff it is NOT RUN
                    (a note, and exit 2 when it is in required_stages), never a pass
    base.coverage   the routes the code serves (service.routes_command) vs the operations of the specs, both ways
                    (GEN-001). Runs when routes_command is set; without it nothing compares the code with the spec
    base.runtime    a running, disposable instance of the service, probed with requests generated from the spec
                    (RES-006, RES-007, STS-003, ERR-004, ERR-005, HDR-003, HDR-005, HDR-006, MTH-005, ERR-006); plus its canary. Runs when runtime.base_url is set or
                    --runtime-url is given; list it in required_stages to make it mandatory
    project.spec    the service's own Spectral ruleset (project_rules.spectral_ruleset), per spec; plus the witness:
                    project_rules.sample must pass tier 1 and the project ruleset (ENG-004 when not)
    project.<name>  each project_rules.checks command; it prints [{"rule", "target", "location", "message"}]
    (project stages run when project_rules is in the config, and are then required; docs/design.md section 11)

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
from route_match import (HTTP_METHODS, PARAM_SEGMENT, is_infra, norm_route, server_prefix,  # noqa: E402,F401
                         spec_operations)
import sync_copies  # noqa: E402

STANDARDS = toolchain.STANDARDS
STAGES = ("generate", "spec", "copies", "catalog", "breaking", "coverage", "runtime", "project")
DEFAULT_STAGES = ("spec", "copies", "catalog", "breaking")   # coverage joins them with routes_command, runtime with a base URL
STAGE_IDS = {"breaking": "framework.breaking"}   # every other stage is base.<name>


def stage_key(name: str) -> str:
    return STAGE_IDS.get(name) or (name if "." in name else f"base.{name}")


class NotRun(Exception):
    """A stage that cannot run here (no merge base, no oasdiff). It writes no findings file, so it is never a pass: the
    run says why, and the gate exits 2 when the stage is in required_stages."""

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason
CANARY_SPEC = STANDARDS / "examples" / "bad.openapi.yaml"
CANARY_EXPECTED = STANDARDS / "examples" / "bad.expected-rules.txt"


class Ctx:
    """Everything a stage needs; built once per run."""

    def __init__(self, root: Path, cfg: dict, specs: list[dict], work: Path, runtime_url: str | None = None,
                 registry: engine.Registry | None = None):
        self.root = root
        self.runtime_url = runtime_url
        self.cfg = cfg
        self.specs = specs          # [{name, path (Path, absolute), rel (str)}]
        self.work = work            # temporary directory for this run
        self.notes: list[str] = []
        self.registry = registry or engine.load_registry_for(cfg, root)
        self._base = None           # cached base-branch resolution
        self.specs_ok: list[dict] = []
        self.probe_out: Path | None = None   # --probe-out: where runtime.probe_command writes (local_check only)
        self.cli_specs = False               # --spec was given: the specs of the config are not the ones in use
        self.config_path: Path | None = None
        self.breaking: dict | None = None    # what stage framework.breaking found: classification, approvals, merge base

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
        git(ctx, "fetch", "--quiet", "--", "origin", branch)
        ref = resolve()
        if ref is None and git(ctx, "rev-parse", "--verify", "--quiet", "FETCH_HEAD^{commit}").returncode == 0:
            ref = "FETCH_HEAD"
    if ref is None:
        ctx._base = (None, f"base_branch '{branch}' cannot be resolved in this git repo (tried {branch}, origin/{branch}, "
                           f"and one git fetch); set base_branch in the config or fetch the branch")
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
        if not str(doc["openapi"]).startswith("3.1"):
            # Still usable: the other stages run, so one pass shows every other violation too.
            out.append(engine.finding("GEN-001", "api-standards", "spec-not-3.1", s["name"], f"{s['name']}:openapi",
                                      loc, f"spec '{s['name']}' ({loc}) is OpenAPI {doc['openapi']}: the conventions "
                                      "need OpenAPI 3.1 (set `openapi: 3.1.0`; 3.0 `nullable: true` becomes a "
                                      "`null` in `type`, `example` becomes `examples`)"))
        ops = sum(1 for item in resolve_spec.path_items(doc, s["path"]).values() if isinstance(item, dict)
                  for m in item if m in HTTP_METHODS)
        if not ops:
            # Every other stage would pass on it: Spectral has nothing to lint and the runtime nothing to probe.
            out.append(engine.finding("GEN-001", "api-standards", "spec-no-operations", s["name"], f"{s['name']}:paths",
                                      loc, f"spec '{s['name']}' ({loc}) has no operation under paths: it describes no "
                                      "API, so nothing in it can be checked"))
        usable.append(s)
    ctx.specs_ok = usable
    return out


# ---------- stage: generate (specs that come from an ontology) ----------

def tier2(script: str, *args) -> tuple[int, dict]:
    """Run a tier 2 command with --format json. Tier 1 never imports tier 2 (docs/design.md, section 12)."""
    p = subprocess.run([sys.executable, "-B", str(STANDARDS / script), *map(str, args), "--format", "json"],
                       capture_output=True, text=True, timeout=120)
    try:
        data = json.loads(p.stdout)
    except ValueError:
        data = None
    if p.returncode not in (0, 1, 2) or not isinstance(data, dict) or data.get("exit_code") != p.returncode:
        said = (p.stderr or p.stdout).strip()[-500:]
        raise run_tool.ToolFailure(f"{script} exited {p.returncode} without a usable result: {said}")
    return p.returncode, data


def stage_generate(ctx: Ctx) -> list[dict]:
    stage = "base.generate"
    src = ctx.root / ctx.cfg["ontology"]["dir"]
    if not src.is_dir():
        return [engine.engine_failure(stage, f"ontology.dir is {ctx.cfg['ontology']['dir']}, and there is no such directory")]
    try:
        config = ["--config", ctx.config_path] if ctx.config_path and Path(ctx.config_path).is_file() else []
        code, checked = tier2("ontology/check_ontology.py", src, *config)
        if code == 2:
            said = "; ".join(f["message"] for f in checked.get("findings") or []) or "no detail"
            return [engine.engine_failure(stage, f"the ontology could not be checked: {said}")]
        if code == 1:   # nothing is generated from an invalid ontology, so there is nothing to compare yet
            return [{**f, "location": f.get("location", "").replace(f"{ctx.root}/", "")} for f in checked["findings"]]
        code, data = tier2("generator/generate.py", "--service", ctx.root, "--config", ctx.config_path, "--check")
    except (run_tool.ToolFailure, subprocess.TimeoutExpired) as e:
        return [engine.engine_failure(stage, str(e))]
    if code == 2:
        return [engine.engine_failure(stage, f"the specs could not be generated: {data.get('error', 'no detail')}")]

    def found(kind: str, path: str, message: str) -> dict:
        rel = ctx.rel(path)
        return engine.finding("GEN-001", "api-standards", f"generated-{kind}", None, f"src:{rel}", rel, f"{rel} {message}")

    findings = [found(p["kind"], p["path"], p["message"]) for p in data["problems"]]
    if not ctx.cli_specs:
        listed = {s["path"].resolve() for s in ctx.specs}
        findings += [found("unlisted", f, "is generated from the ontology and is not listed under `specs` in the config, "
                           "so nothing else in this check would read it: add it")
                     for f in data["files"] if Path(f).resolve() not in listed]
    return findings


# ---------- stage: breaking (API-11, tier 2) ----------

def stage_breaking(ctx: Ctx) -> list[dict]:
    stage = "framework.breaking"
    sha, why = base_ref(ctx)
    if sha is None:
        raise NotRun("this is not a git repository, so there is no merge base to compare the specs with" if why == "not-git"
                     else why)
    try:
        oasdiff = toolchain.ensure_oasdiff()
    except toolchain.ToolchainError as e:
        raise NotRun(f"oasdiff is not available: {e}") from e
    try:
        base_root = base_tree(ctx, sha)
    except run_tool.ToolFailure as e:
        return [engine.engine_failure(stage, str(e))]
    approvals = ctx.cfg["paths"]["breaking_changes"]
    args = ["--root", ctx.root, "--base-root", base_root, "--oasdiff", oasdiff, "--approvals", approvals]
    for s in ctx.specs_ok:
        args += ["--spec", f"{s['name']}={s['rel']}"]
    for rel in base_spec_paths(ctx, base_root):
        args += ["--base-spec", rel]
    try:
        code, data = tier2("framework/check_breaking.py", *args)
    except (run_tool.ToolFailure, subprocess.TimeoutExpired) as e:
        return [engine.engine_failure(stage, str(e))]
    ctx.notes += [f"{stage}: {n}" for n in data.get("notes") or []]
    ctx.breaking = {"classification": data.get("classification"), "approved": len(data.get("approved") or []),
                    "base": sha}
    if code == 2:
        return [engine.engine_failure(stage, f"the breaking changes could not be compared: {data.get('error', 'no detail')}")]
    return data["findings"]


def base_spec_paths(ctx: Ctx, base_root: Path) -> list[str]:
    """The specs the service listed at the merge base, so a spec that was removed is not missed. When the config of the
    base cannot be read, the specs of this run are all there is."""
    mine = [s["rel"] for s in ctx.specs_ok]
    if ctx.cli_specs:
        return mine
    try:
        base_cfg = base_config(ctx, base_root)
    except project_config.ConfigError:
        ctx.notes.append("framework.breaking: the config at the merge base could not be read, so a removed spec is not seen")
        return mine
    return sorted(set(mine) | {s["path"] for s in base_cfg["specs"]}) if base_cfg else mine


def base_config(ctx: Ctx, base_root: Path) -> dict | None:
    """The config at the merge base, wherever the service kept it then: it may have moved its files since."""
    here = []
    if ctx.config_path and ctx.config_path.is_relative_to(ctx.root.resolve()):
        here = [ctx.config_path.relative_to(ctx.root.resolve())]
    for rel in here + [Path(project_config.FOLDER_CONFIG), Path(project_config.DEFAULT_PATH)]:
        if (base_root / rel).is_file():
            return project_config.load_full(base_root / rel)[0]
    return None


# ---------- stage 1: spec (Spectral) ----------

def spectral_findings(ctx: Ctx, spec_name: str, spec_path: Path, ruleset: Path, label: str,
                      tool: str = "spectral") -> list[dict]:
    """Spectral results as findings. tool "spectral" maps ids with rules/registry.yaml, "project-spectral" with the
    project's registry (tool_ids.spectral)."""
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
        rule = ctx.registry.map_tool_id(tool, tool_id)
        book = "rules/registry.yaml" if tool == "spectral" else (ctx.cfg.get("project_rules") or {}).get("registry")
        if rule is None:
            out.append(engine.finding("ENG-001", tool, tool_id, spec_name, target, loc,
                                      f"Spectral result id '{tool_id}' is not in {book} tool_ids.spectral: "
                                      f"add it with its rule code. Message: {r.get('message')}"))
        else:
            out.append(engine.finding(rule, tool, tool_id, spec_name, target, loc, str(r.get("message", ""))))
    return out


def conventions_ruleset(ctx: Ctx) -> Path:
    """The conventions ruleset with this service's config applied (plural_allowlist, session cookie name)."""
    path = ctx.work / "ruleset.project.mjs"
    if not path.exists():
        path.write_text(project_config.ruleset_module(ctx.cfg, str(STANDARDS / "spectral" / "rules.mjs")),
                        encoding="utf-8")
    return path


def stage_spec(ctx: Ctx) -> list[dict]:
    toolchain.ensure_spectral()
    structure = STANDARDS / "spectral" / "oas-structure.yaml"
    project_rs = conventions_ruleset(ctx)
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
    verdict = gate.judge(found, ctx.registry, [], dt.date.today())
    problems = []
    if got != expected:
        missing, extra = sorted(expected - got), sorted(got - expected)
        problems.append(f"rule codes differ from {ctx.rel(CANARY_EXPECTED)}: missing {missing or '-'}, unexpected {extra or '-'}")
    if not any(v["status"] == "fail" for v in verdict):
        problems.append("the gate does not fail the known-bad spec")
    if problems:
        return [engine.engine_failure("canary", f"canary {ctx.rel(CANARY_SPEC)}: " + "; ".join(problems))]
    return []


# ---------- project stages (docs/design.md, section 11) ----------

def stage_project_spec(ctx: Ctx) -> list[dict]:
    """The service's own Spectral ruleset on every spec, then the witness and the canary."""
    toolchain.ensure_spectral()
    pr = ctx.cfg["project_rules"]
    ruleset = ctx.root / pr["spectral_ruleset"]
    if not ruleset.is_file():
        return [engine.engine_failure("project-spectral", f"project_rules.spectral_ruleset {pr['spectral_ruleset']} "
                                      "does not exist")]
    out = []
    for s in ctx.specs_ok:
        try:
            out += spectral_findings(ctx, s["name"], s["path"], ruleset, "project", tool="project-spectral")
        except run_tool.ToolFailure as e:
            out.append(engine.engine_failure("project-spectral", str(e), s["name"], s["rel"]))
    return out + witness(ctx, ruleset) + project_canary(ctx, ruleset)


def project_canary(ctx: Ctx, ruleset: Path) -> list[dict]:
    """project_rules.bad_sample must make the project ruleset report exactly the codes in bad_expected (every Group 1
    rule of the ruleset among them): proof that each rule still fires. Otherwise ENG-001, like the tier 1 canary."""
    pr = ctx.cfg["project_rules"]
    expected = engine._expected_codes(ctx.root / pr["bad_expected"], pr["bad_expected"])
    try:
        found = spectral_findings(ctx, "project-canary", ctx.root / pr["bad_sample"], ruleset, "project-canary",
                                  tool="project-spectral")
    except run_tool.ToolFailure as e:
        return [engine.engine_failure("project-canary", f"project canary run failed: {e}")]
    got = {f["rule"] for f in found}
    if got == expected:
        return []
    missing, extra = sorted(expected - got), sorted(got - expected)
    return [engine.engine_failure("project-canary", f"project canary {pr['bad_sample']}: the project ruleset reports "
                                  f"different codes from {pr['bad_expected']}: missing {missing or '-'} (a rule that no "
                                  f"longer fires), unexpected {extra or '-'}")]


def witness(ctx: Ctx, ruleset: Path) -> list[dict]:
    """project_rules.sample must pass tier 1 (structure + conventions with this config) and the project ruleset with
    no finding: an example that both rule books accept. Without one they contradict each other (ENG-004)."""
    pr = ctx.cfg["project_rules"]
    sample = ctx.root / pr["sample"]
    fix = ("write a sample both accept; if none can exist, a project rule contradicts tier 1: drop it, or propose "
           "the change to docs/rules.md (docs/design.md, section 11)")
    if not sample.is_file():
        return [engine.finding("ENG-004", "project-witness", "sample-missing", None, f"src:{pr['sample']}", pr["sample"],
                               f"project_rules.sample {pr['sample']} does not exist: {fix}")]
    found = []
    try:
        for label, rs, tool in (("structure", STANDARDS / "spectral" / "oas-structure.yaml", "spectral"),
                                ("conventions", conventions_ruleset(ctx), "spectral"),
                                ("project", ruleset, "project-spectral")):
            found += spectral_findings(ctx, "witness", sample, rs, f"witness-{label}", tool=tool)
    except run_tool.ToolFailure as e:
        return [engine.engine_failure("project-witness", f"witness run failed: {e}")]
    if not found:
        return []
    shown = "; ".join(f"{f['rule']} at {f['location']}: {f['message']}" for f in found[:5])
    more = f" (and {len(found) - 5} more)" if len(found) > 5 else ""
    return [engine.finding("ENG-004", "project-witness", "sample-fails", None, f"src:{pr['sample']}", pr["sample"],
                           f"the witness sample {pr['sample']} does not pass both tier 1 and the project rules: "
                           f"{shown}{more}. {fix}")]


def run_check_command(stage: str, command: str, allowed: set, root: Path, what: str = "the command") -> list[dict]:
    """A project check command's findings. Fail-closed: bad output, an unknown exit code or a rule the entry does
    not list is ENG-001."""
    try:
        code, data = run_tool.run(stage, command, valid_exits={0, 1}, cwd=root, shell=True, empty_ok=False)
    except run_tool.ToolFailure as e:
        return [engine.engine_failure(stage, f"{what}: {e}. It must print a JSON list ([] when it finds nothing)")]
    if not isinstance(data, list):
        return [engine.engine_failure(stage, f"{stage}: {what} must print a JSON list of "
                                      '{"rule", "target", "location", "message"}')]
    if code == 1 and not data:
        return [engine.engine_failure(stage, f"{stage}: {what} exited 1 (violations) but reported none")]
    out = []
    for i, d in enumerate(data):
        ok = isinstance(d, dict) and all(isinstance(d.get(k), str) and d.get(k) for k in ("rule", "target", "message"))
        if not ok:
            out.append(engine.engine_failure(stage, f"{stage}: item {i} of {what} needs non-empty strings rule, target and "
                                             f"message, got {json.dumps(d)[:200]}"))
        elif d["rule"] not in allowed:
            out.append(engine.engine_failure(stage, f"{stage}: item {i} of {what} reports {d['rule']}, which this check "
                                             f"does not list in rules ({', '.join(sorted(allowed))})"))
        else:
            out.append(engine.finding(d["rule"], stage, "command", d.get("spec") if isinstance(d.get("spec"), str) else None,
                                      d["target"], str(d.get("location") or ""), d["message"]))
    return out


def stage_project_check(ctx: Ctx, check: dict) -> list[dict]:
    """One project_rules.checks command, after its canary: the same check on a known-bad fixture must report every
    Group 1 rule it covers, or nothing it says can be trusted (ENG-001)."""
    stage, allowed = check["stage"], set(check["rules"])
    if check.get("canary"):
        found = run_check_command(stage, check["canary"], allowed, ctx.root, "the canary")
        if any(f["rule"] == "ENG-001" for f in found):
            return found
        must = {r for r in allowed if ctx.registry.rules[r].group == 1}
        missing = sorted(must - {f["rule"] for f in found})
        if missing:
            return [engine.engine_failure(stage, f"{stage}: the canary did not report {', '.join(missing)}: a Group 1 "
                                          "rule of this check no longer fires")]
    return run_check_command(stage, check["command"], allowed, ctx.root)


def run_project(ctx: Ctx) -> dict[str, list[dict]]:
    """Every project stage, by stage id."""
    pr = ctx.cfg["project_rules"]
    out = {}
    if pr["spectral_ruleset"]:
        out[project_config.PROJECT_SPEC_STAGE] = run_stage(ctx, "project.spec", stage_project_spec)
    for c in pr["checks"]:
        out[c["stage"]] = run_stage(ctx, c["stage"], lambda ctx, c=c: stage_project_check(ctx, c))
    return out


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
    places = sync_copies.places_of(ctx.config_path, ctx.cfg)
    checks = [
        ("GEN-002", "common-schema", common,
         sync_copies.exact("shared schemas", STANDARDS / "schemas/v1/common.yaml", common, ref, False)),
        ("ENG-003", "agents-md", agents,
         sync_copies.managed_block("guide for AI agents and developers", STANDARDS / "AGENTS.md", agents, repo, ref, False)),
        ("ENG-003", "pr-template", template,
         sync_copies.managed_block("PR checklist", STANDARDS / "docs/pull_request_template.md", template, repo, ref, False)),
        ("ENG-003", "codeowners", codeowners,
         sync_copies.protected_paths("review gate", STANDARDS / "docs/CODEOWNERS.example", codeowners, repo, ref, False,
                                     [s["rel"] for s in ctx.specs if not Path(s["rel"]).is_absolute()],
                                     project_config.project_files(ctx.cfg), ctx.root, places)),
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
            if not data:
                # Every service returns at least the shared codes (NOT_FOUND, VALIDATION_FAILED...): an empty list
                # means the command found nothing to read, not that the code is clean.
                raise run_tool.ToolFailure("error_codes_command printed an empty list: it found no error code in the "
                                           "service's code, so ERR-002 checked nothing there; check what it scans")
            for d in data:
                loc = str(d.get("location") or "")
                file = loc.rsplit(":", 1)[0] if re.search(r":\d+$", loc) else loc
                used.append(check_error_codes.Usage(d["code"], loc or "(service code)", f"src:{file}"))
        except run_tool.ToolFailure as e:
            out.append(engine.engine_failure("error_codes_command", str(e)))
    else:
        ctx.notes.append("base.catalog: NOT RUN: ERR-002 on the service's code: no service.error_codes_command"
                         + ("" if used else "; and no spec declares x-error-codes, so ERR-002 checked no error code"))
        print("api-standards: no service.error_codes_command in the config: ERR-002 is checked on the spec and "
              "the catalog only, not on the service's code", file=sys.stderr)

    base = None
    sha, why = base_ref(ctx)
    if sha is not None:
        try:
            base_root = base_tree(ctx, sha)
            base_file = base_root / own_rel
            if not base_file.exists():   # the catalog may have been somewhere else then
                then = base_config(ctx, base_root)
                base_file = base_root / then["paths"]["catalog"] if then else base_file
            base = check_error_codes.load_catalog(base_file) if base_file.exists() else {}
        except (run_tool.ToolFailure, yaml.YAMLError, project_config.ConfigError) as e:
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


# ---------- stage: coverage (the routes the code serves vs the specs) ----------

def stage_coverage(ctx: Ctx) -> list[dict]:
    """GEN-001: every route the code serves is in a spec, and every spec operation is served. The routes come from
    service.routes_command, which prints [{"method": "GET", "path": "/v1/orders/{order_id}", "location": "..."}]
    with full paths (as the client calls them); ':id' and '{id}' placeholders are both accepted."""
    cmd = ctx.cfg["service"]["routes_command"]
    stage = "base.coverage"
    try:
        _, data = run_tool.run("routes_command", cmd, valid_exits={0}, cwd=ctx.root, shell=True, empty_ok=False)
    except run_tool.ToolFailure as e:
        return [engine.engine_failure(stage, f"{e}. routes_command must print a JSON list of "
                                      '{"method", "path", "location"}')]
    if not isinstance(data, list) or not data or not all(
            isinstance(d, dict) and isinstance(d.get("method"), str) and isinstance(d.get("path"), str) for d in data):
        return [engine.engine_failure(stage, 'routes_command must print a non-empty JSON list of {"method": "GET", '
                                      '"path": "/v1/orders/{order_id}", "location": "src/x.go:12"}')]
    infra = ctx.cfg["service"]["infra_routes"]
    ops = spec_operations(ctx.specs_ok)
    served = set()
    out = []
    for d in data:
        method, path = d["method"].upper(), norm_route(d["path"])
        if method in ("HEAD", "OPTIONS") or is_infra(method, d["path"], infra):
            continue
        served.add((method, path))
        if (method, path) not in ops:
            loc = str(d.get("location") or "")
            out.append(engine.finding("GEN-001", "api-standards", "route-not-in-spec", None, f"route:{method} {d['path']}",
                                      loc, f"{method} {d['path']} is served by the code"
                                      + (f" ({loc})" if loc else "") + " but is in no spec: write it in the spec "
                                      "(or list it in service.infra_routes if it is not a client API)"))
    for (method, path), (spec, target) in sorted(ops.items()):
        # HEAD/OPTIONS are compared on neither side: frameworks add them, and a spec that declares one fails MTH-001
        if method not in ("HEAD", "OPTIONS") and (method, path) not in served and not is_infra(method, path, infra):
            out.append(engine.finding("GEN-001", "api-standards", "spec-not-served", spec, target, "",
                                      f"{method} {path} is in the spec but routes_command does not list it: the code "
                                      "does not serve it, or serves it at another path or method"))
    excluded = len(data) - len(served)
    if not served:
        return [engine.engine_failure(stage, f"routes_command printed {len(data)} route(s) and service.infra_routes (or "
                                      "HEAD/OPTIONS) left none to compare: nothing was checked. infra_routes is for health, "
                                      "metrics and protocol endpoints, not the API")]
    ctx.notes.append(f"base.coverage: {len(served)} route(s) from the code ({excluded} left out as infra, HEAD or "
                     f"OPTIONS), {len(ops)} spec operation(s)")
    return out


# ---------- stage 3: runtime ----------

def resolved(path: Path) -> dict:
    resolve_spec._cache.clear()
    return resolve_spec.resolve(resolve_spec.load(path), path)


# What the faults both-credentials and cache must give on examples/auth.openapi.yaml: both on the GETs that need a
# session, no-store also on the token issuers and the other operations that need one, never on the browser login.
AUTH_CANARY = {("HDR-003", "paths./sessions/{session_id}.get"), ("HDR-003", "paths./tokens/{token_id}.get"),
               ("HDR-006", "paths./sessions/{session_id}.get"), ("HDR-006", "paths./tokens/{token_id}.get"),
               ("HDR-006", "paths./tokens.post"), ("HDR-006", "paths./token-refreshes.post")}


def runtime_canary_check() -> list[dict]:
    """The runtime checks must find exactly the planted faults of the fake service (runtime_canary.py). On one that
    checks credentials and whose operations accept different schemes, they must also get past the login of every GET,
    find nothing when it is correct, and find its faults on the right operations. Otherwise nothing they say can be
    trusted (ENG-001)."""
    doc = resolved(STANDARDS / "examples" / "orders.openapi.yaml")
    with runtime_canary.FakeService(doc, runtime_canary.FAULTS) as url:
        found, _ = runtime_check.check_spec(doc, "canary", runtime_check.Client(url, None, None, 10), {})
    got = {f["rule"] for f in found}
    if got != runtime_canary.CANARY_RULES:
        missing, extra = sorted(runtime_canary.CANARY_RULES - got), sorted(got - runtime_canary.CANARY_RULES)
        return [engine.engine_failure("runtime-canary", f"the runtime checks against the faulty fake service found "
                                      f"different rules: missing {missing or '-'}, unexpected {extra or '-'}")]
    doc, cookie, bearer = resolved(STANDARDS / "examples" / "auth.openapi.yaml"), "__Host-session=canary", "canary-token"
    service = runtime_canary.FakeService(doc, cookie=cookie, bearer=bearer)
    with service as url:
        found, _ = runtime_check.check_spec(doc, "canary", runtime_check.Client(url, None, cookie, 10, bearer), {})
    if found:
        return [engine.engine_failure("runtime-canary", "the runtime checks against the correct fake service that checks "
                                      f"credentials found {len(found)} problem(s), the first: {found[0]['message']}")]
    gets = {f"GET {path}" for path, item in doc["paths"].items() if "get" in item}
    if service.served != gets:
        return [engine.engine_failure("runtime-canary", "the runtime checks did not get past the login of "
                                      f"{sorted(gets - service.served)} with the right credentials")]
    with runtime_canary.FakeService(doc, ["both-credentials", "cache"], cookie=cookie, bearer=bearer) as url:
        found, _ = runtime_check.check_spec(doc, "canary", runtime_check.Client(url, None, cookie, 10, bearer), {})
    got = {(f["rule"], f["target"].partition(":")[2]) for f in found}
    if got != AUTH_CANARY:
        return [engine.engine_failure("runtime-canary", "the runtime checks against the faulty fake service that checks "
                                      f"credentials: missing {sorted(AUTH_CANARY - got) or '-'}, unexpected "
                                      f"{sorted(got - AUTH_CANARY) or '-'}")]
    # a service that looks at the values answers 401 to two stale ones: a violation too, not a probe that was stopped
    with runtime_canary.FakeService(doc, ["both-credentials"], cookie=cookie, bearer=bearer) as url:
        found, _ = runtime_check.check_spec(doc, "canary", runtime_check.Client(url, None, "__Host-session=old", 10, "old-token"), {})
    if len([f for f in found if f["rule"] == "HDR-003"]) != 2:
        return [engine.engine_failure("runtime-canary", "the runtime checks did not report a service that answers 401, not "
                                      "400, to two stale credentials sent together")]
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
                said = runtime_check.hide(log.read_text(encoding="utf-8", errors="replace"),
                                          runtime_check.secret_values(client.cookie, client.bearer))
                tail = said[-800:].strip()   # cut after hiding, which a cut could leave half a credential for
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
        if rt["login_command"]:
            runtime_check.login(client, rt, ctx.root, os.environ)
    except runtime_check.RuntimeConfigError as e:
        if proc is not None:
            stop_service(proc)
        return [engine.engine_failure(runtime_check.TOOL, str(e))]
    try:
        found = probe_all(ctx, client)
        if ctx.probe_out and rt["probe_command"]:
            run_probes(ctx, client)
        return found
    finally:
        if proc is not None:
            stop_service(proc)


PROBE_RUN_FILE = "probe-run.json"


def run_probes(ctx: Ctx, client) -> dict:
    """runtime.probe_command, while the instance is up: the service's own scenario probes (scripts/probe_lib.py). Their
    result is a layer of the report, never a finding: whatever they find or however they end, the gate is unchanged.
    The command gets the instance and the output file in the environment and writes (or appends to) that file.
    Writes probe-run.json next to the output: how the run ended, for the summary."""
    rt = ctx.cfg["runtime"]
    out = Path(ctx.probe_out)
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists():
        out.unlink()   # so a result of an earlier run is never shown as this run's
    env = {**os.environ, "API_STANDARDS_BASE_URL": client.url(client.prefix),
           "API_STANDARDS_ORIGIN": client.origin, "API_STANDARDS_PROBE_OUT": str(out)}
    log = out.parent / "probe-run.log"
    status = {"command": rt["probe_command"], "log": log.name}
    try:
        with open(log, "wb") as fh:
            done = subprocess.run(rt["probe_command"], shell=True, cwd=ctx.root, env=env, stdout=fh,
                                  stderr=subprocess.STDOUT, timeout=float(rt["probe_timeout_seconds"]))
        status["exit"] = done.returncode
    except subprocess.TimeoutExpired:
        status["exit"] = None
        status["note"] = f"stopped after {rt['probe_timeout_seconds']} s (runtime.probe_timeout_seconds)"
    status["written"] = out.is_file()
    if not status["written"]:
        status.setdefault("note", f"the command wrote no result to $API_STANDARDS_PROBE_OUT; see {log.name}")
        ctx.notes.append(f"base.runtime: runtime.probe_command produced no probe result; see {log}")
    (out.parent / PROBE_RUN_FILE).write_text(json.dumps(status), encoding="utf-8")
    return status


def probe_all(ctx: Ctx, client) -> list[dict]:
    rt = ctx.cfg["runtime"]
    if not (client.cookie or client.bearer):
        ctx.notes.append(f"base.runtime: no session (${rt.get('cookie_env')} and ${rt.get('bearer_env')} are empty and "
                         "there is no runtime.login_command): requests are sent without one")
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

STAGE_FUNCS = {"generate": stage_generate, "spec": stage_spec, "copies": stage_copies, "catalog": stage_catalog,
               "breaking": stage_breaking, "coverage": stage_coverage, "runtime": stage_runtime}


def run_stage(ctx: Ctx, name: str, func) -> list[dict]:
    """A stage always produces its findings file; an unexpected error becomes ENG-001, never a silent pass."""
    try:
        return func(ctx)
    except (toolchain.ToolchainError, NotRun):
        raise
    except Exception as e:  # noqa: BLE001
        tb = traceback.format_exc().strip().splitlines()[-3:]
        stage = stage_key(name)
        return [engine.engine_failure(stage, f"stage crashed: {e} | {' | '.join(tb)}")]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--root", type=Path, default=Path("."), help="service repo root (default: current directory)")
    ap.add_argument("--config", type=Path, help="default: <root>/api-standards/config.yaml, else api-standards.config.yaml")
    ap.add_argument("--spec", action="append", default=[], metavar="[NAME=]PATH",
                    help="spec to check, repeatable; replaces 'specs' of the config")
    ap.add_argument("--stage", action="append", choices=STAGES, default=[],
                    help="run only these stages (preflight always runs); the verdict is then partial")
    ap.add_argument("--runtime-url", metavar="URL",
                    help="base URL of a running, disposable instance (overrides runtime.base_url); adds base.runtime")
    ap.add_argument("--probe-out", type=Path, help="with base.runtime and runtime.probe_command: run the service's probes "
                    "while the instance is up and have them write here (local_check.py passes it; the gate is unchanged)")
    ap.add_argument("--emit-only", action="store_true", help="write findings/ and stop, without a verdict")
    ap.add_argument("--findings-dir", type=Path, help="default: <root>/findings (emptied at the start)")
    ap.add_argument("--format", choices=("text", "json"), default="text")
    args = ap.parse_args()

    root = args.root.resolve()
    try:
        config_path = args.config or project_config.config_path(root)
        cfg, source = project_config.load_full(config_path)
        if args.spec:
            cfg["specs"] = parse_cli_specs(args.spec)
    except project_config.ConfigError as e:
        print(f"api-standards config error: {e}", file=sys.stderr)
        return 2
    try:
        registry = engine.load_registry_for(cfg, root)
    except engine.ProjectRulesError as e:
        print(f"api-standards project rules error: {e}", file=sys.stderr)
        return 2
    if "project" in args.stage and not cfg["project_rules"]:
        print("api-standards: --stage project needs project_rules in the config", file=sys.stderr)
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

    if "generate" in args.stage and not cfg.get("ontology"):
        print("api-standards: --stage generate needs ontology in the config", file=sys.stderr)
        return 2
    runtime_on = bool(args.runtime_url or cfg["runtime"]["base_url"])
    coverage_on = bool(cfg["service"]["routes_command"])
    if "coverage" in args.stage and not coverage_on:
        print("api-standards: --stage coverage needs service.routes_command in the config", file=sys.stderr)
        return 2
    defaults = (DEFAULT_STAGES + (("generate",) if cfg.get("ontology") else ()) + (("coverage",) if coverage_on else ()) + (("runtime",) if runtime_on else ())
                + (("project",) if cfg["project_rules"] else ()))
    selected = [st for st in STAGES if (st in args.stage if args.stage else st in defaults)]
    with tempfile.TemporaryDirectory(prefix="api-standards-") as work:
        ctx = Ctx(root, cfg, specs, Path(work), args.runtime_url, registry)
        ctx.probe_out = args.probe_out.resolve() if args.probe_out else None
        ctx.cli_specs = bool(args.spec)
        ctx.config_path = Path(config_path).resolve()
        ran = []
        not_run: dict[str, str] = {}
        try:
            stage_results = {"preflight": run_stage(ctx, "preflight", stage_preflight)}
            ran.append("base.preflight")
            # A stage with nothing to run on is not selected: say so, or the verdict reads as if it had run.
            if not args.stage and not coverage_on:
                not_run[stage_key("coverage")] = ("no service.routes_command in the config: the routes the code serves "
                                                  "were not compared with the specs")
            if not args.stage and not runtime_on:
                not_run[stage_key("runtime")] = ("no runtime.base_url in the config and no --runtime-url: no request was "
                                                 "sent to a running service, so runtime behaviour was not checked")
            ctx.notes += [f"{stage}: NOT RUN: {why}" for stage, why in not_run.items()]
            for st in selected:
                if st == "project":
                    for stage_id, found in run_project(ctx).items():
                        stage_results[stage_id] = found
                        ran.append(stage_id)
                    continue
                try:
                    stage_results[st] = run_stage(ctx, st, STAGE_FUNCS[st])
                except NotRun as e:
                    not_run[stage_key(st)] = e.reason
                    ctx.notes.append(f"{stage_key(st)}: NOT RUN: {e.reason}")
                    continue
                ran.append(stage_key(st))
        except toolchain.ToolchainError as e:
            print(f"api-standards: tool error: {e}", file=sys.stderr)
            return 2
        for st, found in stage_results.items():
            engine.write_findings(findings_dir / f"{stage_key(st)}.jsonl", found)

    run_info = {
        "standards_version": mine,
        "standards_repo": cfg["standards_repo"],
        "config": source,
        "specs": [{"name": s["name"], "path": s["rel"]} for s in specs],
        "stages": ran,
        "not_run": not_run,
        **({"breaking": ctx.breaking} if ctx.breaking else {}),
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
