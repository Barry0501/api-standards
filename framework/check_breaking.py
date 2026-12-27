#!/usr/bin/env python3
"""API-11: no unapproved breaking change in the spec. Compares each spec with the same spec at the merge base, with
oasdiff (pinned in tools.lock, installed by scripts/toolchain.py). Tier 2 code: check.py runs it as a subprocess.

    python3 <api-standards>/framework/check_breaking.py --root . --base-root <tree at the merge base> \\
        --oasdiff <path> --spec public=api/public.openapi.yaml [--base-spec api/old.openapi.yaml] \\
        [--approvals api-standards/breaking-changes.yaml] [--format json]

What it does, per spec:
  1. Resolve every `$ref` and fold the server path (`servers: [{url: /v1}]`) into the path keys, so an operation is
     known by the path a client calls (`/v1/orders`), and a change of server prefix cannot hide. `deprecated` and
     `x-stability-level` are taken out, because oasdiff forgives breaks behind them. oasdiff then gets
     self-contained files and may not follow any external reference.
  2. `oasdiff breaking` lists the breaking changes; `oasdiff changelog` tells a minor change from a patch.
  3. A breaking change is a finding for API-11, unless an approval names it (`api-standards/breaking-changes.yaml`,
     `standards/breaking-changes.yaml` in a service set up before that folder, or `paths.breaking_changes` when the
     config sets it: one operation, one oasdiff change id, a reason, an approver, at most 30 days). An AI never writes
     an approval.
  A new major version next to the old one (`/v2` beside `/v1`) changes nothing in `/v1`, so it is no finding and
  the run is `major`. Removing `/v1` is a finding for every operation it had, unless approved: also when it was
  deprecated first (oasdiff still names the change `...-without-deprecation`, as it is not shown the marker).

Classification of the run, as `design-os ds diff` does: `major` when any change is breaking or a new major version
appears, `minor` when operations or optional fields were added (or a spec is new), `patch` otherwise.

Exit code: 0 no unapproved breaking change, 1 findings, 2 the check could not run (a spec that oasdiff cannot read,
a bad approvals file). Findings are the shared format of scripts/engine.py; check.py writes them to
findings/framework.breaking.jsonl. Never reads the network and never writes outside a temporary directory.
"""
from __future__ import annotations

import argparse
import datetime as dt
import fnmatch
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

import yaml

HERE = Path(__file__).resolve().parent
STANDARDS = HERE.parent
sys.path.insert(0, str(STANDARDS / "scripts"))
import engine  # noqa: E402  (tier 2 may use tier 1)
import resolve_spec  # noqa: E402

RULE = "API-11"
TOOL = "oasdiff"
HTTP_METHODS = ("get", "post", "put", "patch", "delete", "head", "options", "trace")
VERSION_SEGMENT = re.compile(r"^/v(\d+)(?:/|$)")
APPROVAL_MAX_DAYS = 30
APPROVAL_KEYS = ("id", "operation", "change", "reason", "approved_by", "created", "expires")
OASDIFF_TIMEOUT = 120
CLASSES = ("patch", "minor", "major")


class Problem(Exception):
    """The check could not run: exit 2."""


# ---------- specs -> the files oasdiff reads ----------

def server_prefix(doc: dict, rel: str) -> str:
    """The path every operation of the spec is served under: `/v1` for `servers: [{url: /v1}]`, `""` for none."""
    prefixes = set()
    for s in doc.get("servers") or []:
        url = s.get("url") if isinstance(s, dict) else None
        if not isinstance(url, str):
            raise Problem(f"{rel}: every server needs a url")
        path = urlsplit(url).path if "://" in url else url.split("?")[0].split("#")[0]
        if "{" in path:
            raise Problem(f"{rel}: server url {url!r} has a variable in its path, so the path a client calls is not known")
        path = path.strip("/")
        prefixes.add(f"/{path}" if path else "")
    if len(prefixes) > 1:
        raise Problem(f"{rel}: the servers have different paths ({', '.join(sorted(p or '/' for p in prefixes))}), so the "
                      "path a client calls is not known")
    return prefixes.pop() if prefixes else ""


def without_leniency(node, names: bool = False):
    """The document without the two markers that make oasdiff forgive a break: with `deprecated: true` an operation,
    field or parameter may be removed, and an operation marked `x-stability-level: alpha|draft` may change in any way.
    The conventions know neither exception, so oasdiff is shown neither: everything counts as in use by clients.
    `names` says the keys of this mapping are field names, so a field that is called `deprecated` stays."""
    if isinstance(node, dict):
        return {k: without_leniency(v, not names and k in ("properties", "patternProperties")) for k, v in node.items()
                if names or not (k == "x-stability-level" or (k == "deprecated" and isinstance(v, bool)))}
    if isinstance(node, list):
        return [without_leniency(v) for v in node]
    return node


