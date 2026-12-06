"""Tests for the report that local_check.py writes after the steps (scripts/report.py)."""
import json
import re
from pathlib import Path

import local_check as lc
import pytest
import report

RULES_MD = Path(report.STANDARDS) / "docs" / "rules.md"
REGISTRY = Path(report.STANDARDS) / "rules" / "registry.yaml"


@pytest.fixture
def calls(monkeypatch):
    monkeypatch.setattr(lc, "run", lambda cmd, cwd, env=None: 0)
    monkeypatch.setattr(lc.shutil, "which", lambda tool: f"/bin/{tool}")
    monkeypatch.delenv(lc.SESSION_ENV, raising=False)


def model(root, results, code, gate=None):
    cfg = {"standards_repo": "acme/api-standards", "specs": [{"name": "api", "path": "api/openapi.yaml"}]}
    m = report.build(root, cfg, results, code, root / "findings")
    m["gate"] = gate
    # build() reads the gate result from findings/; a test hands one over, so the fix list is made from it here
    m["fix_list"] = report.fix_groups(gate["findings"], report.load_fixes(), []) if gate else []
    return m


FINDING = {"group": 1, "status": "fail", "rule": "URL-003", "rule_title": "Resources are plural nouns",
           "message": "Segment \"orderItem\" must be plural", "target": "api:paths./orderItem",
           "location": "api/openapi.yaml:13:14", "link": "https://example.test/rules#url-003", "note": ""}
GATE = {"findings": [FINDING], "counts": {1: {"fail": 1, "exempted": 0, "info": 0},
                                           2: {"fail": 0, "exempted": 0, "info": 0},
                                           3: {"fail": 0, "exempted": 0, "info": 0}},
        "problems": [], "notes": ["partial run"], "stages": ["base.spec"], "partial": True}


# ---------- the hand-review list comes from docs/rules.md ----------

def test_review_rules_are_the_ones_scanned_by_ai():
    rules = {r["code"]: r for r in report.review_rules(RULES_MD)}
    assert "URL-003" in rules                      # Scan: CI + AI
    assert "GEN-001" not in rules                  # Scan: CI
    text = RULES_MD.read_text()
    expected = len(re.findall(r"^Scan: .*\bAI\b", text, re.M))
    assert len(rules) == expected and expected >= 15


def test_every_review_rule_exists_in_the_registry():
    import yaml

    codes = yaml.safe_load(REGISTRY.read_text())["rules"]
    assert {r["code"] for r in report.review_rules(RULES_MD)} <= set(codes)


def test_ci_only_rules_are_real_ci_rules_and_match_claude_md():
    text = RULES_MD.read_text()
    for code in report.NOT_RUN_LOCALLY:
        m = re.search(rf"^### {code} .*\nScan: (.+)$", text, re.M)
        assert m and "CI" in m.group(1), code
    claude = (Path(report.STANDARDS) / "CLAUDE.md").read_text()
    assert all(f"`{c}`" in claude for c in report.NOT_RUN_LOCALLY)


def test_rules_without_a_code_lists_only_the_ai_rows():
    rows = report.review_no_code(RULES_MD)
    assert any("per object" in r for r in rows) and any("Sensitive data" in r for r in rows)
    assert not any("tenant_id" in r and "ast-grep" in r for r in rows)


# ---------- the HTML ----------

def test_html_of_a_failing_run(tmp_path):
    steps = [("spec", "FAIL", "exit 1"), ("contract", "NOT RUN", "no --url: the running API was not tested")]
    page = report.render_html(model(tmp_path, steps, 1, GATE))
    assert page.startswith("<!DOCTYPE html>") and '<html lang="en">' in page
    assert '<span class="badge fail">FAIL</span>' in page and "exit 1" in page
    assert '<span class="s-fail">FAIL</span>' in page and '<span class="s-not-run">NOT RUN</span>' in page
    assert ">URL-003</span>" in page and "Resources are plural nouns" in page
    assert '<h2 id="todo">To do</h2>' in page and 'href="#fix-URL-003"' in page      # the short list at the top
    assert "Needs a decision" in page                                                  # URL-003 is a team decision
    assert "<strong>How to fix.</strong>" in page and "plural_allowlist" in page      # the hint comes from rules/fixes.yaml
    assert "api/openapi.yaml:13:14" in page and 'href="https://example.test/rules#url-003"' in page
    assert "<strong>contract</strong> — NOT RUN" in page          # what was not checked is named
    assert "<strong>URL-003</strong>" in page and "<strong>GEN-003</strong>" in page and "that this command does not run" in page
    assert page.count('<input type="checkbox">') >= 25


def test_a_passing_run_still_lists_what_was_not_checked(tmp_path):
    gate = {**GATE, "findings": [], "notes": []}
    page = report.render_html(model(tmp_path, [("spec", "PASS", ""), ("contract", "NOT RUN", "no --url")], 0, gate))
    assert '<span class="badge pass">PASS</span>' in page and "not the same as compliant" in page
    assert "No findings." in page and "<strong>contract</strong> — NOT RUN" in page


def test_an_incomplete_run_is_never_called_a_pass(tmp_path):
    page = report.render_html(model(tmp_path, [("spec", "ERROR", "check.py could not run")], 2))
    assert '<span class="badge incomplete">INCOMPLETE</span>' in page and "<strong>not</strong> a pass" in page
    assert "check.py could not run; its error was printed" in page


