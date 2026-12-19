"""Tests for scripts/trend.py: what counts as better or worse, and that a run that checked less never looks better."""
import json
from pathlib import Path

import local_check as lc
import pytest
import report
import trend

VERSION = (Path(__file__).resolve().parent.parent / "VERSION").read_text().strip()
STEPS = ("spec", "breaking", "runtime")


def a_report(rules: dict, *, steps=None, version=VERSION, rules_id="r1", commit="abc1234", at="2026-12-10T08:00:00Z",
             modules=None, statuses=None, problems=(), result=None):
    """report.json as local_check.py writes it, cut down to what trend.py reads. `rules`: code -> number of findings."""
    fix_list = [{"rule": code, "kind": "local", "occurrences": [{"status": (statuses or {}).get(code, "fail")}] * n}
                for code, n in rules.items() if n]
    steps = steps or {s: "PASS" for s in STEPS}
    return {"standards_version": version, "rules_id": rules_id, "generated_at": at, "result": result or "FAIL",
            "exit_code": 1, "git": {"commit": commit, "branch": "main", "dirty": False}, "gate": {"problems": list(problems)},
            "steps": [{"name": n, "status": s, "note": ""} for n, s in steps.items()], "fix_list": fix_list,
            "modules": [{"module": m, "spec_findings": n} for m, n in (modules or {}).items()]}


@pytest.fixture
def run(tmp_path, capsys):
    """Write the report where local_check.py would, run trend.py, return (exit code, its JSON)."""
    def go(data, *args, today="2026-12-18"):
        directory = tmp_path / ".api-standards"
        directory.mkdir(exist_ok=True)
        (directory / "report.json").write_text(json.dumps(data))
        code = trend.main(["--root", str(tmp_path), "--format", "json", "--today", today, *args])
        return code, json.loads(capsys.readouterr().out)
    return go


def history(tmp_path) -> list[dict]:
    return [json.loads(x) for x in (tmp_path / ".api-standards" / "history.jsonl").read_text().splitlines()]


TEN = {"URL-003": 4, "COL-001": 6}
SEVEN = {"URL-003": 1, "COL-001": 6}
NINE = {"URL-003": 3, "COL-001": 6}      # one rule up, the total still under the first run


# ---------- the five checks of the spec ----------

def test_ten_then_seven_then_nine_is_baseline_improved_worsened(run):
    code, res = run(a_report(TEN))
    assert (code, res["status"], res["total"]) == (0, "baseline", 10)
    code, res = run(a_report(SEVEN, commit="bbb2222"))
    assert (code, res["status"], res["total"]) == (0, "improved", 7)
    assert res["rules"] == [{"name": "URL-003", "before": 4, "after": 1}]
    code, res = run(a_report(NINE))
    assert (code, res["status"], res["total"]) == (1, "worsened", 9)
    assert res["rules"] == [{"name": "URL-003", "before": 1, "after": 3}]
    assert res["reference"]["commit"] == "bbb2222"


def test_a_step_that_did_not_run_this_time_is_incomplete_not_better(run):
    run(a_report(TEN))
    less = a_report({"URL-003": 1}, steps={"spec": "PASS", "breaking": "PASS", "runtime": "NOT RUN"})
    code, res = run(less)
    assert (code, res["status"]) == (2, "incomplete") and any("runtime" in n for n in res["notes"])
    # and the next run without it is not compared with that thin one: still incomplete, never "ok" or "improved"
    code, res = run(less)
    assert (code, res["status"]) == (2, "incomplete")
    # with the step back, it is compared with the last full run
    code, res = run(a_report(SEVEN))
    assert (code, res["status"], res["reference"]["total"]) == (0, "improved", 10)


def test_another_standards_version_is_a_new_baseline_that_names_the_change(run):
    run(a_report(SEVEN, version="v1.0.0"))
    code, res = run(a_report(TEN, version="v2.0.0"))
    assert (code, res["status"], res["reference"]) == (0, "baseline", None)
    assert any("v1.0.0" in n and "v2.0.0" in n for n in res["notes"])


def test_two_runs_on_the_same_report_append_two_lines_and_the_second_is_ok(run, tmp_path):
    run(a_report(TEN))
    first = (tmp_path / ".api-standards" / "history.jsonl").read_bytes()
    code, res = run(a_report(TEN))
    assert (code, res["status"]) == (0, "ok")
    now = (tmp_path / ".api-standards" / "history.jsonl").read_bytes()
    assert now.startswith(first) and len(history(tmp_path)) == 2      # earlier lines are never rewritten


