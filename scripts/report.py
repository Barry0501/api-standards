#!/usr/bin/env python3
"""Write the report of a local_check.py run: what passed, what failed, what was NOT checked, and what an
independent reviewer (an agent that did not write the code, skill `review`) still has to grade.

local_check.py calls this after the steps ran (unless --no-report). It writes two files, by default into
<service repo>/.api-standards/:

    report.html   for people: one self-contained page (no network, no script), opens in any browser
    report.json   the same content, for tools and for an AI agent to read before it reports back

One report, in layers. The check (the gate) is always there. Every API of the spec is shown by module. Two more
sources are added when they exist, and neither changes the verdict:
    probe-result.json   a probe of the running API (scripts/probe_lib.py): what each API answered
    review.json         the independent review (skill `review`): what reading the code found, per endpoint and chapter

The report never changes the verdict: the exit code of local_check.py is decided before it is written, and a
problem while writing it is a warning only.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import toolchain  # noqa: E402

if __name__ == "__main__":
    toolchain.reexec_in_venv(__file__)

import datetime as dt  # noqa: E402
import hashlib  # noqa: E402
import json  # noqa: E402
import html  # noqa: E402
import re  # noqa: E402
import subprocess  # noqa: E402

import yaml  # noqa: E402

import engine  # noqa: E402
import gate  # noqa: E402
import resolve_spec  # noqa: E402
import runtime_report  # noqa: E402

STANDARDS = toolchain.STANDARDS
DEFAULT_DIR = ".api-standards"
PROBE_FILE = "probe-result.json"     # default names inside the report directory
REVIEW_FILE = "review.json"
REVIEW_VERDICTS = ("PASS", "FAIL", "UNCLEAR")
CHAPTERS = ("GEN", "URL", "MTH", "STS", "RES", "DAT", "ERR", "COL", "HDR", "REL", "NO-CODE")
FIXES_FILE = toolchain.STANDARDS / "rules" / "fixes.yaml"
HEADING = re.compile(r"^### ([A-Z]{2,4}-\d{3}) (.+?)\s*$")
SCAN = re.compile(r"^Scan: (.+?)\s*$")
VERDICT = {0: "PASS", 1: "FAIL", 2: "INCOMPLETE"}

# Rules marked `Scan: CI` that local_check.py does not run (they need a base branch run), so a person must still
# look at them. Same list as CLAUDE.md, step 4.
NOT_RUN_LOCALLY = ("ERR-003",)

# Steps of local_check.py whose rules move to the independent review when the step did not run.
STEP_RULES = {"error codes": ("ERR-002",), "route coverage": ("GEN-001",), "migrations": ("REL-002",)}

# Behaviour only visible while the service runs; no command here can see it (CLAUDE.md, "Notes").
RUNTIME = [
    "Session cookie attributes: `HttpOnly; Secure; SameSite=Lax; Path=/`, name `__Host-<session_cookie_name>`, no `Domain` (HDR-003)",
    "A write with a missing or foreign `Origin` returns `403 FORBIDDEN`, login included; only a request with a bearer token and no session cookie is exempt (HDR-003)",
    "A bearer token expires, is revoked on the server at logout, and is never given to browser code (HDR-003)",
    "The response that carries a token has `Cache-Control: no-store` (HDR-003; the runtime stage sees only a token issuer's refusals)",
    "A refresh token works once; using it again revokes every token of that login (HDR-003)",
    "A write that carries the session cookie and a bearer token returns `400 INVALID_REQUEST` (HDR-003; the runtime stage sends only `GET`), and so does any `GET` a note of the runtime stage names as not shown",
    "Multi-step writes run in one transaction, with no external call inside it (REL-001)",
    "Every write is audited (REL-002)",
    "Permissions are checked per object; another tenant's object returns `404`",
    "`tenant_id` comes only from the authenticated session",
    "The acting user comes only from the authenticated session, never from an ID in the request",
    "Sensitive data is neither returned nor logged",
]


# ---------- which rules produced this report ----------

def rules_id(standards: Path | None = None) -> str:
    """A short hash of the rules and the pinned tools: registry, Spectral ruleset, tools.lock. Two reports with the same
    standards_version but another rules_id were judged by other rules (scripts/trend.py compares only like with like)."""
    base = standards or STANDARDS
    files = [base / "rules" / "registry.yaml", base / "tools.lock"]
    spectral = base / "spectral"   # the folders are skipped by their name inside it, not by where the checkout lives
    files += [p for p in spectral.rglob("*") if p.is_file() and not {"test", "node_modules"} & set(p.relative_to(spectral).parts)]
    h = hashlib.sha256()
    for p in sorted(files):
        h.update(p.relative_to(base).as_posix().encode() + b"\0" + p.read_bytes() + b"\0")
    return h.hexdigest()[:12]


# ---------- what a person must still review ----------

def review_rules(rules_md: Path) -> list[dict]:
    """Rules whose `Scan:` line mentions AI, in the order of docs/rules.md."""
    out, current = [], None
    for line in rules_md.read_text(encoding="utf-8").splitlines():
        h = HEADING.match(line)
        if h:
            current = {"code": h.group(1), "title": h.group(2)}
            continue
        s = SCAN.match(line)
        if s and current:
            scan = s.group(1)
            if "AI" in scan.split():
                out.append({**current, "scan": scan})
            current = None
    return out


def ci_only_rules(rules_md: Path, repo: str, version: str, results: list | None = None) -> list[dict]:
    """ERR-003, plus the rules of every step that did not run (STEP_RULES)."""
    titles = {r["code"]: r["title"] for r in all_rules(rules_md)}
    codes = list(NOT_RUN_LOCALLY)
    graded = {r["code"] for r in review_rules(rules_md)}   # `CI + AI` rules: already in the review's own list
    for name, status, _ in results or []:
        if status == "NOT RUN":
            codes += [c for c in STEP_RULES.get(name, ()) if c not in codes and c not in graded]
    return [{"code": c, "title": titles.get(c, ""), "link": engine.rule_link(c, "conventions", repo, version)}
            for c in codes]


def all_rules(rules_md: Path) -> list[dict]:
    out = []
    for line in rules_md.read_text(encoding="utf-8").splitlines():
        h = HEADING.match(line)
        if h:
            out.append({"code": h.group(1), "title": h.group(2)})
    return out


def review_no_code(rules_md: Path) -> list[str]:
    """Rows of the "Rules without a code" table that an agent must review (Scan column is AI)."""
    text = rules_md.read_text(encoding="utf-8")
    section = text.split('<a id="no-code"></a>', 1)[-1]
    rows = []
    for line in section.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) == 2 and cells[1] == "AI":
            rows.append(cells[0])
    return rows


def review_project(root: Path, cfg: dict) -> list[dict]:
    """The service's own rules (project_rules) that the independent review grades: scan AI or CI + AI."""
    pr = cfg.get("project_rules")
    if not pr:
        return []
    try:
        reg = engine.load_registry_for(cfg, root)
    except engine.ProjectRulesError:
        return []   # the check reported it as a configuration error
    return [{"code": r.code, "title": r.title, "scan": r.scan, "group": r.group,
             "link": engine.rule_link(r.code, "project", "", "", pr["doc"])}
            for r in sorted(reg.rules.values(), key=lambda r: r.code)
            if r.policy == "project" and "AI" in r.scan.split()]


