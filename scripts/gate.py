#!/usr/bin/env python3
"""The gate: one verdict over every findings/*.jsonl, whichever tier or tool wrote them.

    python3 <api-standards>/scripts/gate.py                      # in the service repo root, after check.py --emit-only
    python3 <api-standards>/scripts/gate.py --format json        # for AI agents and CI

1. Every stage that must run has a findings file: the stages check.py ran (findings/_run.json) and every stage in
   required_stages of api-standards.config.yaml. A missing file fails (exit 2).
2. Each finding's group and policy come from rules/registry.yaml by its rule code, never from the tool.
3. The verdict depends only on group and policy:

   |         | conventions                                   | framework                                       |
   |---------|-----------------------------------------------|-------------------------------------------------|
   | Group 1 | fail                                          | fail                                            |
   | Group 2 | fail unless api/exceptions.yaml has a match   | fail unless standards/waivers.yaml has a match  |
   |         | (rule + target prefix, review_date not past)  | (at most 14 days, with a compensating control)  |
   | Group 3 | printed                                       | printed (ratchet: framework phase 3)            |

   policy engine (ENG-*): always fails, never exempted, and the exit code is 2.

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

EXCEPTION_FIELDS = ["id", "rule", "target", "reason", "risk", "plan", "approved_by", "review_date"]
WAIVER_FIELDS = ["id", "rule", "target", "reason", "compensating", "approved_by", "created", "expires"]
WAIVER_MAX_DAYS = 14
ACTION_ID = re.compile(r"^[A-Z][A-Z0-9]*(-[A-Z0-9]+)+$")
GROUP_TITLE = {1: "Group 1 · MUST", 2: "Group 2 · SHOULD (needs an approved exception)", 3: "Group 3 · recommendations"}


def _date(value) -> dt.date:
    if isinstance(value, dt.date):
        return value
    return dt.date.fromisoformat(str(value))


def _target_ok(target: str) -> bool:
    return ":" in target or bool(ACTION_ID.match(target))


def load_book(path: Path, kind: str, registry: engine.Registry, today: dt.date) -> tuple[list[dict], list[str]]:
    """Entries of api/exceptions.yaml (kind 'exceptions') or standards/waivers.yaml (kind 'waivers'), and problems.
    A problem is a configuration error: the gate exits 2."""
    if not path.exists():
        return [], []
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as e:
        return [], [f"{path}: not valid YAML: {e}"]
    entries = raw.get(kind) if isinstance(raw, dict) else None
    if entries is None:
        entries = []
    if not isinstance(entries, list):
        return [], [f"{path}: '{kind}' must be a list"]
    fields, policy = (EXCEPTION_FIELDS, "conventions") if kind == "exceptions" else (WAIVER_FIELDS, "framework")
    out, problems = [], []
    for i, e in enumerate(entries):
        where = f"{path} entry {e.get('id', i + 1) if isinstance(e, dict) else i + 1}"
        if not isinstance(e, dict):
            problems.append(f"{where}: must be a mapping")
            continue
        missing = [f for f in fields if not e.get(f)]
        if missing:
            problems.append(f"{where}: missing field(s) {', '.join(missing)}")
            continue
        rule = str(e["rule"]).upper()
        r = registry.rules.get(rule)
        if r is None:
            problems.append(f"{where}: unknown rule {e['rule']}")
            continue
        if r.policy != policy:
            book = "api/exceptions.yaml" if r.policy == "conventions" else "standards/waivers.yaml" if r.policy == "framework" else "no book"
            problems.append(f"{where}: {rule} has policy {r.policy}; its exemptions go in {book}")
            continue
        if r.group != 2:
            problems.append(f"{where}: {rule} is Group {r.group}; only Group 2 can be exempted")
            continue
        target = str(e["target"])
        if not _target_ok(target):
            problems.append(f"{where}: target {target!r} has no '<spec>:' prefix (target grammar: "
                            f"<spec name>:<path in spec>, src:<file>, or an action id), e.g. api:{target}")
            continue
        try:
            if kind == "exceptions":
                until = _date(e["review_date"])
            else:
                created, until = _date(e["created"]), _date(e["expires"])
                if (until - created).days > WAIVER_MAX_DAYS:
                    problems.append(f"{where}: a waiver lasts at most {WAIVER_MAX_DAYS} days ({created} → {until})")
                    continue
        except ValueError as err:
            problems.append(f"{where}: bad date: {err}")
            continue
        out.append({"id": str(e["id"]), "rule": rule, "target": target, "until": until,
                    "expired": until < today, "book": str(path), "used": False})
    return out, problems


def judge(findings: list[dict], registry: engine.Registry, books: dict, today: dt.date) -> list[dict]:
    """One verdict per finding: status is fail, exempted or info. books: policy -> entries."""
    items = []
    for f in findings:
        rule = registry.rules.get(f["rule"])
        item = {**f}
        if rule is None:
            item.update(rule_title="(unknown rule code)", group=1, policy="engine", status="fail",
                        note=f"rule {f['rule']} is not in rules/registry.yaml: treated as ENG-001")
            item["engine_error"] = True
            items.append(item)
            continue
        item.update(rule_title=rule.title, group=rule.group, policy=rule.policy, note="")
        if rule.policy == "engine":
            item["status"] = "fail"
            item["engine_error"] = rule.code == "ENG-001"
        elif rule.group == 1:
            item["status"] = "fail"
        elif rule.group == 3:
            item["status"] = "info"
            if rule.policy == "framework":
                item["note"] = "ratchet not active yet (framework phase 3)"
        else:
            entries = books.get(rule.policy, [])
            matches = [e for e in entries if e["rule"] == rule.code and engine.target_matches(f["target"], e["target"])]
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
                book = "api/exceptions.yaml" if rule.policy == "conventions" else "standards/waivers.yaml"
                item["note"] = f"no matching entry in {book}"
        items.append(item)
    return items


def evaluate(root: Path, cfg: dict, findings_dir: Path, today: dt.date, run_info: dict | None = None) -> dict:
    """The full gate result as a dict (also the --format json output)."""
    registry = engine.load_registry()
    problems: list[str] = []   # configuration or tool errors → exit 2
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
        problems.append(f"stage {s} must run but findings/{s}.jsonl is missing{hint}")

    books, book_problems = {}, []
    for kind, policy, rel in (("exceptions", "conventions", cfg["paths"]["exceptions"]),
                              ("waivers", "framework", cfg["paths"]["waivers"])):
        entries, bp = load_book(root / rel, kind, registry, today)
        for e in entries:
            e["book"] = rel
        books[policy] = entries
        book_problems += bp
    problems += book_problems

    items = judge(findings, registry, books, today)
    for entries in books.values():
        for e in entries:
            if not e["used"] and not partial:
                notes.append(f"{e['id']} in {e['book']} matches no finding; remove it")

    repo = run_info.get("standards_repo") or cfg["standards_repo"]
    version = toolchain.version()
    for it in items:
        it["link"] = engine.rule_link(it["rule"], it["policy"], repo, version)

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
    ap = argparse.ArgumentParser(description="Judge every findings/*.jsonl by the 3 groups and the exemption books.")
    ap.add_argument("--root", type=Path, default=Path("."), help="service repo root (default: current directory)")
    ap.add_argument("--config", type=Path, help="default: <root>/api-standards.config.yaml")
    ap.add_argument("--findings-dir", type=Path, help="default: <root>/findings")
    ap.add_argument("--format", choices=("text", "json"), default="text")
    ap.add_argument("--today", help="YYYY-MM-DD (tests)")
    args = ap.parse_args()
    root = args.root.resolve()
    try:
        cfg, _ = project_config.load_full(args.config or root / project_config.DEFAULT_PATH)
    except project_config.ConfigError as e:
        print(f"api-standards config error: {e}", file=sys.stderr)
        return 2
    today = dt.date.fromisoformat(args.today) if args.today else dt.date.today()
    res = evaluate(root, cfg, args.findings_dir or root / "findings", today)
    print(json.dumps(res, ensure_ascii=False, indent=2, default=str) if args.format == "json" else render_text(res))
    return res["exit_code"]


if __name__ == "__main__":
    sys.exit(main())