@pytest.mark.parametrize("content", [None, "", "not json\n", '{"status": "ok"}\n'])
def test_the_exit_code_of_local_check_does_not_depend_on_the_history(tmp_path, monkeypatch, content):
    monkeypatch.setattr(lc, "run", lambda cmd, cwd, env=None: 0)
    if content is not None:
        (tmp_path / ".api-standards").mkdir()
        (tmp_path / ".api-standards" / "history.jsonl").write_text(content)
    assert lc.main(["--root", str(tmp_path), "--spec", "a.yaml"]) == 0
    assert (tmp_path / ".api-standards" / "report.json").exists()


# ---------- what counts, and what may not count as better ----------

def test_more_findings_in_one_module_is_worse_even_when_the_total_fell(run):
    run(a_report(TEN, modules={"orders": 8, "vouchers": 2}))
    code, res = run(a_report(SEVEN, modules={"orders": 2, "vouchers": 5}))
    assert (code, res["status"]) == (1, "worsened") and {"name": "vouchers", "before": 2, "after": 5} in res["modules"]


def test_a_waiver_is_not_a_fix(run):
    run(a_report(TEN))
    code, res = run(a_report(TEN, statuses={"URL-003": "exempted"}))
    assert (code, res["status"], res["total"]) == (0, "ok", 10)


@pytest.mark.parametrize("broken", [
    {"steps": {"spec": "PASS", "breaking": "ERROR", "runtime": "PASS"}},
    {"problems": ["required stage base.coverage: no findings file"]},
    {"result": "INCOMPLETE"},
])
def test_a_run_that_broke_is_incomplete_even_the_first_time_and_is_never_compared_with(run, broken):
    code, res = run(a_report(SEVEN, **broken))
    assert (code, res["status"]) == (2, "incomplete")
    code, res = run(a_report(TEN))
    assert (code, res["status"]) == (0, "baseline")


def test_a_broken_checker_finding_is_incomplete(run):
    code, res = run(a_report({"ENG-001": 1}))
    assert (code, res["status"]) == (2, "incomplete")


def test_other_rules_under_the_same_version_start_a_new_baseline(run):
    run(a_report(SEVEN, rules_id="before"))
    code, res = run(a_report(TEN, rules_id="after"))
    assert (code, res["status"]) == (0, "baseline") and any("within" in n for n in res["notes"])


def test_a_step_that_starts_running_is_named_when_it_adds_findings(run):
    run(a_report(SEVEN, steps={"spec": "PASS", "runtime": "NOT RUN"}))
    code, res = run(a_report(TEN, steps={"spec": "PASS", "runtime": "FAIL"}))
    assert (code, res["status"]) == (1, "worsened") and any(n.startswith("runtime ran this time") for n in res["notes"])


def test_a_step_that_does_not_apply_is_not_a_missing_step(run):
    run(a_report(TEN))
    code, res = run(a_report(TEN, steps={"spec": "PASS", "breaking": "PASS", "runtime": "N/A"}))
    assert (code, res["status"]) == (0, "ok")


# ---------- the output of check.py ----------

def a_gate(rules: dict, stages=("base.preflight", "base.spec"), code=1, problems=()):
    return {"standards_version": VERSION, "exit_code": code, "stages": list(stages), "problems": list(problems), "notes": [],
            "findings": [{"rule": r, "status": "fail"} for r, n in rules.items() for _ in range(n)]}


def test_the_output_of_check_py_is_read_too(run):
    code, res = run(a_gate(TEN))
    assert (code, res["status"], res["total"]) == (0, "baseline", 10)
    code, res = run(a_gate(SEVEN))
    assert (code, res["status"]) == (0, "improved")
    code, res = run(a_gate(SEVEN, stages=("base.preflight",)))
    assert (code, res["status"]) == (2, "incomplete") and any("base.spec" in n for n in res["notes"])


def test_readings_of_check_py_and_local_check_are_not_compared_with_each_other(run):
    run(a_report(TEN))
    code, res = run(a_gate(SEVEN))
    assert (code, res["status"]) == (0, "baseline")


# ---------- waivers, and things that stop the run ----------

def waivers(tmp_path, *entries):
    (tmp_path / "api-standards.config.yaml").write_text(f"version: 2\nstandards_version: {VERSION}\n")
    (tmp_path / "standards").mkdir(exist_ok=True)
    (tmp_path / "standards" / "waivers.yaml").write_text(json.dumps({"waivers": list(entries)}))