def test_text_from_the_spec_cannot_inject_html(tmp_path):
    evil = {**FINDING, "message": '<script>alert(1)</script>', "target": '"><img src=x onerror=alert(1)>',
            "link": 'javascript:alert(1)'}
    gate = {**GATE, "findings": [evil], "notes": ["<b>note</b>"]}
    page = report.render_html(model(tmp_path, [("spec", "FAIL", "<i>x</i> `y`")], 1, gate))
    for bad in ("<script", "<img", "<b>note", "<i>x", "javascript:"):
        assert bad not in page, bad
    assert "&lt;script&gt;" in page and "<code>y</code>" in page      # backticks still become code


# ---------- fix hints and grouping ----------

def test_every_fix_hint_is_for_a_registered_rule_and_has_text():
    import yaml

    codes = yaml.safe_load(REGISTRY.read_text())["rules"]
    fixes = report.load_fixes()
    assert fixes and set(fixes) <= set(codes)
    assert all(isinstance(f["how"], str) and f["how"].strip() for f in fixes.values())
    assert fixes["URL-003"]["decision"] is True and fixes["HDR-002"]["decision"] is True


def test_findings_of_one_rule_become_one_group_and_failures_come_first():
    other = {**FINDING, "rule": "GEN-001", "rule_title": "Spec first", "group": 1, "target": "api:file"}
    exempt = {**FINDING, "rule": "HDR-004", "group": 2, "status": "exempted"}
    twice = {**FINDING, "target": "api:paths./health", "location": "api/openapi.yaml:5:1"}
    groups = report.fix_groups([exempt, FINDING, twice, other], report.load_fixes(), [])
    assert [g["rule"] for g in groups] == ["GEN-001", "URL-003", "HDR-004"]
    g = groups[1]
    assert g["places"] == 2 and g["failing"] == 2 and g["status"] == "fail" and g["decision"] is True
    assert groups[2]["status"] == "exempted"


def test_a_rule_without_a_hint_still_gets_a_group():
    unknown = {**FINDING, "rule": "ZZZ-999"}
    g = report.fix_groups([unknown], report.load_fixes(), [])[0]
    assert g["rule"] == "ZZZ-999" and g["how"] == "" and g["decision"] is False


def test_paths_are_shortened_so_the_report_can_be_shared(tmp_path):
    prefixes = report.path_prefixes(tmp_path, [])
    assert report.shorten(f"{tmp_path}/backend/api/openapi.yaml:13:14", prefixes) == "backend/api/openapi.yaml:13:14"
    assert report.shorten(f"see {tmp_path}/a.yaml and {tmp_path}/b.yaml", prefixes) == "see a.yaml and b.yaml"


def test_first_sentence():
    assert report.first_sentence("Do this. Then that.") == "Do this."
    assert report.first_sentence("No full stop") == "No full stop"


def test_the_page_shows_no_absolute_path_of_the_machine(tmp_path):
    f = {**FINDING, "location": f"{tmp_path}/api/openapi.yaml:13:14", "message": f"bad in {tmp_path}/api/openapi.yaml"}
    m = model(tmp_path, [("spec", "FAIL", "exit 1")], 1, {**GATE, "findings": [f]})
    m["fix_list"] = report.fix_groups([f], report.load_fixes(), report.path_prefixes(tmp_path, []))
    page = report.render_html(m)
    assert str(tmp_path) not in page and "api/openapi.yaml:13:14" in page


def test_the_page_is_self_contained(tmp_path):
    page = report.render_html(model(tmp_path, [("spec", "PASS", "")], 0, {**GATE, "findings": []}))
    assert "<script" not in page and "<link " not in page and "@import" not in page and "src=" not in page


def test_status_classes_are_single_tokens():
    assert [report.status_class(s) for s in ("PASS", "FAIL", "ERROR", "NOT RUN", "N/A")] == \
        ["pass", "fail", "error", "not-run", "na"]


# ---------- local_check writes it ----------

def test_local_check_writes_both_files_and_keeps_the_exit_code(tmp_path, calls):
    assert lc.main(["--root", str(tmp_path), "--spec", "a.yaml"]) == 0
    md, js = tmp_path / ".api-standards" / "report.html", tmp_path / ".api-standards" / "report.json"
    assert md.exists() and js.exists()
    data = json.loads(js.read_text())
    assert data["exit_code"] == 0 and data["result"] == "PASS"
    assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", data["generated_at"])   # RFC 3339 UTC, like the API rule
    assert [s["name"] for s in data["steps"]][0] == "spec"


def test_report_dir_and_no_report(tmp_path, calls):
    assert lc.main(["--root", str(tmp_path), "--spec", "a.yaml", "--report-dir", "out/r"]) == 0
    assert (tmp_path / "out" / "r" / "report.html").exists()
    other = tmp_path / "other"
    other.mkdir()
    assert lc.main(["--root", str(other), "--spec", "a.yaml", "--no-report"]) == 0
    assert not (other / ".api-standards").exists()


def test_a_report_failure_never_changes_the_verdict(tmp_path, calls, monkeypatch, capsys):
    def boom(*a, **k):
        raise OSError("disk full")

    monkeypatch.setattr(report, "write", boom)
    assert lc.main(["--root", str(tmp_path), "--spec", "a.yaml"]) == 0
    assert "warning: the report could not be written: disk full" in capsys.readouterr().err
    monkeypatch.setattr(lc, "run", lambda cmd, cwd, env=None: 1)
    assert lc.main(["--root", str(tmp_path), "--spec", "a.yaml"]) == 1


def test_a_failed_step_is_in_the_report(tmp_path, calls, monkeypatch):
    monkeypatch.setattr(lc, "run", lambda cmd, cwd, env=None: 1)
    assert lc.main(["--root", str(tmp_path), "--spec", "a.yaml"]) == 1
    data = json.loads((tmp_path / ".api-standards" / "report.json").read_text())
    assert data["result"] == "FAIL" and data["steps"][0]["status"] == "FAIL"