# ---------- fixes, grouped by rule ----------

def load_fixes(path: Path = FIXES_FILE) -> dict:
    """rule code -> {how, example, decision}: what to do about a violation (rules/fixes.yaml)."""
    return (yaml.safe_load(path.read_text(encoding="utf-8")) or {}).get("fixes") or {}


# Where a fix lands (rules/fixes.yaml, `kinds`), in the order the report shows them. ENG-* is the check itself.
KIND_CARD = {"central": "fix in one shared place", "local": "fix where they are", "contract": "change the API contract"}
KIND_ORDER = ("tool", "central", "local", "contract", "other")
KIND_TEXT = {
    "tool": ("The check itself", "Fix these first: until they are fixed, the rest of the run is incomplete."),
    "central": ("Fix once, in a shared place", "One change in shared code (middleware, error handler, request binder, "
                "client or pool config) fixes every endpoint. Clients see no breaking change."),
    "local": ("Fix where it is", "Each endpoint, module, table or spec entry is fixed on its own. Clients see no "
              "breaking change."),
    "contract": ("Changes the API contract: decide first", "The fix changes what existing clients send or receive. "
                 "Agree it with the clients and ship it as a new major version (/v2) or a planned migration. On a new, "
                 "unreleased API these are ordinary edits."),
    "other": ("Other rules", "Framework criteria (API-xx) and project rules: see each rule's text."),
}


def load_kinds(path: Path = FIXES_FILE) -> dict:
    """rule code -> central | local | contract (rules/fixes.yaml, `kinds`)."""
    kinds = (yaml.safe_load(path.read_text(encoding="utf-8")) or {}).get("kinds") or {}
    return {code: kind for kind, codes in kinds.items() for code in codes or []}


def kind_of(rule: str, kinds: dict) -> str:
    return "tool" if rule.startswith("ENG-") else kinds.get(rule, "other")


def path_prefixes(root: Path, specs: list) -> list[str]:
    """Absolute prefixes to cut from every text, so the report reads the same on any machine: the service root and the
    git top level of each spec (a spec outside the root, e.g. passed with --spec, is shown relative to its own repo)."""
    out = {f"{root}/"}
    for s in specs or []:
        d = Path(s).resolve().parent
        try:
            top = subprocess.run(["git", "-C", str(d), "rev-parse", "--show-toplevel"], capture_output=True, text=True, check=True).stdout.strip()
        except (OSError, subprocess.CalledProcessError):
            top = ""
        if top:
            out.add(f"{top}/")
    return sorted(out, key=len, reverse=True)


def shorten(text, prefixes: list[str]):
    if not isinstance(text, str):
        return text
    for p in prefixes:
        text = text.replace(p, "")
    return text


def first_sentence(text: str) -> str:
    m = re.match(r"(.+?[.!?])(\s|$)", text.strip())
    return m.group(1) if m else text.strip()


def fix_groups(findings: list[dict], fixes: dict, prefixes: list[str], kinds: dict | None = None) -> list[dict]:
    """The findings grouped by rule: one thing to do per rule, with the places it applies to, and where its fix lands
    (kind). Ordered: failing first, then by kind (KIND_ORDER), group and rule."""
    kinds = load_kinds() if kinds is None else kinds
    groups: dict[str, dict] = {}
    for f in findings:
        g = groups.setdefault(f["rule"], {"rule": f["rule"], "title": f["rule_title"], "group": f["group"],
                                          "link": f.get("link") or "", "occurrences": []})
        g["occurrences"].append({"status": f["status"], "target": shorten(f["target"], prefixes),
                                 "location": shorten(f.get("location") or "", prefixes),
                                 "message": shorten(f["message"], prefixes), "note": shorten(f.get("note") or "", prefixes)})
    out = []
    for g in groups.values():
        occ = g["occurrences"]
        statuses = {o["status"] for o in occ}
        fix = fixes.get(g["rule"]) or {}
        out.append({**g, "status": "fail" if "fail" in statuses else "exempted" if "exempted" in statuses else "info",
                    "places": len(occ), "failing": sum(1 for o in occ if o["status"] == "fail"),
                    "how": (fix.get("how") or "").strip(), "example": (fix.get("example") or "").rstrip(),
                    "decision": bool(fix.get("decision")), "kind": kind_of(g["rule"], kinds)})
    return sorted(out, key=lambda g: (g["status"] != "fail", KIND_ORDER.index(g["kind"]), g["group"], g["rule"]))


