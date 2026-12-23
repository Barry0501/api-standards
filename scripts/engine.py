"""Shared engine of api-standards: findings, the rule registry, the target grammar and the exemption matcher.

Used by check.py (tier 1 stages) and gate.py (the verdict). Tier 2 (framework) writes findings in the same format.


A finding is one JSON object per line in findings/<stage>.jsonl, for example findings/base.spec.jsonl:

    {"rule": "DAT-005", "tool": "spectral", "tool_id": "dat-005", "spec": "public",
     "target": "public:paths./v1/orders.get.responses.200...", "location": "api/public/openapi.yaml:88:13",
     "message": "..."}

A finding carries no group: the gate looks the group and the policy up in rules/registry.yaml by "rule".
A service may add its own rule book (project_rules in api-standards.config.yaml, docs/design.md section 11): its
codes join the registry with policy "project" (load_registry_for).
"""
import json
import re
from pathlib import Path
from typing import NamedTuple

import yaml

STANDARDS = Path(__file__).resolve().parent.parent
REGISTRY = STANDARDS / "rules" / "registry.yaml"
FIELDS = ("rule", "tool", "tool_id", "spec", "target", "location", "message")
RULE_CODE = re.compile(r"^[A-Z]{3}-\d{2,3}$")
STAGE_ID = re.compile(r"^[a-z][a-z0-9-]*\.[a-z][a-z0-9-]*$")
POLICIES = ("conventions", "framework", "ontology", "engine")
SCANS = ("CI", "AI", "CI + AI")
PROJECT_TOOL_PREFIX = "project-"   # tool_ids of the project's registry are kept as project-<tool>
RUN_FILE = "_run.json"


# ---------- registry ----------

class Rule(NamedTuple):
    code: str
    group: int
    policy: str
    title: str
    scan: str = ""


class Registry(NamedTuple):
    rules: dict      # code -> Rule
    tool_ids: dict   # tool -> {tool_id: code}

    def map_tool_id(self, tool: str, tool_id: str, level: str | None = None) -> str | None:
        """The rule code for a tool's result id; None when the registry does not know it (→ ENG-001)."""
        ids = self.tool_ids.get(tool) or {}
        if tool_id in ids:
            return ids[tool_id]
        if level is not None and f"@{level}" in ids:
            return ids[f"@{level}"]
        return None


def load_registry(path: Path = REGISTRY) -> Registry:
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    rules = {}
    for code, r in (raw.get("rules") or {}).items():
        if not RULE_CODE.match(code) or r.get("group") not in (1, 2, 3) or r.get("policy") not in POLICIES:
            raise ValueError(f"{path}: bad entry {code}: {r}")
        rules[code] = Rule(code, r["group"], r["policy"], str(r.get("title", "")))
    tool_ids = {tool: {str(k): v for k, v in (ids or {}).items()} for tool, ids in (raw.get("tool_ids") or {}).items()}
    for tool, ids in tool_ids.items():
        unknown = sorted({v for v in ids.values() if v not in rules})
        if unknown:
            raise ValueError(f"{path}: tool_ids.{tool} maps to unknown rule(s): {', '.join(unknown)}")
    return Registry(rules, tool_ids)


# ---------- project rules (docs/design.md, section 11) ----------

class ProjectRulesError(ValueError):
    """The project's rule book is not valid: a configuration error (exit 2)."""


def _read(path: Path, label: str) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        raise ProjectRulesError(f"{label}: cannot read {path.name}: {e}") from e


def _project_headings(text: str, prefix: str) -> list[str]:
    pat = re.compile(rf"^#{{1,6}}\s+({re.escape(prefix)}-\d{{3}})\b")
    return [m.group(1) for line in text.splitlines() if (m := pat.match(line))]


def _inside(path: Path, directory: Path) -> bool:
    """path is in directory after resolving symlinks and .., so nothing it points to escapes the protected dir."""
    try:
        path.resolve().relative_to(directory.resolve())
        return True
    except ValueError:
        return False


