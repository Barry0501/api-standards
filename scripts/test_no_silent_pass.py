"""A step that had nothing to check must never report PASS: it says NOT RUN, or fails as ENG-001 / exit 2.
One test per place where an empty input used to pass silently."""
import subprocess
import sys
from pathlib import Path

import pytest

import check
import local_check as lc
import project_config
import report
import run_tool

SCRIPTS = Path(__file__).resolve().parent
GOOD_TABLE = ("CREATE TABLE notes (id TEXT PRIMARY KEY, tenant_id TEXT, created_at TIMESTAMPTZ, created_by TEXT,"
              " updated_at TIMESTAMPTZ, updated_by TEXT, deleted_at TIMESTAMPTZ, version INT);\n")


def migrations(*args):
    p = subprocess.run([sys.executable, str(SCRIPTS / "check_migrations.py"), *map(str, args)],
                       capture_output=True, text=True)
    return p.returncode, p.stdout + p.stderr


# ---------- migrations (REL-002) ----------

def test_migrations_without_a_directory_checked_nothing(tmp_path):
    code, out = migrations("--dir", tmp_path / "absent")
    assert code == 3 and "nothing checked" in out


def test_migrations_without_create_table_checked_nothing(tmp_path):
    (tmp_path / "001.sql").write_text("INSERT INTO x VALUES (1);\nCREATE TEMP TABLE t (a int);\n")
    code, out = migrations("--dir", tmp_path)
    assert code == 3 and "no CREATE TABLE" in out


def test_a_create_table_it_cannot_read_is_reported(tmp_path):
    (tmp_path / "001.sql").write_text(GOOD_TABLE + "\nCREATE TABLE archive AS SELECT * FROM notes;\n"
                                      "CREATE TEMP TABLE scratch ON COMMIT DROP AS SELECT 1;\n")
    code, out = migrations("--dir", tmp_path)
    assert code == 2 and "table archive" in out and "scratch" not in out


def test_unlogged_tables_are_read(tmp_path):
    (tmp_path / "001.sql").write_text(GOOD_TABLE.replace("CREATE TABLE", "CREATE UNLOGGED TABLE"))
    assert migrations("--dir", tmp_path)[0] == 0


def test_local_check_shows_migrations_not_run(tmp_path, monkeypatch):
    monkeypatch.setattr(lc, "run", lambda cmd, cwd, env=None: 3)
    (tmp_path / "migrations").mkdir()
    status, note = lc.step_migrations(tmp_path, tmp_path / "migrations", tmp_path / "c.yaml")
    assert status == "NOT RUN" and "ORM" in note
    status, _ = lc.step_migrations(tmp_path, tmp_path / "db", tmp_path / "c.yaml")
    assert status == "NOT RUN"
    monkeypatch.setattr(lc, "run", lambda cmd, cwd, env=None: 2)
    assert lc.step_migrations(tmp_path, tmp_path / "migrations", tmp_path / "c.yaml")[0] == "ERROR"


# ---------- specs, coverage, error codes ----------

def ctx_for(tmp_path, spec_text, service=None):
    spec = tmp_path / "openapi.yaml"
    spec.write_text(spec_text)
    cfg = project_config.load_full(tmp_path / "absent.yaml")[0]
    cfg["service"].update(service or {})
    return check.Ctx(tmp_path, cfg, [{"name": "api", "path": spec, "rel": "openapi.yaml"}], tmp_path)


def test_a_spec_without_operations_is_reported(tmp_path):
    for text in ("openapi: 3.1.0\n", "openapi: 3.1.0\npaths: {}\n", "openapi: 3.1.0\npaths:\n  /v1/x:\n    summary: s\n"):
        out = check.stage_preflight(ctx_for(tmp_path, text))
        assert [f["tool_id"] for f in out] == ["spec-no-operations"], text


def test_coverage_with_every_route_left_out_is_an_engine_failure(tmp_path):
    (tmp_path / "r.json").write_text('[{"method": "GET", "path": "/v1/orders"}]')
    ctx = ctx_for(tmp_path, "openapi: 3.1.0\npaths:\n  /v1/orders:\n    get: {}\n",
                  {"routes_command": f"{sys.executable} -c \"print(open('r.json').read())\"", "infra_routes": ["/*"]})
    check.stage_preflight(ctx)
    out = check.stage_coverage(ctx)
    assert [f["rule"] for f in out] == ["ENG-001"] and "nothing was checked" in out[0]["message"]


def test_error_codes_command_printing_nothing_is_an_engine_failure(tmp_path):
    ctx = ctx_for(tmp_path, "openapi: 3.1.0\npaths:\n  /v1/orders:\n    get: {}\n",
                  {"error_codes_command": f"{sys.executable} -c \"print('[]')\""})
    check.stage_preflight(ctx)
    out = check.stage_catalog(ctx)
    assert any(f["rule"] == "ENG-001" and "empty list" in f["message"] for f in out)


