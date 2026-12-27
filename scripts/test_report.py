"""Tests for the report that local_check.py writes after the steps (scripts/report.py)."""
import json
import re
from pathlib import Path

import local_check as lc
import project_config
import pytest
import report

RULES_MD = Path(report.STANDARDS) / "docs" / "rules.md"
REGISTRY = Path(report.STANDARDS) / "rules" / "registry.yaml"


@pytest.fixture
def calls(monkeypatch):
    monkeypatch.setattr(lc, "run", lambda cmd, cwd, env=None: 0)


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
    assert "GEN-002" not in rules                  # Scan: CI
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
    assert any("tenant_id" in r for r in rows)
    assert any("acting user" in r for r in rows)


# ---------- the HTML ----------

def test_html_of_a_failing_run(tmp_path):
    steps = [("spec", "FAIL", "exit 1"), ("migrations", "NOT RUN", "not run here")]
    page = report.render_html(model(tmp_path, steps, 1, GATE))
    assert page.startswith("<!DOCTYPE html>") and '<html lang="en">' in page
    assert '<span class="badge fail">FAIL</span>' in page and "exit 1" in page
    assert '<span class="s-fail">FAIL</span>' in page and '<span class="s-not-run">NOT RUN</span>' in page
    assert ">URL-003</span>" in page and "Resources are plural nouns" in page
    assert '<h2 id="todo">To do</h2>' in page and 'href="#fix-URL-003"' in page      # the short list at the top
    assert "Changes the API contract: decide first" in page                            # URL-003 changes the contract
    assert 'class="badge kind-contract"' in page
    assert "<strong>How to fix.</strong>" in page and "plural_allowlist" in page      # the hint comes from rules/fixes.yaml
    assert "api/openapi.yaml:13:14" in page and 'href="https://example.test/rules#url-003"' in page
    assert "<strong>migrations</strong> — NOT RUN" in page             # what was not checked is named
    assert "<strong>URL-003</strong>" in page and "<strong>ERR-003</strong>" in page and "that this command does not run" in page
    assert page.count('<input type="checkbox">') >= 25


def test_a_passing_run_still_lists_what_was_not_checked(tmp_path):
    gate = {**GATE, "findings": [], "notes": []}
    page = report.render_html(model(tmp_path, [("spec", "PASS", ""), ("migrations", "NOT RUN", "not run here")], 0, gate))
    assert '<span class="badge pass">PASS</span>' in page and "not the same as compliant" in page
    assert "No findings." in page and "<strong>migrations</strong> — NOT RUN" in page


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


def test_every_conventions_rule_has_exactly_one_kind():
    import yaml

    codes = yaml.safe_load(REGISTRY.read_text())["rules"]
    raw = yaml.safe_load(report.FIXES_FILE.read_text())["kinds"]
    assert set(raw) == {"central", "local", "contract"}
    listed = [c for codes_ in raw.values() for c in codes_]
    assert len(listed) == len(set(listed)), "a rule is in two kinds"
    conventions = {c for c, r in codes.items() if r["policy"] == "conventions"}
    assert set(listed) == conventions


def test_fix_list_is_grouped_by_kind(tmp_path):
    def f(rule, title):
        return {**FINDING, "rule": rule, "rule_title": title, "group": 1, "status": "fail", "target": f"api:{rule}"}
    groups = report.fix_groups([f("DAT-001", "snake"), f("HDR-001", "rid"), f("STS-003", "500"), f("ENG-001", "tool"),
                                f("ACM-001", "project")], report.load_fixes(), [])
    assert [(g["rule"], g["kind"]) for g in groups] == [("ENG-001", "tool"), ("HDR-001", "central"),
                                                        ("STS-003", "local"), ("DAT-001", "contract"), ("ACM-001", "other")]
    kinds = report.by_kind(groups)
    assert [k["kind"] for k in kinds] == ["tool", "central", "local", "contract", "other"]
    assert kinds[3]["rules"] == ["DAT-001"] and "decide" in kinds[3]["title"]
    page = report.todo_html([g for g in groups if g["status"] == "fail"], {"findings": []})
    assert page.index('id="todo-central"') < page.index('id="todo-local"') < page.index('id="todo-contract"')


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


