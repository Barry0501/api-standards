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


# ---------- the Markdown ----------

def test_markdown_of_a_failing_run(tmp_path):
    steps = [("spec", "FAIL", "exit 1"), ("contract", "NOT RUN", "no --url: the running API was not tested")]
    md = report.render_markdown(model(tmp_path, steps, 1, GATE))
    assert "**Result: FAIL** (exit 1)" in md
    assert "| spec | FAIL | exit 1 |" in md
    assert "### Group 1 · MUST: 1 failing" in md and "✗ **URL-003** Resources are plural nouns" in md
    assert "api/openapi.yaml:13:14" in md and "[rule](https://example.test/rules#url-003)" in md
    assert "**contract** — NOT RUN" in md          # what was not checked is named
    assert "- [ ] **URL-003**" in md and "Runtime behaviour" in md
    assert "- [ ] **GEN-003**" in md and "that this command does not run" in md


def test_a_passing_run_still_lists_what_was_not_checked(tmp_path):
    gate = {**GATE, "findings": [], "notes": []}
    md = report.render_markdown(model(tmp_path, [("spec", "PASS", ""), ("contract", "NOT RUN", "no --url")], 0, gate))
    assert "**Result: PASS**" in md and "not the same as compliant" in md
    assert "No findings." in md and "**contract** — NOT RUN" in md


def test_an_incomplete_run_is_never_called_a_pass(tmp_path):
    md = report.render_markdown(model(tmp_path, [("spec", "ERROR", "check.py could not run")], 2))
    assert "**Result: INCOMPLETE**" in md and "**not** a pass" in md
    assert "check.py could not run; its error was printed" in md


def test_a_pipe_in_a_note_does_not_break_the_table(tmp_path):
    md = report.render_markdown(model(tmp_path, [("spec", "ERROR", "a | b")], 2))
    assert "a \\| b" in md


# ---------- local_check writes it ----------

def test_local_check_writes_both_files_and_keeps_the_exit_code(tmp_path, calls):
    assert lc.main(["--root", str(tmp_path), "--spec", "a.yaml"]) == 0
    md, js = tmp_path / ".api-standards" / "report.md", tmp_path / ".api-standards" / "report.json"
    assert md.exists() and js.exists()
    data = json.loads(js.read_text())
    assert data["exit_code"] == 0 and data["result"] == "PASS"
    assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", data["generated_at"])   # RFC 3339 UTC, like the API rule
    assert [s["name"] for s in data["steps"]][0] == "spec"


def test_report_dir_and_no_report(tmp_path, calls):
    assert lc.main(["--root", str(tmp_path), "--spec", "a.yaml", "--report-dir", "out/r"]) == 0
    assert (tmp_path / "out" / "r" / "report.md").exists()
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