# ---------- report ----------

def test_not_run_steps_send_their_ci_only_rules_to_the_review(tmp_path):
    rules_md = Path(report.STANDARDS) / "docs" / "rules.md"
    results = [("error codes", "NOT RUN", ""), ("migrations", "NOT RUN", ""), ("route coverage", "NOT RUN", "")]
    codes = [r["code"] for r in report.ci_only_rules(rules_md, "acme/api-standards", "v1", results)]
    assert "ERR-002" in codes                      # Scan: CI, so only this list brings it to the review
    assert "GEN-001" not in codes and "REL-002" not in codes   # Scan: CI + AI, already in the review's own list


def test_runtime_with_nothing_to_probe_is_an_engine_failure():
    import runtime_check as rc
    doc = {"openapi": "3.1.0", "paths": {"/v1/orders/{order_id}": {"delete": {}}}}   # no body, no GET
    found, _ = rc.check_spec(doc, "api", rc.Client("http://127.0.0.1:9", None, None, 1), {})
    assert any(f["rule"] == "ENG-001" and "nothing to probe" in f["message"] for f in found)


# ---------- a spec that is not there, or is no spec ----------

@pytest.mark.parametrize("text, tool_id", [(None, "spec-missing"), ("title: a note\n", "spec-not-openapi"),
                                           ("- a\n- b\n", "spec-not-openapi"), ("a: [", "spec-unreadable")])
def test_a_missing_or_foreign_spec_is_gen_001(tmp_path, text, tool_id):
    ctx = ctx_for(tmp_path, text or "")
    if text is None:
        (tmp_path / "openapi.yaml").unlink()
    out = check.stage_preflight(ctx)
    assert [(f["rule"], f["tool_id"]) for f in out] == [("GEN-001", tool_id)] and ctx.specs_ok == []


# ---------- a stage or a canary that went wrong ----------

def test_a_stage_that_crashes_is_an_engine_failure_not_an_empty_result(tmp_path):
    def crash(ctx):
        raise KeyError("boom")

    out = check.run_stage(ctx_for(tmp_path, "openapi: 3.1.0\n"), "catalog", crash)
    assert [f["rule"] for f in out] == ["ENG-001"] and "boom" in out[0]["message"]


def canary_with(tmp_path, monkeypatch, found, expected, status="fail"):
    listing = tmp_path / "expected.txt"
    listing.write_text("".join(f"{code}\n" for code in expected))
    monkeypatch.setattr(check, "CANARY_EXPECTED", listing)
    monkeypatch.setattr(check, "spectral_findings", lambda ctx, name, spec, rs, label: [{"rule": r} for r in found])
    monkeypatch.setattr(check.gate, "judge", lambda *a: [{"status": status}])
    return check.canary(ctx_for(tmp_path, "openapi: 3.1.0\n"))


@pytest.mark.parametrize("found, expected, status, why", [
    (["DAT-005"], ["DAT-005", "DAT-006"], "fail", "missing ['DAT-006']"),
    (["DAT-005", "DAT-006"], ["DAT-005"], "fail", "unexpected ['DAT-006']"),
    (["DAT-005"], ["DAT-005"], "info", "does not fail the known-bad spec"),
])
def test_a_canary_that_differs_is_an_engine_failure(tmp_path, monkeypatch, found, expected, status, why):
    out = canary_with(tmp_path, monkeypatch, found, expected, status)
    assert [f["rule"] for f in out] == ["ENG-001"] and why in out[0]["message"]


def test_a_canary_that_matches_reports_nothing(tmp_path, monkeypatch):
    assert canary_with(tmp_path, monkeypatch, ["DAT-005"], ["DAT-005"]) == []


# ---------- tool output ----------

def tool(tmp_path, script, **kw):
    return run_tool.run("t", [sys.executable, "-c", script], cwd=tmp_path, **kw)


def test_an_output_file_of_an_earlier_run_is_never_read(tmp_path):
    out = tmp_path / "out.json"
    out.write_text("[]")
    with pytest.raises(run_tool.ToolFailure, match="wrote no output"):
        tool(tmp_path, "pass", valid_exits={0}, output=out)


def test_only_the_valid_exit_codes_are_accepted(tmp_path):
    with pytest.raises(run_tool.ToolFailure, match="exited 3"):
        tool(tmp_path, "print('[]'); raise SystemExit(3)", valid_exits={0, 1})
    assert tool(tmp_path, "print('[1]'); raise SystemExit(1)", valid_exits={0, 1}) == (1, [1])