def effective(path: Path, rel: str) -> tuple[dict, dict[str, str]]:
    """(the spec with $refs resolved and the server path folded into the path keys, {folded key: key in the spec})."""
    resolve_spec._cache.clear()
    try:
        raw = resolve_spec.load(path)
        if not isinstance(raw, dict) or not isinstance(raw.get("paths") or {}, dict):
            raise Problem(f"{rel}: not an OpenAPI document with a paths mapping")
        doc = without_leniency(resolve_spec.resolve(raw, path))
    except (OSError, yaml.YAMLError, KeyError, IndexError, TypeError, ValueError) as e:
        raise Problem(f"{rel}: could not be read with its $refs: {str(e).splitlines()[0] if str(e) else type(e).__name__}") from e
    prefix = server_prefix(doc, rel)
    original = {}
    folded = {}
    for key, item in (doc.get("paths") or {}).items():
        folded[prefix + key] = item
        original[prefix + key] = key
    doc["paths"] = folded
    doc.pop("servers", None)
    return doc, original


def versions(doc: dict) -> set[int]:
    return {int(m.group(1)) for k in doc.get("paths") or {} if (m := VERSION_SEGMENT.match(k))}


def write_json(doc: dict, dest: Path) -> Path:
    dest.write_text(json.dumps(doc, ensure_ascii=False, sort_keys=True, default=str), encoding="utf-8")
    return dest


# ---------- oasdiff ----------

def run_oasdiff(oasdiff: Path, command: str, base: Path, head: Path, work: Path) -> list[dict]:
    """The changes oasdiff lists for `breaking` or `changelog`. Runs in an empty directory with an empty home, so no
    .oasdiff config of the machine or the repo changes the result."""
    env = {"PATH": os.environ.get("PATH", ""), "HOME": str(work), "NO_COLOR": "1"}
    try:
        p = subprocess.run([str(oasdiff), command, str(base), str(head), "--format", "json",
                            "--allow-external-refs=false"], cwd=work, env=env, capture_output=True, text=True,
                           timeout=OASDIFF_TIMEOUT)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise Problem(f"oasdiff {command} did not finish: {e}") from e
    if p.returncode != 0:
        said = (p.stderr or p.stdout).strip().splitlines()[-3:]
        raise Problem(f"oasdiff {command} failed (exit {p.returncode}): {' | '.join(said)}")
    text = p.stdout.strip()
    if text in ("", "null"):
        return []
    try:
        changes = json.loads(text)
    except ValueError as e:
        raise Problem(f"oasdiff {command} printed something that is not JSON: {text[:200]!r}") from e
    if not isinstance(changes, list) or not all(isinstance(c, dict) and isinstance(c.get("id"), str) for c in changes):
        raise Problem(f"oasdiff {command} printed JSON that is not a list of changes")
    return changes


# ---------- approvals ----------

def _date(value, where: str) -> dt.date:
    if isinstance(value, dt.date):
        return value
    try:
        return dt.date.fromisoformat(str(value))
    except ValueError as e:
        raise Problem(f"{where}: {value!r} is not a date (YYYY-MM-DD)") from e