def by_kind(fix_list: list[dict]) -> list[dict]:
    """For report.json: per kind, the failing rules and places, so an agent can plan the work the same way."""
    out = []
    for kind in KIND_ORDER:
        todo = [g for g in fix_list if g["kind"] == kind and g["status"] == "fail"]
        if todo:
            out.append({"kind": kind, "title": KIND_TEXT[kind][0], "meaning": KIND_TEXT[kind][1],
                        "rules": [g["rule"] for g in todo], "places": sum(g["failing"] for g in todo)})
    return out


# ---------- the other layers: spec by module, probe, review ----------

def spec_doc(specs: list) -> dict | None:
    """Every spec of the service as one document (paths, tags, local schemas), for the view by module."""
    doc = {"paths": {}, "tags": [], "components": {"schemas": {}, "responses": {}}}
    for s in specs or []:
        try:
            d = yaml.safe_load(Path(s).read_text(encoding="utf-8"))
        except (OSError, yaml.YAMLError):
            continue
        if not isinstance(d, dict):
            continue
        doc["paths"].update({k: v for k, v in resolve_spec.path_items(d, Path(s)).items() if isinstance(v, dict)})
        doc["tags"] += [x for x in d.get("tags") or [] if isinstance(x, dict)]
        for part in ("schemas", "responses"):
            doc["components"][part].update(((d.get("components") or {}).get(part)) or {})
    return doc if doc["paths"] else None


def load_probe(path: Path) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("version") != 1 or not isinstance(data.get("log"), list):
        raise ValueError(f"{path.name}: not a probe result of version 1 (scripts/probe_lib.py)")
    return data


def load_review(path: Path, commit: str | None) -> dict:
    """review.json written by the review skill. `stale` when it graded another commit than the one checked now."""
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("version") != 1 or data.get("verdict") not in REVIEW_VERDICTS:
        raise ValueError(f"{path.name}: not a review result of version 1 with a verdict {'/'.join(REVIEW_VERDICTS)} "
                         "(skills/review/SKILL.md)")
    graded = str(data.get("commit") or "")
    data["stale"] = bool(commit and graded and not (commit.startswith(graded) or graded.startswith(commit)))
    for v in data.get("violations") or []:
        v["kind"] = v.get("kind") if v.get("kind") in KIND_ORDER else kind_of(str(v.get("rule", "")), load_kinds())
    return data


def unspecced_routes(findings: list) -> list[str]:
    """`METHOD path` of every route the code serves that no spec has (route coverage, GEN-001 route-not-in-spec)."""
    return [f["target"][len("route:"):] for f in findings
            if str(f.get("target", "")).startswith("route:") and f.get("status") in ("fail", "exempted")]


def module_model(specs: list, findings: list, probe: dict | None, review: dict | None):
    doc = spec_doc(specs)
    extra = unspecced_routes(findings)
    if doc is None and not extra:
        return None
    doc = doc or {"paths": {}, "tags": [], "components": {}}
    registry = yaml.safe_load((STANDARDS / "rules" / "registry.yaml").read_text(encoding="utf-8"))["rules"]
    return runtime_report.Model(probe, doc, findings, registry, load_fixes(), "en", review=review, unspecced=extra)


def module_summary(mods) -> list[dict]:
    out = []
    for name, keys in mods.modules.items():
        st = mods.mod_stats(keys)
        out.append({"module": name, "apis": st["n"], "verdict": mods.mod_state(st), "failed": st["bad"],
                    "suspected": st["review"], "passed": st["ok"], "not_tested": st["untested"], "no_spec": st["nospec"], "spec_findings": st["spec"],
                    "runtime_failed_checks": st["cfail"], "review_findings": st["rv"],
                    "apis_by_state": {k: mods.status[k] for k in keys}})
    return out


# ---------- the model ----------

def git_info(root: Path) -> dict:
    def git(*args):
        try:
            p = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, check=True)
            return p.stdout.strip()
        except (OSError, subprocess.CalledProcessError):
            return None

    commit = git("rev-parse", "--short", "HEAD")
    if commit is None:
        return {"commit": None, "branch": None, "dirty": None}
    return {"commit": commit, "branch": git("rev-parse", "--abbrev-ref", "HEAD"), "dirty": bool(git("status", "--porcelain"))}


def gate_result(root: Path, cfg: dict, findings_dir: Path, spec_status: str | None) -> dict | None:
    """The gate's verdict over findings/, but only when the spec step actually produced them in this run."""
    if spec_status not in ("PASS", "FAIL"):
        return None
    try:
        return gate.evaluate(root, cfg, findings_dir, dt.date.today())
    except Exception as e:  # a broken findings file must not break the report
        return {"problems": [f"could not read the findings: {e}"], "findings": [], "counts": {}, "notes": [],
                "stages": [], "partial": False, "standards_version": toolchain.version(), "exit_code": 2}


