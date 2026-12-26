#!/usr/bin/env python3
"""The gate: one verdict over every findings/*.jsonl, whichever tier or tool wrote them.

    python3 <api-standards>/scripts/gate.py                      # in the service repo root, after check.py --emit-only
    python3 <api-standards>/scripts/gate.py --format json        # for AI agents and CI

1. Every stage that must run has a findings file: the stages check.py ran (findings/_run.json) and every stage in
   required_stages of api-standards.config.yaml. A missing file fails (exit 2).
2. Each finding's group and policy come from rules/registry.yaml by its rule code, never from the tool.
3. The verdict depends only on group and policy:

   |         | conventions (tier 1)                          | framework (tier 2)                              |
   |---------|-----------------------------------------------|-------------------------------------------------|
   | Group 1 | fail                                          | fail                                            |
   | Group 2 | fail unless standards/waivers.yaml has a match (rule + target prefix, not expired):             |
   |         | one book for both tiers; a waiver lasts at most 14 days and names a compensating control        |
   | Group 3 | printed                                       | printed (ratchet: framework phase 3)            |

   policy ontology (ONT-*, rules on the ontology itself, ontology/rules.md): Group 1, never waived.
   policy project (a service's own rules, docs/design.md section 11): the same three groups and the same waiver book.
   policy engine (ENG-*): always fails, never exempted; ENG-001 (a check could not run) and ENG-004 (the project's
   rules contradict tier 1) make the exit code 2.

4. The old tier 1 register (api/exceptions.yaml, before v1.4.0) is no longer read: an entry left in it is a
   configuration error (exit 2) that says to move it to the waiver book.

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
import json  # noqa: E402
import re  # noqa: E402

import yaml  # noqa: E402

import engine  # noqa: E402
import project_config  # noqa: E402

WAIVER_FIELDS = ["id", "rule", "target", "reason", "compensating", "approved_by", "created", "expires"]
WAIVER_MAX_DAYS = 14
EXEMPT_POLICIES = ("conventions", "framework", "project")
ENGINE_ERRORS = ("ENG-001", "ENG-004")   # the check itself cannot be trusted: exit 2
ACTION_ID = re.compile(r"^[A-Z][A-Z0-9]*(-[A-Z0-9]+)+$")
GROUP_TITLE = {1: "Group 1 · MUST", 2: "Group 2 · SHOULD (needs an approved waiver)", 3: "Group 3 · recommendations"}


def _date(value) -> dt.date:
    if isinstance(value, dt.date):
        return value
    return dt.date.fromisoformat(str(value))


def _target_ok(target: str) -> bool:
    return ":" in target or bool(ACTION_ID.match(target))


def load_waivers(path: Path, registry: engine.Registry, today: dt.date) -> tuple[list[dict], list[str]]:
    """Entries of the waiver book (standards/waivers.yaml), one book for Group 2 of both tiers, and problems.
    A problem is a configuration error: the gate exits 2."""
    if not path.exists():
        return [], []
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as e:
        return [], [f"{path}: not valid YAML: {e}"]
    entries = raw.get("waivers") if isinstance(raw, dict) else None
    if entries is None:
        entries = []
    if not isinstance(entries, list):
        return [], [f"{path}: 'waivers' must be a list"]
    out, problems = [], []
    for i, e in enumerate(entries):
        where = f"{path} entry {e.get('id', i + 1) if isinstance(e, dict) else i + 1}"
        if not isinstance(e, dict):
            problems.append(f"{where}: must be a mapping")
            continue
        missing = [f for f in WAIVER_FIELDS if not e.get(f)]
        if missing:
            problems.append(f"{where}: missing field(s) {', '.join(missing)}")
            continue
        rule = str(e["rule"]).upper()
        r = registry.rules.get(rule)
        if r is None:
            problems.append(f"{where}: unknown rule {e['rule']}")
            continue
        if r.policy not in EXEMPT_POLICIES:
            problems.append(f"{where}: {rule} has policy {r.policy}; it can never be waived")
            continue
        if r.group != 2:
            problems.append(f"{where}: {rule} is Group {r.group}; only Group 2 can be waived")
            continue
        target = str(e["target"])
        if not _target_ok(target):
            problems.append(f"{where}: target {target!r} has no '<spec>:' prefix (target grammar: "
                            f"<spec name>:<path in spec>, src:<file>, or an action id), e.g. api:{target}")
            continue
        try:
            created, until = _date(e["created"]), _date(e["expires"])
        except ValueError as err:
            problems.append(f"{where}: bad date: {err}")
            continue
        if created > today + dt.timedelta(days=1):
            problems.append(f"{where}: created ({created}) is more than one day after today ({today}): a waiver is dated "
                            f"the day it is approved and lasts at most {WAIVER_MAX_DAYS} days from it (one day of tolerance "
                            f"for time zones ahead of UTC)")
            continue
        if until < created:
            problems.append(f"{where}: expires ({until}) is before created ({created})")
            continue
        if (until - created).days > WAIVER_MAX_DAYS:
            problems.append(f"{where}: a waiver lasts at most {WAIVER_MAX_DAYS} days ({created} → {until})")
            continue
        out.append({"id": str(e["id"]), "rule": rule, "target": target, "until": until,
                    "expired": until < today, "book": str(path), "used": False})
    return out, problems


def legacy_exceptions(path: Path) -> list[str]:
    """api/exceptions.yaml, the tier 1 register before v1.4.0: any entry left there is a configuration error."""
    if not path.exists():
        return []
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as e:
        return [f"{path}: not valid YAML: {e}"]
    entries = raw.get("exceptions") if isinstance(raw, dict) else None
    if not entries:
        return []
    return [f"{path}: the exception register is no longer read (api-standards v1.4.0): move its {len(entries)} "
            f"entr{'y' if len(entries) == 1 else 'ies'} to the waiver book (paths.waivers) as waivers of at most "
            f"{WAIVER_MAX_DAYS} days with a compensating control, then delete the file"]


def judge(findings: list[dict], registry: engine.Registry, waivers: list[dict], today: dt.date) -> list[dict]:
    """One verdict per finding: status is fail, exempted or info. waivers: entries of the waiver book."""
    items = []
    for f in findings:
        rule = registry.rules.get(f["rule"])
        item = {**f}
        if rule is None:
            item.update(rule_title="(unknown rule code)", group=1, policy="engine", status="fail",
                        note=f"rule {f['rule']} is not in rules/registry.yaml or the project's registry: treated as ENG-001")
            item["engine_error"] = True
            items.append(item)
            continue
        item.update(rule_title=rule.title, group=rule.group, policy=rule.policy, note="")
        if rule.policy == "engine":
            item["status"] = "fail"
            item["engine_error"] = rule.code in ENGINE_ERRORS
        elif rule.group == 1:
            item["status"] = "fail"
        elif rule.group == 3:
            item["status"] = "info"
            if rule.policy == "framework":
                item["note"] = "ratchet not active yet (framework phase 3)"
        else:
            matches = [e for e in waivers if e["rule"] == rule.code and engine.target_matches(f["target"], e["target"])]
            live = [e for e in matches if not e["expired"]]
            if live:
                live[0]["used"] = True
                item["status"] = "exempted"
                item["note"] = f"{live[0]['id']} in {live[0]['book']} (until {live[0]['until']})"
            elif matches:
                matches[0]["used"] = True
                item["status"] = "fail"
                item["note"] = f"{matches[0]['id']} expired on {matches[0]['until']}; review it"
            else:
                item["status"] = "fail"
                item["note"] = "no matching waiver in the waiver book"
        items.append(item)
    return items


def evaluate(root: Path, cfg: dict, findings_dir: Path, today: dt.date, run_info: dict | None = None) -> dict:
    """The full gate result as a dict (also the --format json output)."""
    problems: list[str] = []   # configuration or tool errors → exit 2
    try:
        registry = engine.load_registry_for(cfg, root)
    except engine.ProjectRulesError as e:
        problems.append(f"project rules: {e}")
        registry = engine.load_registry()
    notes: list[str] = []

    if run_info is None:
        run_path = findings_dir / engine.RUN_FILE
        if run_path.exists():
            try:
                run_info = json.loads(run_path.read_text(encoding="utf-8"))
            except json.JSONDecodeError as e:
                problems.append(f"{run_path}: not JSON ({e})")
                run_info = {}
        else:
            problems.append(f"{run_path} is missing: run check.py (or check.py --emit-only) first")
            run_info = {}
    if run_info.get("standards_version") not in (None, toolchain.version()):
        problems.append(f"findings were written by api-standards {run_info.get('standards_version')}, "
                        f"this gate is {toolchain.version()}")

    ran = list(run_info.get("stages") or [])
    partial = bool(run_info.get("partial"))
    required = sorted(set(ran) | (set() if partial else set(cfg["required_stages"])))
    if partial:
        notes.append(f"partial run (stages: {', '.join(ran)}): required_stages of the config are not enforced, "
                     "so this is not a full verdict")

    findings: list[dict] = []
    present = set()
    for path in sorted(findings_dir.glob("*.jsonl")) if findings_dir.exists() else []:
        stage = path.name[: -len(".jsonl")]
        if not engine.STAGE_ID.match(stage):
            problems.append(f"{path}: file name must be <tier>.<stage>.jsonl, e.g. framework.tests.jsonl")
            continue
        present.add(stage)
        got, bad = engine.read_findings(path)
        findings += got
        problems += bad
    missing = [s for s in required if s not in present]
    for s in missing:
        hint = " (run check.py --coverage)" if s == "base.coverage" else ""
        if (run_info.get("not_run") or {}).get(s):
            hint = f" (NOT RUN: {run_info['not_run'][s]})"
        problems.append(f"stage {s} must run but findings/{s}.jsonl is missing{hint}")

    rel = cfg["paths"]["waivers"]
    waivers, book_problems = load_waivers(root / rel, registry, today)
    for e in waivers:
        e["book"] = rel
    problems += book_problems
    problems += legacy_exceptions(root / cfg["paths"]["exceptions"])

    items = judge(findings, registry, waivers, today)
    for e in waivers:
        if not e["used"] and not partial:
            notes.append(f"{e['id']} in {e['book']} matches no finding; remove it")

    repo = run_info.get("standards_repo") or cfg["standards_repo"]
    version = toolchain.version()
    project_doc = (cfg.get("project_rules") or {}).get("doc")
    for it in items:
        it["link"] = engine.rule_link(it["rule"], it["policy"], repo, version, project_doc)

    engine_errors = any(it.get("engine_error") for it in items)
    fails = [it for it in items if it["status"] == "fail"]
    exit_code = 2 if (problems or engine_errors) else 1 if fails else 0
    counts = {g: {s: sum(1 for it in items if it["group"] == g and it["status"] == s)
                  for s in ("fail", "exempted", "info")} for g in (1, 2, 3)}
    return {
        "result": {0: "pass", 1: "fail", 2: "error"}[exit_code],
        "exit_code": exit_code,
        "standards_version": version,
        "partial": partial,
        "stages": sorted(present),
        "required_stages": required,
        "counts": counts,
        "problems": problems,
        "notes": notes + list(run_info.get("notes") or []),
        "findings": [{k: v for k, v in it.items() if k != "engine_error"} | {"engine_error": bool(it.get("engine_error"))}
                     for it in items],
    }


def render_text(res: dict) -> str:
    out = [f"api-standards {res['standards_version']} gate · stages: {', '.join(res['stages']) or '(none)'}"]
    for g in (1, 2, 3):
        items = [f for f in res["findings"] if f["group"] == g]
        if not items:
            continue
        c = res["counts"][g]
        out.append("")
        out.append(f"{GROUP_TITLE[g]}: {c['fail']} failing, {c['exempted']} exempted, {c['info']} info")
        for f in sorted(items, key=lambda x: (x["status"] != "fail", x["rule"], x["target"])):
            mark = {"fail": "✗", "exempted": "~", "info": "·"}[f["status"]]
            out.append(f"  {mark} {f['rule']} {f['rule_title']}")
            out.append(f"      {f['message']}")
            where = f"      at {f['target']}" + (f"  ({f['location']})" if f.get("location") else "")
            out.append(where)
            if f.get("note"):
                out.append(f"      {f['note']}")
            if f.get("link"):
                out.append(f"      rule: {f['link']}")
    if res["problems"]:
        out.append("")
        out.append("Configuration or tool errors:")
        out += [f"  ! {p}" for p in res["problems"]]
    if res["notes"]:
        out.append("")
        out += [f"note: {n}" for n in res["notes"]]
    out.append("")
    verdict = {"pass": "PASS", "fail": "FAIL", "error": "ERROR"}[res["result"]]
    out.append(f"Result: {verdict} (exit {res['exit_code']})" + (" · partial run" if res["partial"] else ""))
    return "\n".join(out)


def main() -> int:
    ap = argparse.ArgumentParser(description="Judge every findings/*.jsonl by the 3 groups and the waiver book.")
    ap.add_argument("--root", type=Path, default=Path("."), help="service repo root (default: current directory)")
    ap.add_argument("--config", type=Path, help="default: <root>/api-standards/config.yaml, else api-standards.config.yaml")
    ap.add_argument("--findings-dir", type=Path, help="default: <root>/findings")
    ap.add_argument("--format", choices=("text", "json"), default="text")
    ap.add_argument("--today", help="YYYY-MM-DD (tests)")
    args = ap.parse_args()
    root = args.root.resolve()
    try:
        cfg, _ = project_config.load_full(args.config or project_config.config_path(root))
    except project_config.ConfigError as e:
        print(f"api-standards config error: {e}", file=sys.stderr)
        return 2
    today = dt.date.fromisoformat(args.today) if args.today else dt.date.today()
    res = evaluate(root, cfg, args.findings_dir or root / "findings", today)
    print(json.dumps(res, ensure_ascii=False, indent=2, default=str) if args.format == "json" else render_text(res))
    return res["exit_code"]


if __name__ == "__main__":
    sys.exit(main())
