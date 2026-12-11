#!/usr/bin/env python3
"""Write the report of a local_check.py run: what passed, what failed, what was NOT checked, and what an
independent reviewer (an agent that did not write the code, skill `review`) still has to grade.

local_check.py calls this after the steps ran (unless --no-report). It writes two files, by default into
<service repo>/.api-standards/:

    report.html   for people: one self-contained page (no network, no script), opens in any browser
    report.json   the same content, for tools and for an AI agent to read before it reports back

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
import json  # noqa: E402
import html  # noqa: E402
import re  # noqa: E402
import subprocess  # noqa: E402

import yaml  # noqa: E402

import engine  # noqa: E402
import gate  # noqa: E402

STANDARDS = toolchain.STANDARDS
DEFAULT_DIR = ".api-standards"
FIXES_FILE = toolchain.STANDARDS / "rules" / "fixes.yaml"
HEADING = re.compile(r"^### ([A-Z]{2,4}-\d{3}) (.+?)\s*$")
SCAN = re.compile(r"^Scan: (.+?)\s*$")
VERDICT = {0: "PASS", 1: "FAIL", 2: "INCOMPLETE"}

# Rules marked `Scan: CI` that local_check.py does not run (they need a base branch run), so a person must still
# look at them. Same list as CLAUDE.md, step 4.
NOT_RUN_LOCALLY = ("ERR-003",)

# Behaviour only visible while the service runs; no command here can see it (CLAUDE.md, "Notes").
RUNTIME = [
    "Session cookie attributes: `HttpOnly; Secure; SameSite=Lax; Path=/`, name `__Host-<session_cookie_name>`, no `Domain` (HDR-003)",
    "A write with a missing or foreign `Origin` returns `403 FORBIDDEN` (HDR-003)",
    "Multi-step writes run in one transaction, with no external call inside it (REL-001)",
    "Every write is audited (REL-002)",
    "Permissions are checked per object; another tenant's object returns `404`",
    "`tenant_id` comes only from the authenticated session",
    "The acting user comes only from the authenticated session, never from an ID in the request",
    "Sensitive data is neither returned nor logged",
]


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


def ci_only_rules(rules_md: Path, repo: str, version: str) -> list[dict]:
    titles = {r["code"]: r["title"] for r in all_rules(rules_md)}
    return [{"code": c, "title": titles.get(c, ""), "link": engine.rule_link(c, "conventions", repo, version)}
            for c in NOT_RUN_LOCALLY]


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


# ---------- fixes, grouped by rule ----------

def load_fixes(path: Path = FIXES_FILE) -> dict:
    """rule code -> {how, example, decision}: what to do about a violation (rules/fixes.yaml)."""
    return (yaml.safe_load(path.read_text(encoding="utf-8")) or {}).get("fixes") or {}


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


def fix_groups(findings: list[dict], fixes: dict, prefixes: list[str]) -> list[dict]:
    """The findings grouped by rule: one thing to do per rule, with the places it applies to."""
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
                    "decision": bool(fix.get("decision"))})
    return sorted(out, key=lambda g: (g["status"] != "fail", g["group"], g["rule"]))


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
          specs: list | None = None, now: dt.datetime | None = None) -> dict:
    now = now or dt.datetime.now(dt.timezone.utc)
    spec_status = next((s for n, s, _ in results if n == "spec"), None)
    rules_md = STANDARDS / "docs" / "rules.md"
    repo = cfg.get("standards_repo") or "my-org/api-standards"
    version = toolchain.version()
    review = review_rules(rules_md)
    for r in review:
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
    return {
        "generated_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "result": VERDICT[exit_code],
        "exit_code": exit_code,
        "standards_version": version,
        "standards_repo": repo,
        "repo_dir": root.name,
        "git": git_info(root),
        "specs": [shorten(s, pre) for s in spec_files],
        "steps": [{"name": n, "status": s, "note": shorten(note, pre)} for n, s, note in results],
        "fix_list": fix_list,
        "gate": res,
        "not_checked": [{"name": n, "status": s, "note": shorten(note, pre)} for n, s, note in results if s not in ("PASS", "FAIL")],
        "review": {"rules": review, "ci_only": ci_only_rules(rules_md, repo, version),
                   "no_code": review_no_code(rules_md), "runtime": RUNTIME},
    }


# ---------- HTML ----------

CSS = """
:root{--bg:#fff;--fg:#1b1f24;--muted:#5b6570;--line:#d8dee4;--card:#f6f8fa;--fail:#b42318;--fail-bg:#fef0ee;
--pass:#17663a;--pass-bg:#eaf6ee;--warn:#8a5a00;--warn-bg:#fff6e0;--info:#2f5d9e;--info-bg:#edf3fb;--link:#0b5cad}
@media (prefers-color-scheme:dark){:root{--bg:#14171a;--fg:#e6e9ec;--muted:#9aa4ae;--line:#2c333a;--card:#1c2127;
--fail:#ff8a7a;--fail-bg:#3a1d1a;--pass:#6fd39a;--pass-bg:#16301f;--warn:#f0c15a;--warn-bg:#352a0e;--info:#8db7f0;--info-bg:#18273b;--link:#7db4f5}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--fg);font:15px/1.55 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
.wrap{max-width:60rem;margin:0 auto;padding:2rem 1.25rem 4rem}
h1{font-size:1.6rem;margin:0 0 .25rem}h2{font-size:1.2rem;margin:2.2rem 0 .6rem;padding-top:1rem;border-top:1px solid var(--line)}
h3{font-size:1rem;margin:1.4rem 0 .5rem}
a{color:var(--link)}code{font:.88em ui-monospace,SFMono-Regular,Menlo,monospace;background:var(--card);padding:.05em .3em;border-radius:4px;word-break:break-all}
.meta{color:var(--muted);margin:.2rem 0}.meta code{background:none;padding:0}
.badge{display:inline-block;font-weight:700;letter-spacing:.02em;padding:.1em .6em;border-radius:999px;font-size:.85rem;border:1px solid currentColor}
.badge.pass,.s-pass{color:var(--pass);background:var(--pass-bg)}.badge.fail,.s-fail,.s-error{color:var(--fail);background:var(--fail-bg)}
.badge.incomplete,.s-not-run,.s-na{color:var(--warn);background:var(--warn-bg)}
.hero{display:flex;flex-wrap:wrap;gap:.75rem 1rem;align-items:center;margin:.6rem 0 1rem}.hero .big{font-size:1.5rem;font-weight:700}
.lead{background:var(--card);border-left:4px solid var(--line);padding:.7rem 1rem;border-radius:0 6px 6px 0}
.lead.fail{border-color:var(--fail)}.lead.pass{border-color:var(--pass)}.lead.incomplete{border-color:var(--warn)}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(9rem,1fr));gap:.6rem;margin:1rem 0}
.card{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:.6rem .8rem}.card b{display:block;font-size:1.4rem}
.card span{color:var(--muted);font-size:.85rem}
table{border-collapse:collapse;width:100%}th,td{text-align:left;padding:.45rem .6rem;border-bottom:1px solid var(--line);vertical-align:top}
th{font-size:.8rem;text-transform:uppercase;letter-spacing:.04em;color:var(--muted)}
td.st span{font-weight:600;font-size:.82rem;padding:.1em .55em;border-radius:999px;border:1px solid currentColor;white-space:nowrap}
ul.plain{list-style:none;padding:0;margin:0}
.finding{border:1px solid var(--line);border-left-width:5px;border-radius:6px;padding:.6rem .85rem;margin:.55rem 0;background:var(--card)}
.finding.fail{border-left-color:var(--fail)}.finding.exempted{border-left-color:var(--warn)}.finding.info{border-left-color:var(--info)}
.finding .head{display:flex;flex-wrap:wrap;gap:.2rem .6rem;align-items:baseline;font-weight:600}
.finding .code{font-family:ui-monospace,Menlo,monospace;color:var(--fail)}.finding.exempted .code{color:var(--warn)}.finding.info .code{color:var(--info)}
.finding .state{font-size:.75rem;font-weight:600;color:var(--muted);text-transform:uppercase;letter-spacing:.04em}
.finding p{margin:.25rem 0}.finding .where{color:var(--muted);font-size:.88rem}
ol.todo{padding-left:1.3rem}ol.todo li{margin:.55rem 0}.how-short{color:var(--fg)}
.badge.decision{color:var(--info);background:var(--info-bg);font-size:.72rem;padding:.05em .5em;margin-left:.3rem}
.finding .how{margin:.5rem 0 .3rem}pre{background:var(--bg);border:1px solid var(--line);border-radius:6px;padding:.6rem .8rem;overflow-x:auto;margin:.4rem 0}
pre code{background:none;padding:0;word-break:normal;white-space:pre}
ul.occ{margin:.4rem 0 0;padding-left:1.1rem;font-size:.9rem}ul.occ li{margin:.25rem 0}
.note{color:var(--muted)}ul.notes{margin:.3rem 0;padding-left:1.2rem}
label.item{display:flex;gap:.55rem;align-items:flex-start;padding:.3rem 0;cursor:pointer}label.item input{margin-top:.35rem}
.empty{color:var(--muted);font-style:italic}
footer{margin-top:3rem;padding-top:1rem;border-top:1px solid var(--line);color:var(--muted);font-size:.85rem}
@media print{.wrap{max-width:none;padding:0}.finding{break-inside:avoid}label.item input{appearance:auto}}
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


def todo_html(todo: list[dict], res) -> str:
    """The short list for someone who has not the time to read the cards: one line per thing to do."""
    if res is None:
        return ""
    if not todo:
        return '<h2 id="todo">To do</h2><p class="empty">Nothing to fix from this run.</p>'
    items = []
    for g in todo:
        what = first_sentence(g["how"]) if g["how"] else g["title"]
        kind = ' <span class="badge decision">Needs a decision</span>' if g["decision"] else ""
        items.append(f'<li><a href="#fix-{esc(g["rule"])}"><strong>{esc(g["rule"])}</strong></a> '
                     f'<span class="note">{g["failing"]} place{"s" if g["failing"] != 1 else ""}</span> — {esc(g["title"])}{kind}'
                     f'<br><span class="how-short">{inline(what)}</span></li>')
    return (f'<h2 id="todo">To do</h2><p class="note">{sum(g["failing"] for g in todo)} findings come down to '
            f'{len(todo)} things to fix.</p><ol class="todo">{"".join(items)}</ol>')


def fix_card_html(g: dict) -> str:
    occ = g["occurrences"]
    messages = {o["message"] for o in occ}
    head = (f'<div class="head"><span class="code">{esc(g["rule"])}</span><span>{esc(g["title"])}</span>'
            f'<span class="state">{g["places"]} place{"s" if g["places"] != 1 else ""} · {STATE[g["status"]]}</span>'
            + ('<span class="badge decision">Needs a decision</span>' if g["decision"] else "")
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


def render_html(m: dict) -> str:
    g, res, rv = m["git"], m["gate"], m["review"]
    where = f"<code>{esc(m['repo_dir'])}</code>"
    if g["commit"]:
        where += f" · branch <code>{esc(g['branch'])}</code> · commit <code>{esc(g['commit'])}</code>"
        where += " (uncommitted changes)" if g["dirty"] else ""
    specs = ", ".join(f"<code>{esc(s)}</code>" for s in m["specs"]) or "(none)"
    kind = m["result"].lower()
    failing = sum(c["fail"] for c in res["counts"].values()) if res and res.get("counts") else None
    ran = [s for s in m["steps"] if s["status"] in ("PASS", "FAIL")]
    todo = [g for g in m["fix_list"] if g["status"] == "fail"]
    cards = [(f"{len(ran)}/{len(m['steps'])}", "steps ran"), (str(len(m["not_checked"])), "steps not checked")]
    if failing is not None:
        cards = [(str(failing), "failing findings"), (str(len(todo)), "things to fix"),
                 (str(sum(1 for g in todo if g["decision"])), "need a decision")] + cards
    cards.append((str(len(rv["rules"]) + len(rv["ci_only"])), "rules for independent review"))

    h = [f'<!DOCTYPE html>\n<html lang="en"><head><meta charset="utf-8">'
         f'<meta name="viewport" content="width=device-width,initial-scale=1">'
         f'<title>API standards report: {esc(m["repo_dir"])} · {esc(m["result"])}</title><style>{CSS}</style></head>'
         f'<body><div class="wrap"><header><h1>API standards report</h1>'
         f'<div class="hero"><span class="badge {kind}">{esc(m["result"])}</span><span class="big">exit {m["exit_code"]}</span></div>'
         f'<p class="meta">{where}</p><p class="meta">Specs: {specs}</p>'
         f'<p class="meta">api-standards {esc(m["standards_version"])} · {esc(m["generated_at"])}</p></header>'
         f'<p class="lead {kind}">{VERDICT_TEXT[m["result"]]}</p>',
         '<div class="cards">' + "".join(f'<div class="card"><b>{esc(n)}</b><span>{esc(l)}</span></div>' for n, l in cards) + "</div>",
         todo_html(todo, res),
         '<h2 id="steps">Steps</h2><table><thead><tr><th>Step</th><th>Status</th><th>Note</th></tr></thead><tbody>']
    for s in m["steps"]:
        h.append(f'<tr><td>{esc(s["name"])}</td><td class="st"><span class="s-{status_class(s["status"])}">{esc(s["status"])}</span></td>'
                 f'<td>{inline(s["note"])}</td></tr>')
    h.append("</tbody></table>")

    h.append('<h2 id="violations">Violations, one card per rule</h2>')
    if res is None:
        spec_error = any(s["name"] == "spec" and s["status"] == "ERROR" for s in m["steps"])
        h.append('<p class="empty">The spec step produced no findings in this run, so there is nothing to list.'
                 + (" check.py could not run; its error was printed on the console of that run." if spec_error else "") + "</p>")
    else:
        if m["fix_list"]:
            h.append("".join(fix_card_html(g) for g in m["fix_list"]))
        else:
            h.append('<p class="empty">No findings.</p>')
        if res.get("problems"):
            h.append('<h3>Configuration or tool errors</h3><ul class="notes">' + "".join(f"<li>{esc(p)}</li>" for p in res["problems"]) + "</ul>")
        if res.get("notes"):
            h.append('<h3>Notes</h3><ul class="notes">' + "".join(f"<li>{esc(n)}</li>" for n in res["notes"]) + "</ul>")

    h.append('<h2 id="not-checked">Not checked in this run</h2><ul class="notes">')
    h += [f'<li><strong>{esc(s["name"])}</strong> — {esc(s["status"])}: {inline(s["note"])}</li>' for s in m["not_checked"]]
    if not m["not_checked"]:
        h.append("<li>Every step ran.</li>")
    h.append("<li>Rules marked <code>Scan: AI</code> and the behaviour that only shows while the service runs are never "
             "checked by a command: see the next section.</li></ul>")

    h.append('<h2 id="review">Independent review</h2><p class="note">No command checks these. An agent that did not write the '
             "code grades them (the <code>review</code> skill); tick each one after reading the spec and the code, and say "
             "which you could not review. (Ticks are not saved.)</p>"
             "<h3>Rules marked <code>AI</code> or <code>CI + AI</code></h3>")
    h.append("".join(f'<label class="item"><input type="checkbox"><span><strong>{esc(r["code"])}</strong> {esc(r["title"])} '
                      f'<span class="note">Scan: {esc(r["scan"])}</span>{link(r.get("link"))}</span></label>' for r in rv["rules"]))
    h.append("<h3>Rules marked <code>CI</code> that this command does not run</h3>")
    h.append("".join(f'<label class="item"><input type="checkbox"><span><strong>{esc(r["code"])}</strong> {esc(r["title"])}'
                      f'{link(r.get("link"))}</span></label>' for r in rv["ci_only"]))
    h.append("<h3>Rules without a code</h3>")
    h.append("".join(f'<label class="item"><input type="checkbox"><span>{inline(row)}</span></label>' for row in rv["no_code"]))
    h.append("<h3>Runtime behaviour (needs tests, not a spec check)</h3>")
    h.append("".join(f'<label class="item"><input type="checkbox"><span>{inline(row)}</span></label>' for row in rv["runtime"]))
    h.append(f'<footer>Generated by api-standards {esc(m["standards_version"])} on {esc(m["generated_at"])}. '
             "A passing report is not a claim that the API is compliant.</footer></div></body></html>\n")
    return "".join(h)


# ---------- writing ----------

def write(directory: Path, model: dict) -> tuple[Path, Path]:
    directory.mkdir(parents=True, exist_ok=True)
    page, js = directory / "report.html", directory / "report.json"
    page.write_text(render_html(model), encoding="utf-8")
    js.write_text(json.dumps(model, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8")
    return page, js