def build(root: Path, cfg: dict, results: list[tuple[str, str, str]], exit_code: int, findings_dir: Path,
          specs: list | None = None, now: dt.datetime | None = None, probe: Path | None = None,
          review: Path | None = None) -> dict:
    """The report model. `probe` and `review` are optional files; a file that cannot be read is named in
    `layer_errors` and left out, never an error of the run."""
    now = now or dt.datetime.now(dt.timezone.utc)
    spec_status = next((s for n, s, _ in results if n == "spec"), None)
    rules_md = STANDARDS / "docs" / "rules.md"
    repo = cfg.get("standards_repo") or "my-org/api-standards"
    version = toolchain.version()
    checklist = review_rules(rules_md)
    for r in checklist:
        r["link"] = engine.rule_link(r["code"], "conventions", repo, version)
    spec_files = [str(s) for s in specs] if specs else [s["path"] for s in cfg.get("specs", [])]
    pre = path_prefixes(root, spec_files)
    res = gate_result(root, cfg, findings_dir, spec_status)
    fix_list = fix_groups(res["findings"], load_fixes(), pre) if res else []
    if res:  # nothing in the report names a path of this machine
        res["problems"] = [shorten(x, pre) for x in res.get("problems", [])]
        res["notes"] = [shorten(x, pre) for x in res.get("notes", [])]
        for f in res["findings"]:
            for k in ("message", "target", "location", "note"):
                f[k] = shorten(f.get(k), pre)
    git = git_info(root)
    errors, probe_data, review_data = [], None, None
    for name, path, load in (("probe", probe, load_probe), ("review", review, lambda p: load_review(p, git["commit"]))):
        if path is None:
            continue
        try:
            data = load(Path(path))
        except (OSError, ValueError) as e:
            errors.append(f"{name}: {shorten(str(e), pre)}")
            continue
        if name == "probe":
            probe_data = data
        else:
            review_data = {**data, "file": shorten(str(path), pre)}
    mods = None
    try:
        mods = module_model([root / s for s in spec_files], res["findings"] if res else [], probe_data, review_data)
    except Exception as e:  # the view by module is extra: it never breaks the report
        errors.append(f"modules: {e}")
    probe_sum = None
    if probe_data is not None:
        kinds = [r.get("kind") or ("pass" if r.get("ok") else "fail") for r in probe_data.get("results", [])]
        probe_sum = {"file": shorten(str(probe), pre), "title": probe_data.get("meta", {}).get("title"),
                     "generated_at": probe_data.get("meta", {}).get("generated_at"), "requests": len(probe_data["log"]),
                     "checks": len(kinds), "failed": kinds.count("fail"), "suspected": kinds.count("warn"),
                     "could_not_test": kinds.count("skip")}
    return {
        "_mods": mods,
        "generated_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "result": VERDICT[exit_code],
        "exit_code": exit_code,
        "standards_version": version,
        "rules_id": rules_id(),
        "standards_repo": repo,
        "repo_dir": root.name,
        "git": git,
        "specs": [shorten(s, pre) for s in spec_files],
        "steps": [{"name": n, "status": s, "note": shorten(note, pre)} for n, s, note in results],
        "fix_list": fix_list,
        "fix_kinds": by_kind(fix_list),
        "gate": res,
        "not_checked": [{"name": n, "status": s, "note": shorten(note, pre)} for n, s, note in results if s not in ("PASS", "FAIL")],
        "review": {"rules": checklist, "ci_only": ci_only_rules(rules_md, repo, version, results),
                   "no_code": review_no_code(rules_md), "runtime": RUNTIME,
                   "project": review_project(root, cfg)},
        "modules": module_summary(mods) if mods else [],
        "probe": probe_sum,
        "independent_review": review_data,
        "layer_errors": errors,
    }


# ---------- HTML ----------

# Added to the shared page style (runtime_report.CSS): the parts only the check report has.
CSS = """
.hero{display:flex;flex-wrap:wrap;gap:.6rem 1rem;align-items:center;margin:8px 0 4px}.hero .big{font-size:20px;font-weight:700}
.meta{color:var(--mut);margin:2px 0}.meta code{background:none;padding:0}
.badge{display:inline-block;font-weight:700;padding:1px 10px;border-radius:99px;font-size:12.5px;border:1px solid currentColor}
.badge.pass,.s-pass{color:var(--ok);background:var(--okb)}.badge.fail,.s-fail,.s-error{color:var(--bad);background:var(--badb)}
.badge.incomplete,.badge.unclear,.s-not-run,.s-na{color:var(--warn);background:var(--warnb)}
.lead{background:var(--card);border:1px solid var(--line);border-left:5px solid var(--gray);border-radius:10px;padding:12px 16px;margin:12px 0}
.lead.fail{border-left-color:var(--bad)}.lead.pass{border-left-color:var(--ok)}.lead.incomplete,.lead.unclear{border-left-color:var(--warn)}
td.st span{font-weight:600;font-size:12px;padding:1px 9px;border-radius:99px;border:1px solid currentColor;white-space:nowrap}
.finding{background:var(--card);border:1px solid var(--line);border-left:5px solid var(--gray);border-radius:10px;padding:10px 16px;margin:10px 0}
.finding.fail{border-left-color:var(--bad)}.finding.exempted{border-left-color:var(--warn)}.finding.info{border-left-color:var(--acc)}
.finding .head{display:flex;flex-wrap:wrap;gap:4px 10px;align-items:baseline;font-weight:600}
.finding .code{color:var(--bad)}.finding.exempted .code{color:var(--warn)}.finding.info .code{color:var(--acc)}
.finding .state{font-size:11px;font-weight:600;color:var(--mut);text-transform:uppercase;letter-spacing:.04em}
.finding p{margin:4px 0}.finding pre code{background:none;padding:0;white-space:pre}
ol.todo{padding-left:22px}ol.todo li{margin:8px 0}
.badge.decision,.badge.src,[class*="badge kind-"]{font-size:11px;padding:0 8px;margin-left:5px}
.badge.decision,.badge.kind-local{color:var(--acc);background:#edf3fb}.badge.kind-central{color:var(--ok);background:var(--okb)}
.badge.kind-contract{color:var(--warn);background:var(--warnb)}.badge.kind-tool{color:var(--bad);background:var(--badb)}
.badge.kind-other,.badge.src{color:var(--mut);background:var(--grayb)}
h3.kind{margin:22px 0 6px;padding-left:10px;border-left:4px solid var(--line)}
h3.kind-central{border-color:var(--ok)}h3.kind-local{border-color:var(--acc)}h3.kind-contract{border-color:var(--warn)}h3.kind-tool{border-color:var(--bad)}
ul.occ{margin:6px 0 0;padding-left:18px;font-size:13px}ul.occ li{margin:3px 0}
.note{color:var(--mut)}ul.notes{margin:4px 0;padding-left:20px}
label.item{display:flex;gap:8px;align-items:flex-start;padding:4px 0;cursor:pointer}label.item input{margin-top:5px}
.empty{color:var(--mut);font-style:italic}
footer{margin-top:40px;padding-top:12px;border-top:1px solid var(--line);color:var(--mut);font-size:12.5px}
table.grid td.h{text-align:center}
a.kind-card{text-decoration:none;color:var(--ink);border-left:5px solid var(--gray)}a.kind-card:hover{border-color:var(--acc)}
a.kind-card .note{display:block;font-size:11.5px}
ul.plain{list-style:none;padding:0;margin:0}ul.plain li{margin:5px 0}
"""