def _ruleset_rule_names(path: Path, protected: Path, rel: str) -> set[str]:
    """Rule names of the project's YAML or JSON Spectral ruleset. Its custom functions (functionsDir, default
    functions/ next to the ruleset) and the local rulesets it extends must sit inside project_rules.dir too."""
    try:
        raw = yaml.safe_load(_read(path, "project_rules.spectral_ruleset")) or {}
    except yaml.YAMLError as e:
        raise ProjectRulesError(f"project_rules.spectral_ruleset is not valid YAML: {str(e).splitlines()[0]}") from e
    rules = raw.get("rules") if isinstance(raw, dict) else None
    if not isinstance(rules, dict):
        raise ProjectRulesError("project_rules.spectral_ruleset has no rules mapping")
    if raw.get("functions"):
        fdir = raw.get("functionsDir") or "functions"
        if not isinstance(fdir, str) or not _inside(path.parent / fdir, protected):
            raise ProjectRulesError(f"{rel}: functionsDir {fdir!r} is outside project_rules.dir: a custom function there "
                                    "could turn a rule off without the owners' review")
    extends = raw.get("extends") or []
    for e in extends if isinstance(extends, list) else [extends]:
        ref = e[0] if isinstance(e, list) and e else e
        if not isinstance(ref, str):
            raise ProjectRulesError(f"{rel}: extends entries are ruleset names or paths")
        if ref.startswith("spectral:") or "://" in ref:
            raise ProjectRulesError(f"{rel}: extends {ref!r}: a project ruleset only adds its own rules (the "
                                    "conventions already check the OpenAPI structure), and a remote ruleset is unprotected")
        if not _inside(path.parent / ref, protected):
            raise ProjectRulesError(f"{rel}: extends {ref!r}, which is outside project_rules.dir")
    return {str(k) for k in rules}


def _expected_codes(path: Path, rel: str) -> set[str]:
    text = _read(path, "project_rules.bad_expected")
    return {line.split("#")[0].strip() for line in text.splitlines()} - {""}


