#!/usr/bin/env python3
"""Write the report of a local_check.py run: what passed, what failed, what was NOT checked, and what a person
(or an AI agent) still has to review by hand.

local_check.py calls this after the steps ran (unless --no-report). It writes two files, by default into
<service repo>/.api-standards/:

    report.md     for people, and for an AI agent to read before it reports back
    report.json   the same content, for tools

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
import re  # noqa: E402
import subprocess  # noqa: E402

import engine  # noqa: E402
import gate  # noqa: E402

STANDARDS = toolchain.STANDARDS
DEFAULT_DIR = ".api-standards"
HEADING = re.compile(r"^### ([A-Z]{2,4}-\d{3}) (.+?)\s*$")
SCAN = re.compile(r"^Scan: (.+?)\s*$")
VERDICT = {0: "PASS", 1: "FAIL", 2: "INCOMPLETE"}
MARK = {"fail": "✗", "exempted": "~", "info": "·"}

# Rules marked `Scan: CI` that local_check.py does not run (they need the service's code, a base branch run or a
# live service), so a person must still look at them. Same list as CLAUDE.md, step 4.
NOT_RUN_LOCALLY = ("GEN-003", "STS-003", "ERR-003", "ERR-005", "HDR-006", "REL-007")

# Behaviour only visible while the service runs; no command here can see it (CLAUDE.md, "Lưu ý").
RUNTIME = [
    "Session cookie attributes: `HttpOnly; Secure; SameSite=Lax; Path=/`, name `__Host-<session_cookie_name>`, no `Domain` (HDR-003)",
    "A write with a missing or foreign `Origin` returns `403 FORBIDDEN` (HDR-003)",
    "Multi-step writes run in one transaction, with no external call inside it (REL-001)",
    "Every write is audited (REL-002)",
    "Permissions are checked per object; another tenant's object returns `404`",
    "`tenant_id` comes only from the authenticated session",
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
          now: dt.datetime | None = None) -> dict:
    now = now or dt.datetime.now(dt.timezone.utc)
    spec_status = next((s for n, s, _ in results if n == "spec"), None)
    rules_md = STANDARDS / "docs" / "rules.md"
    repo = cfg.get("standards_repo") or "my-org/api-standards"
    version = toolchain.version()
    review = review_rules(rules_md)
    for r in review:
        r["link"] = engine.rule_link(r["code"], "conventions", repo, version)
    return {
        "generated_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "result": VERDICT[exit_code],
        "exit_code": exit_code,
        "standards_version": version,
        "standards_repo": repo,
        "repo_dir": root.name,
        "git": git_info(root),
        "specs": [s["path"] for s in cfg.get("specs", [])],
        "steps": [{"name": n, "status": s, "note": note} for n, s, note in results],
        "gate": gate_result(root, cfg, findings_dir, spec_status),
        "not_checked": [{"name": n, "status": s, "note": note} for n, s, note in results if s not in ("PASS", "FAIL")],
        "review": {"rules": review, "ci_only": ci_only_rules(rules_md, repo, version),
                   "no_code": review_no_code(rules_md), "runtime": RUNTIME},
    }


# ---------- Markdown ----------

def _cell(text: str) -> str:
    return (text or "").replace("|", "\\|").replace("\n", " ")


def render_markdown(m: dict) -> str:
    g = m["git"]
    where = f"`{m['repo_dir']}`"
    if g["commit"]:
        where += f" · branch `{g['branch']}` · commit `{g['commit']}`" + (" (uncommitted changes)" if g["dirty"] else "")
    out = ["# API standards report", "",
           f"**Result: {m['result']}** (exit {m['exit_code']}) · api-standards {m['standards_version']} · {m['generated_at']}", "",
           where, "", f"Specs: {', '.join(f'`{s}`' for s in m['specs']) or '(none)'}", ""]

    verdict_text = {
        "PASS": "Every step that ran passed. That is not the same as compliant: read \"Not checked in this run\" and "
                "\"Review by hand\" below.",
        "FAIL": "At least one convention is broken. Fix the spec or the code (never the rules, the shared schema or the "
                "tools), then run the check again.",
        "INCOMPLETE": "A step could not run, so this is **not** a pass. See \"Not checked in this run\" for what is missing.",
    }[m["result"]]
    out += [verdict_text, "", "## Steps", "", "| Step | Status | Note |", "|---|---|---|"]
    out += [f"| {s['name']} | {s['status']} | {_cell(s['note'])} |" for s in m["steps"]]

    res = m["gate"]
    out += ["", "## Violations", ""]
    if res is None:
        out.append("The spec step produced no findings in this run, so there is nothing to list."
                   + (" check.py could not run; its error was printed on the console of that run."
                      if any(s["name"] == "spec" and s["status"] == "ERROR" for s in m["steps"]) else ""))
    else:
        titles = gate.GROUP_TITLE
        shown = False
        for grp in (1, 2, 3):
            items = [f for f in res["findings"] if f["group"] == grp]
            if not items:
                continue
            shown = True
            c = res["counts"][grp]
            out += [f"### {titles[grp]}: {c['fail']} failing, {c['exempted']} exempted, {c['info']} info", ""]
            for f in sorted(items, key=lambda x: (x["status"] != "fail", x["rule"], x["target"])):
                link = f" ([rule]({f['link']}))" if f.get("link") else ""
                out.append(f"- {MARK[f['status']]} **{f['rule']}** {f['rule_title']}{link}")
                out.append(f"  - {f['message']}")
                loc = f"`{f['target']}`" + (f" (`{f['location']}`)" if f.get("location") else "")
                out.append(f"  - at {loc}")
                if f.get("note"):
                    out.append(f"  - {f['note']}")
            out.append("")
        if not shown:
            out.append("No findings.")
        if res.get("problems"):
            out += ["", "Configuration or tool errors:", ""] + [f"- {p}" for p in res["problems"]]
        if res.get("notes"):
            out += ["", "Notes:", ""] + [f"- {n}" for n in res["notes"]]

    out += ["", "## Not checked in this run", ""]
    if m["not_checked"]:
        out += [f"- **{s['name']}** — {s['status']}: {s['note']}" for s in m["not_checked"]]
    else:
        out.append("Every step ran.")
    out.append("- Rules marked `Scan: AI` and the behaviour that only shows while the service runs are never checked by "
               "a command: see the next section.")

    rv = m["review"]
    out += ["", "## Review by hand", "",
            "No command checks these. Tick each one after reading the spec and the code, and say which you could not review.", "",
            "### Rules marked `AI` or `CI + AI`", ""]
    for r in rv["rules"]:
        link = f" ([rule]({r['link']}))" if r.get("link") else ""
        out.append(f"- [ ] **{r['code']}** {r['title']} — Scan: {r['scan']}{link}")
    out += ["", "### Rules marked `CI` that this command does not run", ""]
    out += [f"- [ ] **{r['code']}** {r['title']} ([rule]({r['link']}))" for r in rv["ci_only"]]
    out += ["", "### Rules without a code", ""] + [f"- [ ] {row}" for row in rv["no_code"]]
    out += ["", "### Runtime behaviour (needs tests, not a spec check)", ""] + [f"- [ ] {row}" for row in rv["runtime"]]
    out.append("")
    return "\n".join(out)


# ---------- writing ----------

def write(directory: Path, model: dict) -> tuple[Path, Path]:
    directory.mkdir(parents=True, exist_ok=True)
    md, js = directory / "report.md", directory / "report.json"
    md.write_text(render_markdown(model), encoding="utf-8")
    js.write_text(json.dumps(model, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8")
    return md, js