VERDICT_TEXT = {
    "PASS": "Every step that ran passed. That is not the same as compliant: read \"Not checked in this run\" and "
            "\"Independent review\" below.",
    "FAIL": "At least one convention is broken. Fix the spec or the code (never the rules, the shared schema or the "
            "tools), then run the check again.",
    "INCOMPLETE": "A step could not run, so this is <strong>not</strong> a pass. See \"Not checked in this run\" for "
                  "what is missing.",
}
STATE = {"fail": "failing", "exempted": "exempted", "info": "info"}


def esc(text) -> str:
    return html.escape("" if text is None else str(text), quote=True)


def inline(text) -> str:
    """Escape, then turn `code` spans into <code>. Order matters: the text is never trusted as HTML."""
    return re.sub(r"`([^`]+)`", r"<code>\1</code>", esc(text))


def status_class(status: str) -> str:
    """PASS -> pass, NOT RUN -> not-run, N/A -> na: one class per status, safe in an attribute."""
    return re.sub(r"[^a-z]+", "-", status.lower().replace("/", "")).strip("-")


def link(url, label="rule") -> str:
    if not url or not str(url).startswith(("https://", "http://")):
        return ""
    return f' <a href="{esc(url)}" rel="noopener">{esc(label)}</a>'


def review_items(rv: dict | None) -> list[dict]:
    return [v for v in (rv or {}).get("violations") or [] if isinstance(v, dict)]


def todo_html(todo: list[dict], res, review: list[dict] | None = None) -> str:
    """The short list for someone who has not the time to read the cards: one line per thing to do, from the check
    and, when there is one, from the independent review, grouped by where the fix lands."""
    review = review or []
    if res is None and not review:
        return ""
    if not todo and not review:
        return '<h2 id="todo">To do</h2><p class="empty">Nothing to fix from this run.</p>'
    parts = []
    for kind in KIND_ORDER:
        mine = [g for g in todo if g["kind"] == kind]
        theirs = [v for v in review if v.get("kind") == kind]
        if not mine and not theirs:
            continue
        items = []
        for g in mine:
            what = first_sentence(g["how"]) if g["how"] else g["title"]
            badge = ' <span class="badge decision">Needs a decision</span>' if g["decision"] and kind != "contract" else ""
            items.append(f'<li><a href="#fix-{esc(g["rule"])}"><strong>{esc(g["rule"])}</strong></a> '
                         f'<span class="note">{g["failing"]} place{"s" if g["failing"] != 1 else ""}</span> — {esc(g["title"])}{badge}'
                         f'<br><span class="how-short">{inline(what)}</span></li>')
        for v in theirs:
            n = len(v.get("endpoints") or []) or len(v.get("where") or [])
            items.append(f'<li><a href="#rv-{esc(v.get("rule", ""))}"><strong>{esc(v.get("rule", ""))}</strong></a>'
                         f'<span class="badge src">review</span> <span class="note">{n} place{"s" if n != 1 else ""}</span>'
                         f' — {inline(v.get("what", ""))}'
                         + (f'<br><span class="how-short">{inline(first_sentence(str(v["fix"])))}</span>' if v.get("fix") else "")
                         + "</li>")
        title, meaning = KIND_TEXT[kind]
        places = sum(g["failing"] for g in mine)
        count = f'{len(mine)} rule{"s" if len(mine) != 1 else ""}, {places} place{"s" if places != 1 else ""}' if mine else ""
        count += (", " if mine and theirs else "") + (f"{len(theirs)} from the review" if theirs else "")
        parts.append(f'<h3 class="kind kind-{kind}" id="todo-{kind}">{esc(title)} <span class="note">{count}</span></h3>'
                     f'<p class="note">{esc(meaning)}</p><ol class="todo">{"".join(items)}</ol>')
    lead = (f'{sum(g["failing"] for g in todo)} findings of the check come down to {len(todo)} things to fix'
            + (f', and the independent review adds {len(review)}' if review else "") + ", grouped by where the fix lands.")
    return f'<h2 id="todo">To do</h2><p class="note">{lead}</p>{"".join(parts)}'



def fix_card_html(g: dict) -> str:
    occ = g["occurrences"]
    messages = {o["message"] for o in occ}
    head = (f'<div class="head"><span class="code">{esc(g["rule"])}</span><span>{esc(g["title"])}</span>'
            f'<span class="state">{g["places"]} place{"s" if g["places"] != 1 else ""} · {STATE[g["status"]]}</span>'
            + (f'<span class="badge kind-{g["kind"]}">{esc(KIND_TEXT[g["kind"]][0])}</span>' if g.get("kind") else "")
            + ('<span class="badge decision">Needs a decision</span>' if g["decision"] and g.get("kind") != "contract" else "")
            + f'{link(g["link"])}</div>')
    body = []
    if g["how"]:
        body.append(f'<p class="how"><strong>How to fix.</strong> {inline(g["how"])}</p>')
    else:
        body.append('<p class="note">No fix hint for this rule yet: read the rule text (the link above).</p>')
    if g["example"]:
        body.append(f'<pre><code>{esc(g["example"])}</code></pre>')
    if len(messages) == 1:
        body.append(f'<p>{esc(next(iter(messages)))}</p>')
    rows = []
    for o in occ:
        where = f'<code>{esc(o["target"])}</code>' + (f' <code>{esc(o["location"])}</code>' if o["location"] else "")
        extra = f'<br><span class="note">{esc(o["message"])}</span>' if len(messages) > 1 else ""
        extra += f'<br><span class="note">{esc(o["note"])}</span>' if o["note"] else ""
        rows.append(f'<li>{where}{extra}</li>')
    body.append(f'<ul class="occ">{"".join(rows)}</ul>')
    return f'<section class="finding {esc(g["status"])}" id="fix-{esc(g["rule"])}">{head}{"".join(body)}</section>'


