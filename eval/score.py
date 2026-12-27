"""Score review reports against the answer keys.

usage: python3 eval/score.py [runs dir] [keys dir] [--json out.json]
       defaults: eval/runs and eval/keys

A report is eval/runs/<date>-<sample>-<A|B>-<n>.md and must have a "## Violations" table whose columns are
rule | file:line | endpoint | finding.

A finding hits a bug when it shares a rule with the bug (rules + also_counts) and either points at a bug location
(same file, within WINDOW lines) or names an endpoint the bug lists. A finding that hits no planted bug but matches
an `unplanted` entry of the key is a true finding outside recall. Everything left is printed for a person to judge:
false positive, `ambiguous` item, or a real defect to add to `unplanted` (README, "Answer key changes").

Recall alone rewards a report that names everything, so each run also shows its precision (findings that hit a planted
or unplanted violation, of all findings: a lower bound until the `?` lines are judged) and how many of the other
findings name an endpoint the key lists as clean. A row naming more than MAX_RULES codes hits nothing.

Exit code: 0 scored, 2 a report has no "## Violations" table (or there is no report): it was not scored.
"""
import json
import re
import sys
from pathlib import Path

import yaml

WINDOW = 6
MAX_RULES = 3   # the saved runs name at most 2 codes in a row
RULE_RE = re.compile(r"\b(?:GEN|URL|MTH|STS|RES|DAT|ERR|COL|HDR|REL)-\d{3}\b|\bNC-(?:TENANT|AUTHZ|SENSITIVE)\b")
LOC_RE = re.compile(r"([\w./-]+\.(?:js|py|sql|yaml|yml)):(\d+(?:\s*[-–]\s*\d+)?(?:\s*,\s*\d+(?:\s*[-–]\s*\d+)?)*)")
EP_RE = re.compile(r"\b(GET|POST|PUT|PATCH|DELETE)\s+(/[\w/{}:.\-]*)")
NAME_RE = re.compile(r"^(?:\d{4}-\d{2}-\d{2}-)?(?P<sample>.+)-(?P<cond>[AB])-(?P<n>\d+)$")


def norm_path(path: str) -> str:
    path = re.sub(r":(\w+)", r"{\1}", path)
    path = re.sub(r"\{[^}]+\}", "{}", path)
    return path.rstrip("/") or "/"


def endpoints_in(text: str) -> set[str]:
    return {f"{m.group(1)} {norm_path(m.group(2))}" for m in EP_RE.finditer(text)}


def locations_in(text: str) -> list[tuple[str, int, int]]:
    locs = []
    for m in LOC_RE.finditer(text):
        for part in m.group(2).split(","):
            bounds = [int(x) for x in re.split(r"\s*[-–]\s*", part.strip())]
            locs.append((m.group(1).lstrip("./"), bounds[0], bounds[-1]))
    return locs


def violations_section(report: str) -> str | None:
    """The text of "## Violations", or None when the report has no such section with a table in it."""
    m = re.search(r"^##\s*Violations\s*$(.*?)(?=^##\s|\Z)", report, re.M | re.S)
    return m.group(1) if m and re.search(r"^\s*\|", m.group(1), re.M) else None


def parse_violations(report: str) -> list[dict]:
    section = violations_section(report)
    if section is None:
        return []
    rows = []
    for line in section.splitlines():
        if not line.strip().startswith("|") or re.match(r"^\|\s*:?-{2,}", line.strip()):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if cells and cells[0].lower() in ("rule", "rules"):
            continue
        text = " | ".join(cells)
        rules = set(RULE_RE.findall(cells[0])) or set(RULE_RE.findall(text))
        locs = locations_in(cells[1] if len(cells) > 1 else text)
        eps = endpoints_in(cells[2] if len(cells) > 2 else "") | endpoints_in(cells[3] if len(cells) > 3 else "")
        rows.append({"raw": text, "rules": rules, "locs": locs, "endpoints": eps})
    return rows


