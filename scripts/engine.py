"""Shared engine of api-standards: findings, the rule registry, the target grammar and the exemption matcher.

Used by check.py (tier 1 stages) and gate.py (the verdict). Tier 2 (framework) writes findings in the same format.


A finding is one JSON object per line in findings/<stage>.jsonl, for example findings/base.spec.jsonl:

    {"rule": "DAT-005", "tool": "spectral", "tool_id": "dat-005", "spec": "public",
     "target": "public:paths./v1/orders.get.responses.200...", "location": "api/public/openapi.yaml:88:13",
     "message": "..."}

A finding carries no group: the gate looks the group and the policy up in rules/registry.yaml by "rule".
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
POLICIES = ("conventions", "framework", "engine")
RUN_FILE = "_run.json"


# ---------- registry ----------

class Rule(NamedTuple):
    code: str
    group: int
    policy: str
    title: str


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
# code:     src:<file path in the service repo>                     src:services/orders/handler.rs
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

def rule_link(code: str, policy: str, repo: str, version: str) -> str:
    if policy == "conventions":
        return f"https://github.com/{repo}/blob/{version}/docs/rules.md#{code.lower()}"
    if policy == "engine":
        return f"https://github.com/{repo}/blob/{version}/rules/registry.yaml"
    return ""