def layers_html(m: dict) -> str:
    """What this report is made of: the check always, a probe and a review when they were given."""
    where = m.get("dir") or DEFAULT_DIR   # the report folder of this service
    rows = [f'<li><strong>Check</strong> (the gate): <span class="badge {m["result"].lower()}">{esc(m["result"])}</span> '
            "the exit code comes from this alone.</li>"]
    pr = m.get("probe")
    if pr:
        rows.append(f'<li><strong>Probe</strong> of the running API, <code>{esc(pr["file"])}</code>'
                    + (f' ({esc(pr["generated_at"])})' if pr.get("generated_at") else "")
                    + f': {pr["requests"]} requests, {pr["checks"]} checks, {pr["failed"]} failed, {pr["suspected"]} suspected. '
                    "Not a gate: it shows what each API answered.</li>")
    else:
        rows.append("<li><strong>Probe</strong>: none in this run. Write one from <code>examples/probe_example.py</code>, run it "
                    f"against a disposable instance and save it as <code>{where}/{PROBE_FILE}</code> (or pass "
                    "<code>--probe</code>); each API then shows what it answered.</li>")
    rv = m.get("independent_review")
    if rv:
        rows.append(f'<li><strong>Independent review</strong>, <code>{esc(rv["file"])}</code>: '
                    f'<span class="badge {rv["verdict"].lower()}">{esc(rv["verdict"])}</span> on commit '
                    f'<code>{esc(rv.get("commit") or "?")}</code>'
                    + (' <strong class="r">— graded another commit than this run: review again.</strong>' if rv.get("stale") else "")
                    + ' <a href="#p-review">open</a></li>')
    else:
        rows.append("<li><strong>Independent review</strong>: none yet. Run the <code>review</code> skill (an agent that did "
                    f"not write the code); it writes <code>{where}/{REVIEW_FILE}</code> and this report shows it.</li>")
    rows += [f'<li class="r">{esc(x)}</li>' for x in m.get("layer_errors") or []]
    return f'<div class="box"><ul class="plain">{"".join(rows)}</ul></div>'


def review_page_html(m: dict) -> str:
    where = m.get("dir") or DEFAULT_DIR   # the report folder of this service
    rv, ck = m.get("independent_review"), m["review"]
    h = ['<div class="page" id="p-review"><div class="crumb"><a href="#p-overview">Overview</a> › Independent review</div>'
         '<h1>Independent review</h1>']
    if not rv:
        h.append('<p class="empty">No review result yet. The <code>review</code> skill writes '
                 f'<code>{where}/{REVIEW_FILE}</code>; run the check again afterwards to see it here.</p>')
    else:
        h.append(f'<div class="hero"><span class="badge {rv["verdict"].lower()}">{esc(rv["verdict"])}</span>'
                 f'<span class="meta">commit <code>{esc(rv.get("commit") or "?")}</code> · <code>{esc(rv["file"])}</code></span></div>')
        if rv.get("stale"):
            h.append('<p class="lead fail">This review graded another commit than the one checked now. Review the changes again.</p>')
        items = review_items(rv)
        h.append(f'<h2>Violations ({len(items)})</h2>' if items else '<h2>Violations</h2><p class="empty">None.</p>')
        for kind in KIND_ORDER:
            mine = [v for v in items if v.get("kind") == kind]
            if not mine:
                continue
            h.append(f'<h3 class="kind kind-{kind}">{esc(KIND_TEXT[kind][0])}</h3>')
            for v in mine:
                where = "".join(f"<li><code>{esc(w)}</code></li>" for w in v.get("where") or [])
                eps = ", ".join(f"<code>{esc(x)}</code>" for x in v.get("endpoints") or [])
                h.append(f'<section class="finding fail" id="rv-{esc(v.get("rule", ""))}"><div class="head">'
                         f'<span class="code">{esc(v.get("rule", ""))}</span><span>{esc(v.get("title", ""))}</span>'
                         f'<span class="badge kind-{kind}">{esc(KIND_TEXT[kind][0])}</span></div>'
                         f'<p>{inline(v.get("what", ""))}</p>'
                         + (f'<p class="how"><strong>How to fix.</strong> {inline(v["fix"])}</p>' if v.get("fix") else "")
                         + (f'<p class="note">Kind changed: {inline(v["kind_note"])}</p>' if v.get("kind_note") else "")
                         + (f"<p>Endpoints: {eps}</p>" if eps else "") + (f'<ul class="occ">{where}</ul>' if where else "")
                         + "</section>")
        unknown = [u for u in rv.get("unknown") or [] if isinstance(u, dict)]
        if unknown:
            h.append(f'<h2>Cannot be determined ({len(unknown)})</h2><ul class="notes">'
                     + "".join(f'<li><strong>{esc(u.get("cell", ""))}</strong> {inline(u.get("why", ""))}'
                               + (f' <span class="note">Would settle it: {inline(u["settle"])}</span>' if u.get("settle") else "")
                               + "</li>" for u in unknown) + "</ul>")
        eps = [x for x in rv.get("endpoints") or [] if isinstance(x, dict)]
        if eps:
            cols = list(CHAPTERS) + sorted({c for x in eps for c in (x.get("cells") or {})} - set(CHAPTERS))
            cls = {"pass": "ok", "fail": "bad", "unknown": "review", "na": "none"}
            head = "".join(f"<th class='rot'><span>{esc(c)}</span></th>" for c in cols)
            body = ""
            for x in eps:
                cells = x.get("cells") or {}
                body += (f"<tr><th class='rl'>{esc(x.get('method', ''))} {esc(x.get('path', ''))}</th>"
                         + "".join(f"<td class='h {cls.get(str(cells.get(c, '')).lower(), 'none')}' "
                                   f"title='{esc(c)}: {esc(cells.get(c, '—'))}'></td>" for c in cols) + "</tr>")
            h.append(f"<h2>By endpoint and chapter ({len(eps)} endpoints)</h2><div class='sub'>Green: pass. Red: fail. "
                     f"Yellow: cannot be determined. Grey: does not apply.</div><table class='heat grid'><tr><th></th>{head}</tr>{body}</table>")
    # the checklist the review must cover
    h.append('<h2 id="review">What the review must cover</h2><p class="note">No command checks these. An agent that did not write '
             "the code grades them (the <code>review</code> skill); tick each one after reading the spec and the code, and say "
             "which you could not review. (Ticks are not saved.)</p>"
             "<h3>Rules marked <code>AI</code> or <code>CI + AI</code></h3>")
    h.append("".join(f'<label class="item"><input type="checkbox"><span><strong>{esc(r["code"])}</strong> {esc(r["title"])} '
                     f'<span class="note">Scan: {esc(r["scan"])}</span>{link(r.get("link"))}</span></label>' for r in ck["rules"]))
    h.append("<h3>Rules marked <code>CI</code> that this command does not run</h3>")
    h.append("".join(f'<label class="item"><input type="checkbox"><span><strong>{esc(r["code"])}</strong> {esc(r["title"])}'
                     f'{link(r.get("link"))}</span></label>' for r in ck["ci_only"]))
    if ck.get("project"):
        h.append("<h3>The project's own rules marked <code>AI</code> or <code>CI + AI</code></h3>")
        h.append("".join(f'<label class="item"><input type="checkbox"><span><strong>{esc(r["code"])}</strong> {esc(r["title"])} '
                         f'<span class="note">Scan: {esc(r["scan"])}</span> <code>{esc(r["link"])}</code></span></label>'
                         for r in ck["project"]))
    h.append("<h3>Rules without a code</h3>")
    h.append("".join(f'<label class="item"><input type="checkbox"><span>{inline(row)}</span></label>' for row in ck["no_code"]))
    h.append("<h3>Runtime behaviour (needs tests, not a spec check)</h3>")
    h.append("".join(f'<label class="item"><input type="checkbox"><span>{inline(row)}</span></label>' for row in ck["runtime"]))
    h.append("</div>")
    return "".join(h)