def test_the_api_11_fix_names_the_approvals_file_the_gate_reads():
    fix = report.load_fixes()["API-11"]
    new = project_config.FOLDER_PATHS["breaking_changes"]
    # the new layout comes first; an older service and a configured path are named too
    assert re.search(r"[\w./-]*breaking-changes\.yaml", fix["how"]).group(0) == new
    assert f"`{project_config.V2_PATHS['breaking_changes']}`" in fix["how"] and "`paths.breaking_changes`" in fix["how"]
    assert fix["example"].startswith(f"# {new},")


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


# ---------- one report in layers: modules, probe, review ----------

LAYER_SPEC = """openapi: 3.1.0
info: {title: t, version: "1"}
paths:
  /v1/orders:
    get: {summary: List orders, responses: {"200": {description: ok}}}
  /v1/orders/{order_id}:
    get: {summary: Get an order, responses: {"200": {description: ok}}}
  /v1/health:
    get: {tags: [ops], summary: Health, responses: {"200": {description: ok}}}
"""

PROBE = {"version": 1, "meta": {"title": "Shop", "generated_at": "2026-12-12T00:00:00Z"},
         "log": [{"i": 0, "method": "GET", "path": "/v1/orders", "origin": None, "session": False, "extra": {}, "req_ct": "",
                  "req_body": "", "status": 500, "resp_headers": {}, "resp_body": "{}"}],
         "results": [{"xid": 0, "rule": "STS-003", "ok": False, "where": "GET /v1/orders", "detail": "status 500"}]}

REVIEW = {"version": 1, "verdict": "FAIL", "commit": "abc1234",
          "endpoints": [{"method": "GET", "path": "/v1/health", "cells": {"GEN": "pass", "ERR": "pass"}}],
          "violations": [{"rule": "REL-001", "title": "One transaction", "what": "Two writes without a transaction",
                          "fix": "Wrap both in one transaction.", "where": ["internal/order.go:40"],
                          "endpoints": ["GET /v1/orders/{order_id}"]},
                         {"rule": "ERR-005", "kind": "central", "what": "No trace_id", "endpoints": []}],
          "unknown": [{"cell": "DAT-002", "why": "the column type is not in the repo", "settle": "the table schema"}]}


def layered(tmp_path, probe=None, review=None):
    (tmp_path / "api").mkdir(exist_ok=True)
    (tmp_path / "api" / "openapi.yaml").write_text(LAYER_SPEC)
    files = {}
    for name, data in (("probe", probe), ("review", review)):
        if data is not None:
            files[name] = tmp_path / f"{name}.json"
            files[name].write_text(data if isinstance(data, str) else json.dumps(data))
    cfg = {"standards_repo": "acme/api-standards", "specs": [{"name": "api", "path": "api/openapi.yaml"}]}
    return report.build(tmp_path, cfg, [("spec", "PASS", "exit 0")], 0, tmp_path / "findings", **files)


def test_without_probe_or_review_every_api_is_still_shown_by_module(tmp_path):
    m = layered(tmp_path)
    assert [x["module"] for x in m["modules"]] == ["orders", "ops"]          # no tag: the first path segment
    assert m["probe"] is None and m["independent_review"] is None and m["layer_errors"] == []
    page = report.render_html(m)
    assert "id='p-m-orders'" in page and 'href="#p-review"' in page and "none in this run" in page
    assert "<script" not in page