def load_approvals(path: Path | None, rel: str, today: dt.date) -> list[dict]:
    """The approvals of the breaking-changes file (`paths.breaking_changes`). A missing file is no approval; a
    malformed one is exit 2, never a silent 'approve nothing' or 'approve everything'."""
    if path is None or not path.exists():
        return []
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError, UnicodeDecodeError) as e:
        raise Problem(f"{rel}: not valid YAML: {str(e).splitlines()[0]}") from e
    if not isinstance(raw, dict) or set(raw) - {"version", "approvals"}:
        raise Problem(f"{rel}: expected a mapping with `approvals` (and optionally `version`)")
    entries = raw.get("approvals") or []
    if not isinstance(entries, list):
        raise Problem(f"{rel}: approvals must be a list")
    out, seen = [], set()
    for n, e in enumerate(entries, 1):
        where = f"{rel} approvals[{n}]"
        if not isinstance(e, dict):
            raise Problem(f"{where}: must be a mapping with {', '.join(APPROVAL_KEYS)}")
        if sorted(set(e) - set(APPROVAL_KEYS)):
            raise Problem(f"{where}: unknown key(s) {', '.join(sorted(set(e) - set(APPROVAL_KEYS)))}")
        missing = [k for k in APPROVAL_KEYS if e.get(k) in (None, "")]
        if missing:
            raise Problem(f"{where}: missing {', '.join(missing)}")
        for k in ("id", "operation", "change", "reason", "approved_by"):
            if not isinstance(e[k], str) or not e[k].strip():
                raise Problem(f"{where}: {k} must be text")
        if e["id"] in seen:
            raise Problem(f"{where}: id {e['id']} is used twice")
        seen.add(e["id"])
        if not re.fullmatch(r"[a-z][a-z0-9-]*", e["change"]):
            raise Problem(f"{where}: change must be one oasdiff change id such as response-required-property-removed "
                          "(no wildcard: an approval covers one kind of change)")
        m = re.fullmatch(r"(\*|[A-Za-z]+) (/\S*)", e["operation"].strip())
        if not m or (m.group(1) != "*" and m.group(1).lower() not in HTTP_METHODS):
            raise Problem(f"{where}: operation must be `METHOD /path` (`*` and a path glob are allowed), got {e['operation']!r}")
        created, expires = _date(e["created"], f"{where} created"), _date(e["expires"], f"{where} expires")
        if created > today + dt.timedelta(days=1):
            raise Problem(f"{where}: created ({created}) is more than one day after today ({today}): an approval is dated "
                          "the day the owner gives it (one day of tolerance for time zones ahead of UTC)")
        if expires < created or (expires - created).days > APPROVAL_MAX_DAYS:
            raise Problem(f"{where}: expires must be within {APPROVAL_MAX_DAYS} days after created")
        out.append({"id": e["id"], "method": m.group(1).upper(), "pattern": m.group(2), "change": e["change"],
                    "expires": expires, "used": False})
    return out


def approval_for(approvals: list[dict], method: str, path: str, change_id: str, today: dt.date) -> dict | None:
    for a in approvals:
        if (a["change"] == change_id and a["method"] in ("*", method.upper()) and fnmatch.fnmatchcase(path, a["pattern"])
                and a["expires"] >= today):
            a["used"] = True
            return a
    return None


# ---------- the run ----------

def classify(breaking: list, changelog: list, new_versions: set, is_new: bool) -> str:
    if breaking or new_versions:
        return "major"
    if is_new or any(c.get("level") == 1 and re.search(r"added|new", c["id"]) for c in changelog):
        return "minor"
    return "patch"


def run(root: Path, base_root: Path, oasdiff: Path, specs: list[tuple[str, str]], base_specs: list[str],
        approvals_rel: str | None, today: dt.date) -> dict:
    approvals = load_approvals(root / approvals_rel if approvals_rel else None, approvals_rel or "", today)
    notes: list[str] = []
    findings: list[dict] = []
    approved: list[dict] = []
    reports: list[dict] = []
    head_rels = {rel for _, rel in specs}
    removed = sorted(r for r in base_specs if r not in head_rels and (base_root / r).is_file())
    for r in sorted(r for r in base_specs if r not in head_rels and not (base_root / r).is_file()):
        notes.append(f"{r} is listed for the base but is not in the tree at the merge base: nothing to compare")

    with tempfile.TemporaryDirectory(prefix="api-standards-breaking-") as tmp:
        work = Path(tmp)
        jobs = [(name, rel, "compared") for name, rel in specs] + [(Path(r).stem, r, "removed") for r in removed]
        for n, (name, rel, kind) in enumerate(jobs):
            base_file = base_root / rel
            if kind == "compared" and not base_file.is_file():
                reports.append({"name": name, "path": rel, "status": "new", "class": "minor", "breaking": 0, "approved": 0})
                notes.append(f"{rel}: new in this change, so there is nothing to compare it with")
                continue
            base_doc, base_keys = effective(base_file, rel + " (at the merge base)")
            if kind == "removed":
                head_doc, head_keys = {k: v for k, v in base_doc.items() if k != "paths"} | {"paths": {}}, {}
            else:
                head_doc, head_keys = effective(root / rel, rel)
            base_json = write_json(base_doc, work / f"{n}-base.json")
            head_json = write_json(head_doc, work / f"{n}-head.json")
            breaking = run_oasdiff(oasdiff, "breaking", base_json, head_json, work)
            changelog = run_oasdiff(oasdiff, "changelog", base_json, head_json, work)
            new_versions = versions(head_doc) - versions(base_doc)
            kept = used = 0
            for c in sorted(breaking, key=lambda c: (c.get("path", ""), c.get("operation", ""), c["id"], c.get("text", ""))):
                method, path = str(c.get("operation") or "").upper(), c.get("path")
                hit = approval_for(approvals, method, path, c["id"], today) if method and path else None
                if hit:
                    used += 1
                    approved.append({"approval": hit["id"], "spec": name, "operation": f"{method} {path}", "change": c["id"]})
                    continue
                kept += 1
                orig = head_keys.get(path) or base_keys.get(path) or path
                what = f"{method} {path}" if method and path else str(c.get("section") or "the spec")
                parts = ["paths", orig, method.lower()] if method and path else [str(c.get("section") or "info")]
                findings.append(engine.finding(
                    RULE, TOOL, c["id"], name, engine.spec_target(name, parts), rel,
                    f"{c.get('text', c['id'])} ({what}, oasdiff {c['id']}): clients of this version break. Add the change "
                    f"under a new major version next to this one (the old version keeps running), or agree it with the "
                    f"clients and have an owner record an approval in {approvals_rel or 'the breaking-changes file'}"))
            reports.append({"name": name, "path": rel, "status": kind, "breaking": kept, "approved": used,
                            "class": classify(breaking, changelog, new_versions, False),
                            "new_versions": [f"v{v}" for v in sorted(new_versions)]})
    for a in approvals:
        if not a["used"]:
            notes.append(f"approval {a['id']} matches no breaking change" + (" and has expired" if a["expires"] < today else "")
                         + ": remove it")
    findings.sort(key=lambda f: (f["spec"] or "", f["target"], f["tool_id"], f["message"]))
    seen, unique = set(), []
    for f in findings:
        key = json.dumps(f, sort_keys=True)
        if key not in seen:
            seen.add(key)
            unique.append(f)
    overall = max((r["class"] for r in reports), key=CLASSES.index, default="patch")
    return {"exit_code": 1 if unique else 0, "classification": overall, "specs": reports, "findings": unique,
            "approved": approved, "notes": notes}


