#!/usr/bin/env python3
"""Group 2 gate: a warning passes only when a recorded, approved exception exists.

Reads Spectral results (spectral lint -f json) and the exception register api/exceptions.yaml.
- Group 1 errors (severity 0): always fail. There are no exceptions for Group 1.
- Group 2 warnings (severity 1): fail if no exception entry matches, or the entry is past its review date.
- Group 3 info (severity 2, 3): printed only.
Approval is enforced by CODEOWNERS, which requires a backend lead to approve every change to api/exceptions.yaml.

    python3 check_exceptions.py --results spectral.json --exceptions api/exceptions.yaml
"""
import argparse
import datetime as dt
import json
import sys
from pathlib import Path

import yaml

REQUIRED_FIELDS = ["id", "rule", "target", "reason", "risk", "plan", "approved_by", "review_date"]
OWN_RULE_PREFIXES = ("gen-", "url-", "mth-", "sts-", "res-", "dat-", "err-", "col-", "hdr-", "ver-", "rel-")


def target_of(result: dict) -> str:
    """Normalize the location into a string like 'paths./v1/orders.get...' for prefix matching."""
    return ".".join(str(p) for p in result.get("path", []))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", required=True, type=Path)
    ap.add_argument("--exceptions", type=Path)
    ap.add_argument("--today", help="YYYY-MM-DD, used by tests")
    args = ap.parse_args()

    today = dt.date.fromisoformat(args.today) if args.today else dt.date.today()
    results = json.loads(args.results.read_text(encoding="utf-8") or "[]")
    entries = []
    if args.exceptions and args.exceptions.exists():
        entries = (yaml.safe_load(args.exceptions.read_text(encoding="utf-8")) or {}).get("exceptions") or []

    problems: list[str] = []
    for e in entries:
        missing = [f for f in REQUIRED_FIELDS if not e.get(f)]
        if missing:
            problems.append(f"Exception {e.get('id', '?')} is missing fields: {', '.join(missing)}")
            continue
        review = e["review_date"] if isinstance(e["review_date"], dt.date) else dt.date.fromisoformat(str(e["review_date"]))
        e["_expired"] = review < today

    used = set()
    for r in results:
        code = str(r.get("code", ""))
        sev = r.get("severity")
        where = target_of(r)
        if sev == 0:
            problems.append(f"[Group 1] {code}: {r.get('message')} @ {where}")
        elif sev == 1 and code.startswith(OWN_RULE_PREFIXES):
            match = next((e for e in entries if e.get("rule") == code and where.startswith(str(e.get("target"))) and "_expired" in e), None)
            if match is None:
                problems.append(f"[Group 2] {code}: {r.get('message')} @ {where} — record an exception in api/exceptions.yaml and get it approved by the backend lead")
            elif match["_expired"]:
                problems.append(f"[Group 2] {code}: exception {match['id']} is past its review date ({match['review_date']})")
            else:
                used.add(match["id"])
                print(f"allowed [{match['id']}] {code} @ {where}")
        elif sev in (2, 3):
            print(f"[Group 3] {code}: {r.get('message')} @ {where}")

    for e in entries:
        if "_expired" in e and e["id"] not in used:
            print(f"note: exception {e['id']} no longer matches any warning and can be removed")

    for p in problems:
        print(p)
    if problems:
        print("Each code links to its rule: api-standards/docs/rules.md#<code>. Groups: api-standards/rules/registry.yaml; exceptions: api-standards/README.md#project-config")
    print(f"check_exceptions: {len(results)} results, {len(problems)} problems")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