def test_a_probe_and_a_review_are_layers_that_never_change_the_verdict(tmp_path):
    m = layered(tmp_path, PROBE, REVIEW)
    assert m["result"] == "PASS" and m["exit_code"] == 0
    assert m["probe"]["checks"] == 1 and m["probe"]["failed"] == 1
    orders = {x["module"]: x for x in m["modules"]}["orders"]
    assert orders["apis_by_state"] == {"GET /v1/orders": "bad", "GET /v1/orders/{order_id}": "bad"}   # probe, review
    kinds = {v["rule"]: v["kind"] for v in m["independent_review"]["violations"]}
    assert kinds == {"REL-001": "local", "ERR-005": "central"}               # from fixes.yaml, or as the review set it
    page = report.render_html(m)
    assert "Two writes without a transaction" in page and "internal/order.go:40" in page
    assert 'id="rv-REL-001"' in page and "the independent review adds 2" in page and "DAT-002" in page
    js = json.loads(json.dumps({k: v for k, v in m.items() if not k.startswith("_")}, default=str))
    assert js["independent_review"]["verdict"] == "FAIL"


def test_a_review_of_another_commit_is_marked_stale(tmp_path, monkeypatch):
    monkeypatch.setattr(report, "git_info", lambda root: {"commit": "fff9999", "branch": "main", "dirty": False})
    m = layered(tmp_path, review=REVIEW)
    assert m["independent_review"]["stale"] is True
    assert "graded another commit" in report.render_html(m)


def test_a_broken_layer_file_is_named_and_left_out(tmp_path):
    m = layered(tmp_path, probe="not json", review={"version": 1, "verdict": "MAYBE"})
    assert m["probe"] is None and m["independent_review"] is None
    assert len(m["layer_errors"]) == 2 and "probe:" in m["layer_errors"][0]
    assert m["result"] == "PASS"


def test_local_check_picks_up_the_layer_files_in_the_report_dir(tmp_path):
    rd = tmp_path / ".api-standards"
    rd.mkdir()
    (rd / "review.json").write_text("{}")
    assert lc.layer_file(None, tmp_path, Path(".api-standards"), "review.json") == rd / "review.json"
    assert lc.layer_file(None, tmp_path, Path(".api-standards"), "probe-result.json") is None


def test_the_overview_leads_with_the_gist_and_the_modules_and_never_hides_everything(tmp_path):
    page = report.render_html(layered(tmp_path, PROBE, REVIEW))
    ov = page[page.index('id="p-overview"'):page.index('id="p-todo"')]
    assert ov.index("At a glance") < ov.index("id='modules'") < ov.index('id="steps"')
    assert "3 APIs</strong> with a spec" in ov and 'href="#todo-local"' in ov
    # hiding pages needs :has(); a viewer without it must still show every page, so no hiding rule outside @supports
    css = page[page.index("<style>"):page.index("</style>")]
    outside = css.split("@supports selector(:has(a)){")[0]
    assert ".page{display:none}" not in outside and ".page{display:none}" in css


def test_the_endpoint_list_has_the_operations_of_a_path_item_given_by_ref(tmp_path):
    spec = tmp_path / "openapi.yaml"
    spec.write_text("openapi: 3.1.0\npaths:\n  /v1/files:\n    $ref: './files.yaml'\n")
    (tmp_path / "files.yaml").write_text("get: {}\n")
    assert list(report.module_model([spec], [], None, None).status) == ["GET /v1/files"]


def test_routes_without_a_spec_join_their_module_as_no_spec(tmp_path):
    m = layered(tmp_path)
    route = {"group": 1, "status": "fail", "rule": "GEN-001", "rule_title": "Spec first", "message": "route-not-in-spec",
             "location": "", "link": "", "note": ""}
    mods = report.module_model([tmp_path / "api" / "openapi.yaml"],
                               [{**route, "target": "route:POST /api/v1/orders"}, {**route, "target": "route:GET /api/accounts/:id"}],
                               None, None)
    assert mods.status["POST /api/v1/orders"] == "nospec" and mods.tag_of["POST /api/v1/orders"] == "orders"
    assert "GET /api/accounts/{id}" in mods.modules["accounts"]
    st = mods.mod_stats(mods.modules["accounts"])
    assert mods.mod_state(st) == "nospec" and mods.mod_state(mods.mod_stats(mods.modules["orders"])) != "nospec"
    m["_mods"] = mods
    page = report.render_html(m)
    assert "Only 3 of the 5 routes the code serves have a spec" in page and "id='p-m-accounts'" in page
    assert "no spec describes it" in page