def load_project_rules(root: Path, pr: dict, base: Registry) -> Registry:
    """base plus the project's rule book. Additive only: a project code never replaces or regroups another code."""
    prefix = pr["prefix"]
    taken = sorted({c.split("-")[0] for c in base.rules})
    if prefix in taken:
        raise ProjectRulesError(f"project_rules.prefix {prefix} is used by api-standards ({', '.join(taken)}): "
                                "choose another three letters")
    reg_path, doc_path = root / pr["registry"], root / pr["doc"]
    for what, path in (("registry", reg_path), ("doc", doc_path)):
        if not path.is_file():
            raise ProjectRulesError(f"project_rules.{what}: {pr[what]} does not exist")
    try:
        raw = yaml.safe_load(_read(reg_path, "project_rules.registry")) or {}
    except yaml.YAMLError as e:
        raise ProjectRulesError(f"{pr['registry']} is not valid YAML: {str(e).splitlines()[0]}") from e
    if not isinstance(raw, dict):
        raise ProjectRulesError(f"{pr['registry']} must be a mapping with rules and tool_ids")
    unknown = sorted(set(raw) - {"version", "rules", "tool_ids"})
    if unknown:
        raise ProjectRulesError(f"{pr['registry']}: unknown key(s) {', '.join(unknown)}; allowed: version, rules, tool_ids")
    entries = raw.get("rules") or {}
    if not isinstance(entries, dict) or not entries or not all(isinstance(k, str) for k in entries):
        raise ProjectRulesError(f"{pr['registry']}: rules must map at least one code to {{group, scan, title}}")
    code_re = re.compile(rf"^{re.escape(prefix)}-\d{{3}}$")
    rules = {}
    for code, r in entries.items():
        where = f"{pr['registry']} rules.{code}"
        if not isinstance(code, str) or not code_re.match(code):
            raise ProjectRulesError(f"{where}: a project code is {prefix}-NNN (three digits)")
        if not isinstance(r, dict):
            raise ProjectRulesError(f"{where}: must be {{group, scan, title}}")
        extra = sorted(set(r) - {"group", "scan", "title", "applies_to", "entities"})
        if extra:
            why = " (the policy of a project rule is always project)" if "policy" in extra else ""
            raise ProjectRulesError(f"{where}: unknown key(s) {', '.join(extra)}{why}")
        if r.get("group") not in (1, 2, 3):
            raise ProjectRulesError(f"{where}: group must be 1, 2 or 3")
        if r.get("scan") not in SCANS:
            raise ProjectRulesError(f"{where}: scan must be one of {', '.join(SCANS)}")
        if not isinstance(r.get("title"), str) or not r["title"].strip():
            raise ProjectRulesError(f"{where}: title is required")
        applies = r.get("applies_to", [])
        targets = (yaml.safe_load(REGISTRY.read_text(encoding="utf-8")).get("targets") or {})
        if not isinstance(applies, list) or not all(isinstance(t, str) and t in targets for t in applies):
            raise ProjectRulesError(f"{where}: applies_to lists targets of api-standards' rules/registry.yaml, "
                                    f"got {applies!r}")
        scoped = r.get("entities")
        if "entities" in r and not (isinstance(scoped, list) and scoped and all(
                isinstance(n, str) and re.fullmatch(r"[A-Z][A-Za-z0-9]*", n) for n in scoped)):
            raise ProjectRulesError(f"{where}: entities lists the PascalCase names of the entities the rule is about "
                                    f"(leave the key out for a rule about every entity), got {scoped!r}")
        rules[code] = Rule(code, r["group"], "project", r["title"].strip(), r["scan"])

    ids = raw.get("tool_ids") or {}
    if not isinstance(ids, dict) or sorted(set(ids) - {"spectral"}):
        raise ProjectRulesError(f"{pr['registry']}: tool_ids may only have spectral (a check command writes rule codes "
                                "itself, listed in its rules)")
    raw_ids = ids.get("spectral") or {}
    if not isinstance(raw_ids, dict) or not all(isinstance(v, str) for v in raw_ids.values()):
        raise ProjectRulesError(f"{pr['registry']}: tool_ids.spectral must map Spectral rule names to project codes")
    spectral = {str(k): v for k, v in raw_ids.items()}
    bad = sorted({v for v in spectral.values() if v not in rules})
    if bad:
        raise ProjectRulesError(f"{pr['registry']}: tool_ids.spectral maps to codes that are not project rules: {', '.join(bad)}")
    if spectral and not pr.get("spectral_ruleset"):
        raise ProjectRulesError(f"{pr['registry']}: tool_ids.spectral is set but project_rules.spectral_ruleset is not")
    protected = root / pr["dir"]
    for key in ("doc", "registry", "spectral_ruleset", "sample", "bad_sample", "bad_expected"):
        if pr.get(key) and not _inside(root / pr[key], protected):
            raise ProjectRulesError(f"project_rules.{key}: {pr[key]} resolves outside project_rules.dir ({pr['dir']}/)")
    expected: set[str] = set()
    if pr.get("spectral_ruleset"):
        for key in ("spectral_ruleset", "sample", "bad_sample", "bad_expected"):
            if not (root / pr[key]).is_file():
                raise ProjectRulesError(f"project_rules.{key}: {pr[key]} does not exist")
        names = _ruleset_rule_names(root / pr["spectral_ruleset"], protected, pr["spectral_ruleset"])
        gone = sorted(set(spectral) - names)
        if gone:
            raise ProjectRulesError(f"{pr['registry']}: tool_ids.spectral names {', '.join(gone)}, which "
                                    f"{pr['spectral_ruleset']} does not define: the rule would never fire")
        expected = _expected_codes(root / pr["bad_expected"], pr["bad_expected"])
        stray = sorted(expected - set(spectral.values()))
        if stray:
            raise ProjectRulesError(f"{pr['bad_expected']}: {', '.join(stray)} are not codes of the project ruleset "
                                    "(tool_ids.spectral)")
        unproved = sorted(c for c in set(spectral.values()) if rules[c].group == 1 and c not in expected)
        if unproved:
            raise ProjectRulesError(f"{pr['bad_expected']} must list every Group 1 rule of the project ruleset, so the "
                                    f"canary proves each one fires: missing {', '.join(unproved)}")

    for c in pr.get("checks") or []:
        bad = sorted(set(c["rules"]) - set(rules))
        if bad:
            raise ProjectRulesError(f"project_rules.checks {c['stage']}: rules {', '.join(bad)} are not in {pr['registry']}")

    headings = _project_headings(_read(doc_path, "project_rules.doc"), prefix)
    no_heading = sorted(set(rules) - set(headings))
    not_registered = sorted(set(headings) - set(rules))
    if no_heading or not_registered:
        raise ProjectRulesError(f"{pr['doc']} and {pr['registry']} differ: codes without a heading "
                                f"{no_heading or '-'}; headings without a registry entry {not_registered or '-'}")

    # A Group 1 rule needs a machine check that is shown to fire: the ruleset (its canary, bad_expected) or a check
    # with a canary.
    covered = expected | {r for c in pr.get("checks") or [] if c.get("canary") for r in c["rules"]}
    for code, r in rules.items():
        if r.group == 1 and ("CI" not in r.scan.split() or code not in covered):
            raise ProjectRulesError(f"{code} is Group 1, so it needs a machine check shown to fire: scan CI or CI + AI, "
                                    "and either a Spectral id listed in bad_expected or a check with a canary that lists "
                                    "it in rules (or make it Group 2)")

    tool_ids = {**base.tool_ids}
    if spectral:
        tool_ids[PROJECT_TOOL_PREFIX + "spectral"] = spectral
    return Registry({**base.rules, **rules}, tool_ids)