def index(entries: list[dict]) -> list[dict]:
    out = []
    for bug in entries:
        locs = []
        for loc in bug["locations"]:
            mm = re.match(r"(.+?):(\d+)$", loc)
            locs.append((mm.group(1), int(mm.group(2))) if mm else (loc, None))
        eps = set()
        for ep in bug.get("endpoints", []):
            eps |= endpoints_in(ep)
        out.append({
            "id": bug["id"],
            "rules": set(bug["rules"]) | set(bug.get("also_counts", [])),
            "locs": locs,
            "endpoints": eps,
        })
    return out


def matches(finding: dict, bug: dict) -> bool:
    if not finding["rules"] & bug["rules"]:
        return False
    for f_file, f_start, f_end in finding["locs"]:
        for b_file, b_line in bug["locs"]:
            same_file = f_file.endswith(b_file) or b_file.endswith(f_file)
            if same_file and (b_line is None or f_start - WINDOW <= b_line <= f_end + WINDOW):
                return True
    return bool(finding["endpoints"] & bug["endpoints"])


def score(report_path: Path, key: dict) -> dict:
    findings = parse_violations(report_path.read_text(encoding="utf-8"))
    bugs = index(key["bugs"])
    extra = index(key.get("unplanted", []))
    clean = {e for ep in key.get("clean_endpoints", []) for e in endpoints_in(ep)}
    hit, true_extra, unmatched = {}, {}, []
    matched = on_clean = too_many = 0
    for f in findings:
        if len(f["rules"]) > MAX_RULES:
            too_many += 1
            f = {**f, "rules": set()}
        ids = [b["id"] for b in bugs if matches(f, b)]
        if ids:
            matched += 1
            for i in ids:
                hit.setdefault(i, []).append(f["raw"])
            continue
        ids = [u["id"] for u in extra if matches(f, u)]
        if ids:
            matched += 1
            for i in ids:
                true_extra.setdefault(i, []).append(f["raw"])
        else:
            unmatched.append(f["raw"])
            on_clean += bool(f["endpoints"] & clean)
    return {
        "findings": len(findings),
        "hits": sorted(hit),
        "missed": [b["id"] for b in bugs if b["id"] not in hit],
        "unplanted": sorted(true_extra),
        "unmatched": unmatched,
        "precision": round(matched / len(findings), 3) if findings else None,
        "on_clean_endpoints": on_clean,
        "too_many_codes": too_many,
    }


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if "--json" in sys.argv:
        args.remove(sys.argv[sys.argv.index("--json") + 1])
    here = Path(__file__).resolve().parent
    runs = Path(args[0]) if args else here / "runs"
    keys = Path(args[1]) if len(args) > 1 else here / "keys"
    out, unread = {}, []
    for report in sorted(runs.glob("*.md")):
        m = NAME_RE.match(report.stem)
        if not m:
            print(f"{report.name}: name not <date>-<sample>-<A|B>-<n>.md, skipped")
            continue
        key = yaml.safe_load((keys / f"{m['sample']}.yaml").read_text(encoding="utf-8"))
        if violations_section(report.read_text(encoding="utf-8")) is None:
            unread.append(report.name)
            print(f"{report.stem}: NOT SCORED: no \"## Violations\" table")
            continue
        r = score(report, key)
        out[report.stem] = r
        print(f"{report.stem}: hits {len(r['hits'])}/{len(key['bugs'])}  findings {r['findings']}  "
              f"unplanted {len(r['unplanted'])}  to judge {len(r['unmatched'])}  "
              + (f"precision >= {r['precision']:.0%}  " if r["findings"] else "precision -  ")
              + f"on clean endpoints {r['on_clean_endpoints']}"
              + (f"  rows with over {MAX_RULES} codes {r['too_many_codes']}" if r["too_many_codes"] else ""))
        if r["missed"]:
            print(f"   missed: {' '.join(r['missed'])}")
        if r["unplanted"]:
            print(f"   unplanted: {' '.join(r['unplanted'])}")
        for u in r["unmatched"]:
            print(f"   ? {u[:160]}")
    if "--json" in sys.argv:
        Path(sys.argv[sys.argv.index("--json") + 1]).write_text(json.dumps(out, indent=2, ensure_ascii=False))
    if unread or not out:
        print(f"score.py: {len(unread)} report(s) not scored, {len(out)} scored", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