def render_html(m: dict) -> str:
    g, res, rv = m["git"], m["gate"], m["review"]
    mods = m.get("_mods")
    ms = runtime_report.sections(mods, merged=True) if mods is not None else None
    where = f"<code>{esc(m['repo_dir'])}</code>"
    if g["commit"]:
        where += f" · branch <code>{esc(g['branch'])}</code> · commit <code>{esc(g['commit'])}</code>"
        where += " (uncommitted changes)" if g["dirty"] else ""
    specs = ", ".join(f"<code>{esc(s)}</code>" for s in m["specs"]) or "(none)"
    kind = m["result"].lower()
    failing = sum(c["fail"] for c in res["counts"].values()) if res and res.get("counts") else None
    ran = [s for s in m["steps"] if s["status"] in ("PASS", "FAIL")]
    todo = [g for g in m["fix_list"] if g["status"] == "fail"]
    rv_items = review_items(m.get("independent_review"))
    cards = [(f"{len(ran)}/{len(m['steps'])}", "steps ran", ""), (str(len(m["not_checked"])), "steps not checked", "")]
    if failing is not None:
        cards = [(str(failing), "failing findings", "bad"), (str(len(todo)), "things to fix", "")] + [
            (str(sum(1 for g in todo if g["kind"] == k)), KIND_CARD[k], "") for k in ("central", "local", "contract")
            if any(g["kind"] == k for g in todo)] + cards
    if m.get("independent_review"):
        cards.append((str(len(rv_items)), "found by the review", "bad" if rv_items else "ok"))
    cards.append((str(len(rv["rules"]) + len(rv["ci_only"]) + len(rv.get("project") or [])), "rules for independent review", ""))

    # ---- overview: what this is, the gist, the modules; the full lists live on their own pages
    by_kind = {k: (sum(1 for g in todo if g["kind"] == k), sum(1 for v in rv_items if v.get("kind") == k)) for k in KIND_ORDER}
    gist = [f'<li><strong>Check</strong> <span class="badge {kind}">{esc(m["result"])}</span> '
            + (f'{failing} failing findings, {len(todo)} things to fix.' if failing is not None else "no findings were read in this run.")
            + "</li>"]
    if mods is not None:
        st = {s: sum(1 for v in mods.status.values() if v == s) for s in ("ok", "review", "bad", "untested", "nospec")}
        specced = len(mods.ops) - st["nospec"]
        mods_spec = sum(1 for keys in mods.modules.values() if any(k not in mods.nospec for k in keys))
        if st["nospec"]:
            gist.append(f'<li><strong class="r">Only {specced} of the {len(mods.ops)} routes the code serves have a spec</strong> '
                        f'({mods_spec} of {len(mods.modules)} modules). The other {st["nospec"]} are listed under their module as '
                        '"No spec": nothing in this report checked them. Write their spec first (GEN-001).</li>')
        gist.append(f"<li><strong>{specced} APIs</strong> with a spec: {st['bad']} failed, "
                    f"{st['review']} to review, {st['ok']} passed, {st['untested']} not tested. An API fails when the spec, "
                    "the probe or the review says so.</li>")
    pr = m.get("probe")
    if pr:
        gist.append(f'<li><strong>Probe</strong>: {pr["requests"]} requests to the running API, {pr["checks"]} checks, '
                    f'{pr["failed"]} failed.</li>')
    rvd = m.get("independent_review")
    if rvd:
        gist.append(f'<li><strong>Independent review</strong> <span class="badge {rvd["verdict"].lower()}">{esc(rvd["verdict"])}</span> '
                    f'{len(rv_items)} violations, {len([u for u in rvd.get("unknown") or []])} cells it could not determine'
                    + (' — <strong class="r">it graded another commit: review again</strong>' if rvd.get("stale") else "") + ".</li>")
    land = [f'<a class="kpi kind-card" href="#todo-{k}"><b>{a + b}</b><span>{esc(KIND_TEXT[k][0])}</span>'
            f'<span class="note">{a} from the check{f", {b} from the review" if b else ""}</span></a>'
            for k in ("tool", "central", "local", "contract", "other") for a, b in [by_kind[k]] if a + b]

    ov = [f'<div class="page" id="p-overview"><header><h1>API standards report</h1>'
          f'<div class="hero"><span class="badge {kind}">{esc(m["result"])}</span><span class="big">exit {m["exit_code"]}</span></div>'
          f'<p class="meta">{where}</p><p class="meta">Specs: {specs}</p>'
          f'<p class="meta">api-standards {esc(m["standards_version"])} · {esc(m["generated_at"])}</p></header>'
          f'<p class="lead {kind}">{VERDICT_TEXT[m["result"]]}</p>'
          + (f'<p class="meta">Trend: {esc(m["trend"])}</p>' if m.get("trend") else ""),
          f'<h2>At a glance</h2><div class="box"><ul>{"".join(gist)}</ul></div>']
    if land:
        ov.append('<h2>Where the fixes land</h2><div class="sub">Open one for its list. <a href="#p-todo">All of the to do list</a>.</div>'
                  f'<div class="kpis">{"".join(land)}</div>')
    if ms:
        ov.append(ms["overview"])
    ov.append('<h2>Sources of this report</h2>' + layers_html(m))
    ov.append('<h2 id="steps">Steps of the check</h2><table><thead><tr><th>Step</th><th>Status</th><th>Note</th></tr></thead><tbody>')
    for s in m["steps"]:
        ov.append(f'<tr><td>{esc(s["name"])}</td><td class="st"><span class="s-{status_class(s["status"])}">{esc(s["status"])}</span></td>'
                  f'<td>{inline(s["note"])}</td></tr>')
    ov.append("</tbody></table>")
    ov.append('<h2 id="not-checked">Not checked in this run</h2><ul class="notes">')
    ov += [f'<li><strong>{esc(s["name"])}</strong> — {esc(s["status"])}: {inline(s["note"])}</li>' for s in m["not_checked"]]
    if not m["not_checked"]:
        ov.append("<li>Every step ran.</li>")
    ov.append('<li>Rules marked <code>Scan: AI</code> and the behaviour that only shows while the service runs are never '
              'checked by a command: see <a href="#p-review">Independent review</a>.</li></ul>')
    ov.append(f'<footer>Generated by api-standards {esc(m["standards_version"])} on {esc(m["generated_at"])}. '
              "A passing report is not a claim that the API is compliant.</footer></div>")

    vi = ['<div class="page" id="p-todo"><div class="crumb"><a href="#p-overview">Overview</a> › To do</div>',
          '<div class="kpis">' + "".join(f'<div class="kpi {c}"><b>{esc(n)}</b><span>{esc(l)}</span></div>' for n, l, c in cards) + "</div>",
          todo_html(todo, res, rv_items), "</div>",
          '<div class="page" id="p-violations"><div class="crumb"><a href="#p-overview">Overview</a> › Violations</div>'
          '<h2 id="violations">Violations, one card per rule</h2>']
    if res is None:
        spec_error = any(s["name"] == "spec" and s["status"] == "ERROR" for s in m["steps"])
        vi.append('<p class="empty">The spec step produced no findings in this run, so there is nothing to list.'
                  + (" check.py could not run; its error was printed on the console of that run." if spec_error else "") + "</p>")
    else:
        if m["fix_list"]:
            for k in KIND_ORDER:
                mine = [g for g in m["fix_list"] if g.get("kind", "other") == k]
                if mine:
                    vi.append(f'<h3 class="kind kind-{k}">{esc(KIND_TEXT[k][0])}</h3>' + "".join(fix_card_html(g) for g in mine))
        else:
            vi.append('<p class="empty">No findings.</p>')
        if res.get("problems"):
            vi.append('<h3>Configuration or tool errors</h3><ul class="notes">' + "".join(f"<li>{esc(p)}</li>" for p in res["problems"]) + "</ul>")
        if res.get("notes"):
            vi.append('<h3>Notes</h3><ul class="notes">' + "".join(f"<li>{esc(n)}</li>" for n in res["notes"]) + "</ul>")
    vi.append("</div>")

    review_state = (m["independent_review"]["verdict"] if m.get("independent_review") else "none")
    nav = ('<a class="ni" href="#p-overview"><b>Overview</b></a>'
           f'<a class="ni" href="#p-todo">To do<span class="cnt">{len(todo) + len(rv_items)}</span></a>'
           f'<a class="ni" href="#p-violations">Violations of the check<span class="cnt">{len(todo)}</span></a>'
           f'<a class="ni" href="#p-review">Independent review<span class="cnt">{esc(review_state)}</span></a>'
           + (ms["nav"] if ms else ""))
    title = f"API standards report: {m['repo_dir']} · {m['result']}"
    return runtime_report.shell(title, "en", nav, "".join(ov) + "".join(vi) + review_page_html(m) + (ms["pages"] if ms else ""), CSS)


# ---------- writing ----------

def write(directory: Path, model: dict) -> tuple[Path, Path]:
    directory.mkdir(parents=True, exist_ok=True)
    page, js = directory / "report.html", directory / "report.json"
    page.write_text(render_html(model), encoding="utf-8")
    public = {k: v for k, v in model.items() if not k.startswith("_")}   # _mods is the view model of the page only
    js.write_text(json.dumps(public, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8")
    return page, js