def load_registry_for(cfg: dict, root: Path) -> Registry:
    """The registry the gate uses for a service: rules/registry.yaml plus its project rules, if any.
    Raises ProjectRulesError."""
    base = load_registry()
    pr = cfg.get("project_rules")
    return load_project_rules(root, pr, base) if pr else base


# ---------- findings ----------

def finding(rule: str, tool: str, tool_id: str, spec: str | None, target: str, location: str, message: str) -> dict:
    return {"rule": rule, "tool": tool, "tool_id": tool_id, "spec": spec, "target": target,
            "location": location, "message": message}


def engine_failure(tool: str, message: str, spec: str | None = None, location: str = "") -> dict:
    """ENG-001: a check could not run or its result could not be read. Never exempted."""
    return finding("ENG-001", tool, "tool-failure", spec, f"tool:{tool}", location, message)


def write_findings(path: Path, findings: list[dict]) -> None:
    seen, lines = set(), []
    for f in findings:
        line = json.dumps({k: f.get(k) for k in FIELDS}, ensure_ascii=False, sort_keys=False)
        if line not in seen:
            seen.add(line)
            lines.append(line)
    path.write_text("".join(l + "\n" for l in lines), encoding="utf-8")


def read_findings(path: Path) -> tuple[list[dict], list[str]]:
    """(findings, problems). A line that is not a finding is a problem: the gate turns it into ENG-001."""
    out, problems = [], []
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            f = json.loads(line)
        except json.JSONDecodeError as e:
            problems.append(f"{path.name}:{n}: not JSON ({e})")
            continue
        missing = [k for k in ("rule", "tool", "target", "message") if not isinstance(f.get(k), str) or not f.get(k)]
        if not isinstance(f, dict) or missing:
            problems.append(f"{path.name}:{n}: missing or empty field(s) {', '.join(missing)}")
            continue
        out.append({k: f.get(k) for k in FIELDS})
    return out, problems


# ---------- target grammar (§6.4) ----------
# spec:     <spec name>:<path in the spec, keys joined by ".">     public:paths./v1/orders.get.responses.200
# ontology: <action id>                                             QIZ-ACT-012
# code:     src:<file path in the service repo>                     src:services/orders/handler.ts
# catalog:  catalog:codes.<CODE>
# A target never holds a line number; that goes in "location".

def spec_target(spec: str, path) -> str:
    return f"{spec}:" + ".".join(str(p) for p in path)


def target_matches(target: str, prefix: str) -> bool:
    """Prefix match on whole segments: 'public:paths./v1/orders' matches 'public:paths./v1/orders.get...'
    but not 'public:paths./v1/orders-archive'."""
    if not prefix or not target.startswith(prefix):
        return False
    if len(target) == len(prefix) or prefix[-1] in ".:/":
        return True
    return target[len(prefix)] in "./"


# ---------- links ----------

def rule_link(code: str, policy: str, repo: str, version: str, project_doc: str | None = None) -> str:
    if policy == "project":
        return f"{project_doc}#{code.lower()}" if project_doc else ""
    if policy == "conventions":
        return f"https://github.com/{repo}/blob/{version}/docs/rules.md#{code.lower()}"
    if policy == "ontology":
        return f"https://github.com/{repo}/blob/{version}/ontology/rules.md#{code.lower()}"
    if policy == "engine":
        return f"https://github.com/{repo}/blob/{version}/rules/registry.yaml"
    return ""