def render_text(res: dict) -> str:
    lines = [f"api-standards breaking changes (API-11): {res['classification']}"]
    for s in res["specs"]:
        lines.append(f"  {s['path']}: {s['status']}, {s['class']}, {s['breaking']} unapproved, {s['approved']} approved")
    lines += [f"  {f['message']}" for f in res["findings"]] + [f"  note: {n}" for n in res["notes"]]
    lines.append({0: "PASS: no unapproved breaking change", 1: f"FAIL: {len(res['findings'])} unapproved breaking change(s)"}
                 .get(res["exit_code"], "INCOMPLETE: " + str(res.get("error", ""))))
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", type=Path, required=True, help="the service repo (the head: the working tree)")
    ap.add_argument("--base-root", type=Path, required=True, help="the repo as it was at the merge base")
    ap.add_argument("--oasdiff", type=Path, required=True, help="the pinned oasdiff binary (scripts/toolchain.py)")
    ap.add_argument("--spec", action="append", default=[], metavar="NAME=PATH", help="a spec of the head, path from --root")
    ap.add_argument("--base-spec", action="append", default=[], metavar="PATH",
                    help="a spec the base had, path from --base-root; one the head no longer lists counts as removed")
    ap.add_argument("--approvals", metavar="PATH", help="the approvals file, path from --root (a missing file approves nothing)")
    ap.add_argument("--today", help="YYYY-MM-DD, for the tests; default today")
    ap.add_argument("--format", choices=("text", "json"), default="text")
    args = ap.parse_args(argv)
    try:
        specs = []
        for s in args.spec:
            name, sep, rel = s.partition("=")
            if not sep or not name or not rel:
                raise Problem(f"--spec wants NAME=PATH, got {s!r}")
            specs.append((name, rel))
        if not specs:
            raise Problem("no --spec given: nothing to compare")
        if not args.oasdiff.is_file():
            raise Problem(f"oasdiff not found at {args.oasdiff}")
        res = run(args.root.resolve(), args.base_root.resolve(), args.oasdiff, specs, args.base_spec or [r for _, r in specs],
                  args.approvals, dt.date.fromisoformat(args.today) if args.today else dt.date.today())
    except Problem as e:
        res = {"exit_code": 2, "error": str(e), "classification": None, "specs": [], "findings": [], "approved": [], "notes": []}
    print(json.dumps(res, ensure_ascii=False, indent=2) if args.format == "json" else render_text(res))
    return res["exit_code"]


if __name__ == "__main__":
    sys.exit(main())
