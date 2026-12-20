#!/usr/bin/env python3
"""Better or worse than last time? Records one reading per run of the check and compares it with the earlier ones.

    python3 <api-standards>/scripts/local_check.py          # writes .api-standards/report.json
    python3 <api-standards>/scripts/trend.py                # appends to .api-standards/history.jsonl and compares

    python3 <api-standards>/scripts/check.py --format json > result.json
    python3 <api-standards>/scripts/trend.py --report result.json

A reading is the finding counts (by rule, by module, by kind of fix), the verdict, the steps that ran and the waivers
about to expire. history.jsonl only grows: one JSON line per run, earlier lines are never rewritten.

The status compares with the last reading of the same rules (same `standards_version`, same registry, Spectral ruleset
and tools.lock) made from the same kind of file, and that was not `incomplete`:

  baseline    there is no such reading
  incomplete  a step of this run broke, or a step that ran then did not run now: fewer findings would mean nothing
  worsened    some rule or module has more findings than then, whatever the total does
  improved    fewer findings in total, and no rule or module has more
  ok          the same counts

A waived finding is still counted: a waiver is not a fix. This is one more line of information, never a filter: it
hides no finding and never changes the exit code of check.py or local_check.py.

Exit code: 0 baseline, improved or ok; 1 worsened; 2 incomplete, or no reading could be built.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import toolchain  # noqa: E402

if __name__ == "__main__":
    toolchain.reexec_in_venv(__file__)   # PyYAML comes from the pinned environment, not from the machine

import yaml  # noqa: E402

import project_config  # noqa: E402
import report  # noqa: E402

HISTORY_FILE = "history.jsonl"
WAIVER_DAYS = 3
RAN = ("PASS", "FAIL", "N/A")          # N/A: there was nothing for the step to check, and that is an answer
ENGINE_FAILURE = "ENG-001"
EXIT = {"baseline": 0, "improved": 0, "ok": 0, "worsened": 1, "incomplete": 2}


class Unreadable(Exception):
    """No reading can be built, or the history cannot be trusted: exit 2, and nothing is appended."""


# ---------- one reading ----------

def reading_from(data: dict, root: Path, now: dt.datetime) -> dict:
    """A reading from report.json (local_check.py) or from the output of `check.py --format json`."""
    if not isinstance(data, dict):
        raise Unreadable("the file is not a JSON object")
    if "steps" in data and "fix_list" in data:
        return _from_report(data)
    if "stages" in data and "findings" in data:
        return _from_gate(data, root, now)
    raise Unreadable("neither a report.json of local_check.py nor the output of `check.py --format json`")


def _from_report(data: dict) -> dict:
    gate = data.get("gate")
    if not isinstance(gate, dict):
        raise Unreadable("the report has no findings: the spec step did not finish, so there is nothing to count")
    rules, kinds, broken = Counter(), Counter(), set()
    for group in data["fix_list"]:
        n = sum(1 for o in group["occurrences"] if o["status"] in ("fail", "exempted"))
        if n:
            rules[group["rule"]] += n
            kinds[group["kind"]] += n
    steps = {s["name"]: s["status"] for s in data["steps"]}
    broken |= {name for name, status in steps.items() if status == "ERROR"}
    if gate.get("problems"):
        broken.add("gate")
    if data.get("result") == "INCOMPLETE" and not broken:
        broken.add("check")
    if rules.get(ENGINE_FAILURE):
        broken.add(ENGINE_FAILURE)
    git = data.get("git") or {}
    modules = {m["module"]: m["spec_findings"] for m in data.get("modules") or []}
    return {"source": "report", "commit": git.get("commit"), "dirty": git.get("dirty"),
            "standards_version": data["standards_version"], "rules_id": data.get("rules_id"),
            "generated_at": data["generated_at"], "result": data["result"], "exit_code": data["exit_code"],
            "rules": dict(sorted(rules.items())), "modules": dict(sorted(modules.items())) if modules else None,
            "kinds": dict(sorted(kinds.items())),
            "ran": sorted(n for n, s in steps.items() if s in RAN),
            "not_run": sorted(n for n, s in steps.items() if s == "NOT RUN"),
            "broken": sorted(broken)}


def _from_gate(data: dict, root: Path, now: dt.datetime) -> dict:
    """check.py prints no commit, no time and no view by module: the first two are taken here, so run it right after."""
    kinds_of = report.load_kinds()
    rules, kinds, broken = Counter(), Counter(), set()
    for f in data["findings"]:
        if f.get("status") in ("fail", "exempted"):
            rules[f["rule"]] += 1
            kinds[report.kind_of(f["rule"], kinds_of)] += 1
    if data.get("problems"):
        broken.add("gate")
    if rules.get(ENGINE_FAILURE):
        broken.add(ENGINE_FAILURE)
    code = data.get("exit_code")
    if code not in (0, 1, 2):
        raise Unreadable("the output of check.py has no exit_code")
    if code == 2 and not broken:
        broken.add("check")
    git = report.git_info(root)
    return {"source": "check", "commit": git["commit"], "dirty": git["dirty"],
            "standards_version": data["standards_version"], "rules_id": report.rules_id(),
            "generated_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "result": report.VERDICT[code], "exit_code": code,
            "rules": dict(sorted(rules.items())), "modules": None, "kinds": dict(sorted(kinds.items())),
            "ran": sorted(data["stages"]), "not_run": [], "broken": sorted(broken)}


# ---------- history and comparison ----------

def load_history(path: Path) -> list[dict]:
    """Every earlier reading. A line that cannot be read stops the run: skipping it could compare with the wrong one."""
    if not path.exists():
        return []
    out = []
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            entry = json.loads(line)
        except ValueError:
            entry = None
        if not isinstance(entry, dict) or not {"status", "standards_version", "source", "rules", "ran"} <= set(entry):
            raise Unreadable(f"{path.name} line {n} is not a reading; repair or move the file (it is never rewritten here)")
        out.append(entry)
    return out


def _moved(before: dict, after: dict) -> list[dict]:
    return [{"name": k, "before": before.get(k, 0), "after": after.get(k, 0)}
            for k in sorted(set(before) | set(after)) if before.get(k, 0) != after.get(k, 0)]


def compare(current: dict, history: list[dict]) -> dict:
    """{status, total, reference, rules, modules, notes} for a reading against the earlier ones."""
    total = sum(current["rules"].values())
    notes = []
    mine = [h for h in history if h["source"] == current["source"]]
    same = [h for h in mine if (h["standards_version"], h.get("rules_id")) == (current["standards_version"], current["rules_id"])]
    usable = [h for h in same if h["status"] != "incomplete"]
    ref = usable[-1] if usable else None
    if mine and not same:
        last = mine[-1]["standards_version"]
        notes.append(f"api-standards changed from {last} to {current['standards_version']}: new rules are not a regression of "
                     "the service, so this starts a new baseline" if last != current["standards_version"] else
                     f"the rules or the tools changed within {last}, so this starts a new baseline")
    out = {"status": "baseline", "total": total, "reference": None, "rules": [], "modules": [], "notes": notes}
    lost = sorted(set(ref["ran"]) - set(current["ran"])) if ref else []
    if ref:
        out["reference"] = {k: ref.get(k) for k in ("generated_at", "commit", "dirty")} | {"total": sum(ref["rules"].values())}
        out["rules"] = _moved(ref["rules"], current["rules"])
        if ref.get("modules") is not None and current["modules"] is not None:
            out["modules"] = _moved(ref["modules"], current["modules"])
        gained = sorted(set(current["ran"]) - set(ref["ran"]))
        if gained:
            notes.append(f"{', '.join(gained)} ran this time and not in that run: its findings are new to the count")
    if current["broken"]:
        out["status"] = "incomplete"
        notes.append(f"broke in this run: {', '.join(current['broken'])}")
    if lost:
        out["status"] = "incomplete"
        notes.append(f"ran in that run and not in this one: {', '.join(lost)}")
    if ref and out["status"] != "incomplete":
        if any(m["after"] > m["before"] for m in out["rules"] + out["modules"]):
            out["status"] = "worsened"
        else:
            out["status"] = "improved" if total < out["reference"]["total"] else "ok"
    return out


def expiring_waivers(root: Path, config: Path, today: dt.date) -> tuple[list[dict], str | None]:
    """The waivers of the book that expire within WAIVER_DAYS days, today included."""
    try:
        cfg, _ = project_config.load_full(config)
        path = root / cfg["paths"]["waivers"]
        if not path.exists():
            return [], None
        entries = (yaml.safe_load(path.read_text(encoding="utf-8")) or {}).get("waivers") or []
        out = []
        for e in entries:
            until = e["expires"] if isinstance(e["expires"], dt.date) else dt.date.fromisoformat(str(e["expires"]))
            if today <= until <= today + dt.timedelta(days=WAIVER_DAYS):
                out.append({"id": str(e.get("id")), "rule": str(e.get("rule")), "target": str(e.get("target")),
                            "expires": until.isoformat()})
        return sorted(out, key=lambda w: (w["expires"], w["id"])), None
    except (OSError, yaml.YAMLError, project_config.ConfigError, AttributeError, KeyError, TypeError, ValueError) as e:
        return [], f"the waiver book could not be read, so expiring waivers are not listed ({type(e).__name__})"


def record(path: Path, entry: dict) -> None:
    """Append one line. Earlier bytes are never touched; a file that lost its last newline gets one first."""
    path.parent.mkdir(parents=True, exist_ok=True)
    gap = ""
    if path.exists() and path.stat().st_size:
        with path.open("rb") as f:
            f.seek(-1, 2)
            gap = "" if f.read(1) == b"\n" else "\n"
    with path.open("a", encoding="utf-8") as f:
        f.write(gap + json.dumps(entry, ensure_ascii=False, sort_keys=True) + "\n")


# ---------- output ----------

def _against(ref: dict) -> str:
    on = f" on {ref['commit']}" + (" (with uncommitted changes)" if ref.get("dirty") else "") if ref.get("commit") else ""
    return f"the run of {str(ref['generated_at'])[:10]}{on}"


def summary_line(res: dict) -> str:
    """One sentence: "N findings, M fewer than the run of <date> on <commit>"."""
    total = res["total"]
    head = f"{total} finding{'' if total == 1 else 's'}"
    ref = res["reference"]
    if res["status"] == "incomplete":
        return f"{head}; not comparable" + (f" with {_against(ref)}" if ref else "") + ": " + "; ".join(res["notes"])
    if not ref:
        return f"{head}; no earlier run with these rules to compare with"
    diff = total - ref["total"]
    change = "the same number as" if not diff else f"{abs(diff)} {'fewer' if diff < 0 else 'more'} than"
    up = [m["name"] for m in res["rules"] + res["modules"] if m["after"] > m["before"]]
    return f"{head}, {change} {_against(ref)}" + (f", with more for {', '.join(up)}" if up and diff <= 0 else "")


def report_line(model: dict, history: Path) -> str | None:
    """The line under the result in report.html, or None without a history. Reads only: the history gets its line when
    this script runs, after the report is written. Never raises: the report must not fail because of it."""
    if not history.exists():
        return None
    try:
        return summary_line(compare(_from_report(model), load_history(history)))
    except (Unreadable, OSError, KeyError, TypeError, ValueError) as e:
        return f"trend not available: {e}"


def render_text(res: dict) -> str:
    lines = [f"trend: {res['status']}", f"  {summary_line(res)}"]
    for title, key in (("rules", "rules"), ("modules", "modules")):
        if res[key]:
            lines.append(f"  {title}: " + ", ".join(f"{m['name']} {m['before']} -> {m['after']}" for m in res[key]))
    lines += [f"  note: {n}" for n in res["notes"] if res["status"] != "incomplete"]
    lines += [f"  waiver {w['id']} ({w['rule']}, {w['target']}) expires {w['expires']}" for w in res["waivers"]]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", type=Path, default=Path("."), help="service repo root (default: current directory)")
    ap.add_argument("--report-dir", type=Path,
                    help="where report.json is and history.jsonl goes (default: api-standards/out, or "
                         f"{report.DEFAULT_DIR} in a service without api-standards/config.yaml)")
    ap.add_argument("--report", type=Path, help="report.json, or the output of `check.py --format json` "
                                                "(default: <report dir>/report.json)")
    ap.add_argument("--today", help="YYYY-MM-DD, for the tests; default today")
    ap.add_argument("--format", choices=("text", "json"), default="text")
    args = ap.parse_args(argv)
    root = args.root.resolve()
    args.report_dir = args.report_dir or project_config.output_dir(root)
    source = root / (args.report or args.report_dir / "report.json")
    history = root / args.report_dir / HISTORY_FILE
    now = dt.datetime.now(dt.timezone.utc)
    try:
        today = dt.date.fromisoformat(args.today) if args.today else dt.date.today()
        try:
            data = json.loads(source.read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            raise Unreadable(f"{source.name} could not be read: run local_check.py first ({type(e).__name__})") from e
        try:
            current = reading_from(data, root, now)
        except (KeyError, TypeError, AttributeError) as e:
            raise Unreadable(f"{source.name} is not a report this version understands (missing {e})") from e
        res = compare(current, load_history(history))
        waivers, problem = expiring_waivers(root, project_config.config_path(root), today)
        res["waivers"] = waivers
        if problem:
            res["notes"].append(problem)
        record(history, {**current, "status": res["status"], "waivers": waivers})
    except (Unreadable, OSError, ValueError, project_config.ConfigError) as e:
        res = {"status": None, "error": str(e), "exit_code": 2}
        print(json.dumps(res, ensure_ascii=False, indent=2) if args.format == "json" else f"trend: cannot tell: {e}")
        return 2
    res["exit_code"] = EXIT[res["status"]]
    print(json.dumps(res, ensure_ascii=False, indent=2) if args.format == "json" else render_text(res))
    return res["exit_code"]


if __name__ == "__main__":
    sys.exit(main())