def test_waivers_that_expire_within_three_days_are_listed(run, tmp_path):
    waivers(tmp_path, *[{"id": f"W-{d}", "rule": "REL-003", "target": "api:paths./v1/x", "expires": f"2026-12-{d}"}
                        for d in (17, 18, 21, 22)])
    _, res = run(a_report(TEN), today="2026-12-18")
    assert [w["id"] for w in res["waivers"]] == ["W-18", "W-21"]


def test_a_waiver_book_that_cannot_be_read_is_said_not_hidden(run, tmp_path):
    waivers(tmp_path, {"id": "W-1", "expires": "soon"})
    code, res = run(a_report(TEN))
    assert code == 0 and any("waiver book" in n for n in res["notes"])


def test_a_report_without_findings_gives_no_reading_and_appends_nothing(run, tmp_path):
    data = a_report(TEN)
    data["gate"] = None      # the spec step did not finish: an empty fix list would look like "all fixed"
    code, res = run(data)
    assert code == 2 and res["status"] is None and not (tmp_path / ".api-standards" / "history.jsonl").exists()


def test_a_damaged_history_stops_the_run_and_is_left_as_it_is(run, tmp_path):
    run(a_report(TEN))
    path = tmp_path / ".api-standards" / "history.jsonl"
    path.write_text(path.read_text() + "half a li")
    before = path.read_bytes()
    code, res = run(a_report(SEVEN))
    assert code == 2 and "line 2" in res["error"] and path.read_bytes() == before


def test_no_report_is_exit_2(tmp_path, capsys):
    assert trend.main(["--root", str(tmp_path)]) == 2
    assert "run local_check.py first" in capsys.readouterr().out


# ---------- the line in the report ----------

def test_the_report_says_how_it_compares_with_the_run_before(run, tmp_path):
    run(a_report(TEN, commit="aaa1111"))
    model = a_report(SEVEN)
    line = trend.report_line(model, tmp_path / ".api-standards" / "history.jsonl")
    assert line == "7 findings, 3 fewer than the run of 2026-12-10 on aaa1111"
    assert len(history(tmp_path)) == 1                                  # writing a report records nothing
    assert trend.report_line(model, tmp_path / "none.jsonl") is None


def test_report_html_shows_the_line_only_when_there_is_a_history(tmp_path, monkeypatch):
    monkeypatch.setattr(lc, "run", lambda cmd, cwd, env=None: 0)
    lc.main(["--root", str(tmp_path), "--spec", "a.yaml"])
    page = tmp_path / ".api-standards" / "report.html"
    assert "Trend:" not in page.read_text()
    (tmp_path / ".api-standards" / "history.jsonl").write_text("broken\n")
    lc.main(["--root", str(tmp_path), "--spec", "a.yaml"])
    assert "Trend: trend not available" in page.read_text()


def test_the_report_carries_the_rules_id(tmp_path):
    m = report.build(tmp_path, {"specs": []}, [], 0, tmp_path / "findings")
    assert m["rules_id"] == report.rules_id() and len(m["rules_id"]) == 12


def test_the_rules_id_follows_the_rules_wherever_the_checkout_lives(tmp_path):
    def checkout(base, ruleset):
        for rel, text in (("rules/registry.yaml", "rules: {}"), ("tools.lock", "{}"), ("spectral/ruleset.mjs", ruleset),
                          ("spectral/test/rules.test.mjs", str(base))):
            (base / rel).parent.mkdir(parents=True, exist_ok=True)
            (base / rel).write_text(text)
        return report.rules_id(base)
    plain = checkout(tmp_path / "a", "one")
    assert checkout(tmp_path / "test" / "node_modules" / "b", "one") == plain      # a folder above is not the ruleset's own
    assert checkout(tmp_path / "test" / "c", "two") != plain


def test_a_worse_trend_changes_no_exit_code(tmp_path, monkeypatch):
    monkeypatch.setattr(lc, "run", lambda cmd, cwd, env=None: 0)
    monkeypatch.setattr(trend, "report_line", lambda model, path: "9 findings, 3 more than the run of 2026-12-10")
    monkeypatch.setattr(trend, "compare", lambda current, history: {"status": "worsened", "total": 9})
    assert lc.main(["--root", str(tmp_path), "--spec", "a.yaml"]) == 0
    scripts = Path(__file__).resolve().parent
    for name in ("check.py", "gate.py"):
        assert "trend" not in (scripts / name).read_text(encoding="utf-8"), f"{name} must not read the trend"


def test_more_findings_in_one_rule_is_worse_even_when_the_total_fell(run):
    run(a_report({"URL-003": 8, "ERR-001": 2}))
    code, res = run(a_report({"URL-003": 2, "ERR-001": 5}))
    assert (code, res["status"], res["total"]) == (1, "worsened", 7)
