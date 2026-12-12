"""Tests for scripts/local_check.py: which steps run, and that a check that cannot run never passes."""
import local_check as lc
import pytest
from pathlib import Path

VERSION = (Path(__file__).resolve().parent.parent / "VERSION").read_text().strip()


@pytest.fixture
def calls(monkeypatch):
    """Record the commands instead of running them; every command succeeds."""
    seen = []
    monkeypatch.setattr(lc, "run", lambda cmd, cwd, env=None: seen.append([str(c) for c in cmd]) or 0)
    return seen


def full_service(root):
    (root / "api").mkdir()
    (root / "api" / "openapi.yaml").write_text("openapi: 3.1.0\npaths:\n  /v1/orders:\n    get:\n"
                                              "      x-error-codes: [NOT_FOUND]\n")
    (root / "migrations").mkdir()


def test_spec_only_project(tmp_path, calls, capsys):
    assert lc.main(["--root", str(tmp_path), "--spec", "a.yaml"]) == 0
    assert len(calls) == 1 and calls[0][-2:] == ["--stage", "spec"]
    out = capsys.readouterr().out
    assert "did not call a running instance of the API" in out
    assert "NOT RUN  runtime" in out


def test_every_step_runs(tmp_path, calls):
    full_service(tmp_path)
    assert lc.main(["--root", str(tmp_path)]) == 0
    text = [" ".join(c) for c in calls]
    for part in ("check.py", "check_error_codes.py", "check_migrations.py"):
        assert any(part in t for t in text), part
    assert "--stage" not in text[0]
    assert any("--shared-catalog" in t for t in text)


def exit_codes(check_py, others):
    """A run() that gives check.py one exit code and every other command another."""
    return lambda cmd, cwd, env=None: check_py if any("check.py" == str(c).rsplit("/", 1)[-1] for c in cmd) else others


def test_a_step_that_cannot_run_is_not_a_pass(tmp_path, monkeypatch):
    full_service(tmp_path)
    monkeypatch.setattr(lc, "run", exit_codes(2, 0))
    assert lc.main(["--root", str(tmp_path)]) == 2


def test_violation_wins_over_a_step_that_cannot_run(tmp_path, monkeypatch):
    full_service(tmp_path)
    monkeypatch.setattr(lc, "run", exit_codes(2, 1))
    assert lc.main(["--root", str(tmp_path)]) == 1


def test_runtime_url_adds_the_runtime_stage(tmp_path, calls, capsys):
    assert lc.main(["--root", str(tmp_path), "--spec", "a.yaml", "--runtime-url", "http://localhost:8000"]) == 0
    assert calls[0][-6:] == ["--stage", "spec", "--stage", "runtime", "--runtime-url", "http://localhost:8000"]
    assert "NOT RUN  runtime" not in capsys.readouterr().out


# ---------- steps that checked nothing say NOT RUN ----------

def test_error_codes_with_nothing_to_read_is_not_run(tmp_path, calls, capsys):
    (tmp_path / "api").mkdir()
    (tmp_path / "api" / "openapi.yaml").write_text("openapi: 3.1.0\npaths: {}\n")
    assert lc.main(["--root", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "NOT RUN  error codes" in out
    assert not any("check_error_codes.py" in " ".join(c) for c in calls)


def test_error_codes_spec_only_says_so(tmp_path, calls):
    full_service(tmp_path)
    status, note = lc.step_error_codes([tmp_path / "api" / "openapi.yaml"], tmp_path, tmp_path / "errors.yaml")
    assert status == "PASS" and "error_codes_command" in note


def test_route_coverage_is_not_run_without_routes_command(tmp_path, calls, capsys):
    full_service(tmp_path)
    lc.main(["--root", str(tmp_path)])
    assert "NOT RUN  route coverage" in capsys.readouterr().out


# ---------- runtime.probe_command: run by the runtime stage, shown in the summary, never the exit code ----------

def probe_service(root, probe=True):
    (root / "api-standards.config.yaml").write_text(
        "version: 2\nstandards_version: " + VERSION + "\nruntime:\n  base_url: http://localhost:8000\n" + ("  probe_command: ./probes.sh\n" if probe else ""))


def test_probe_out_is_passed_only_with_a_probe_command_and_an_instance(tmp_path, calls):
    probe_service(tmp_path)
    lc.main(["--root", str(tmp_path), "--spec", "a.yaml"])
    assert "--probe-out" in calls[0]
    assert calls[0][calls[0].index("--probe-out") + 1].endswith("probe-result.json")
    calls.clear()
    lc.main(["--root", str(tmp_path), "--spec", "a.yaml", "--no-report"])
    assert "--probe-out" not in calls[0]


def test_probe_failures_are_reported_but_never_change_the_exit_code(tmp_path, monkeypatch, capsys):
    import json
    probe_service(tmp_path)
    out = tmp_path / ".api-standards"

    def fake(cmd, cwd, env=None):
        out.mkdir(exist_ok=True)
        (out / "probe-result.json").write_text(json.dumps({"version": 1, "log": [], "results": [
            {"rule": "STS-003", "kind": "fail"}, {"rule": "STS-002", "kind": "pass"}]}))
        (out / "probe-run.json").write_text(json.dumps({"exit": 1, "written": True}))
        return 0
    monkeypatch.setattr(lc, "run", fake)
    assert lc.main(["--root", str(tmp_path), "--spec", "a.yaml"]) == 0
    assert "INFO     probes         2 checks, 1 failed" in capsys.readouterr().out


def test_probe_command_without_a_result_is_an_error_line_not_a_failed_gate(tmp_path, monkeypatch, capsys):
    import json
    probe_service(tmp_path)

    def fake(cmd, cwd, env=None):
        (tmp_path / ".api-standards").mkdir(exist_ok=True)
        (tmp_path / ".api-standards" / "probe-run.json").write_text(json.dumps({"exit": 2, "written": False,
                                                                                "note": "no result"}))
        return 0
    monkeypatch.setattr(lc, "run", fake)
    assert lc.main(["--root", str(tmp_path), "--spec", "a.yaml", "--no-report"]) == 0   # --no-report: not even asked
    assert "NOT RUN  probes" in capsys.readouterr().out
    assert lc.main(["--root", str(tmp_path), "--spec", "a.yaml"]) == 0
    assert "ERROR    probes         no probe result" in capsys.readouterr().out


def test_probe_command_without_an_instance_says_not_run(tmp_path, calls, capsys):
    (tmp_path / "api-standards.config.yaml").write_text("version: 2\nstandards_version: " + VERSION + "\nruntime:\n  probe_command: ./probes.sh\n")
    lc.main(["--root", str(tmp_path), "--spec", "a.yaml"])
    assert "NOT RUN  probes" in capsys.readouterr().out


def test_runtime_not_reached_is_an_error_that_says_the_tool_did_not_fail(tmp_path, monkeypatch):
    import gate
    finding = lambda msg, eng: {"rule": "ENG-001" if eng else "ERR-005", "status": "fail", "tool": "runtime",  # noqa: E731
                                "engine_error": eng, "message": msg}
    monkeypatch.setattr(lc.project_config, "load_full", lambda p: ({}, None))
    monkeypatch.setattr(gate, "evaluate", lambda *a: {"problems": [], "findings": [
        finding("not checked (the check did not reach the handler, the tool did not fail): ...", True),
        finding("trace_id", False)]})
    _, rt, _, _ = lc.split_by_stage(tmp_path, 2)
    assert rt[0] == "ERROR" and "1 violation(s)" in rt[1] and "did not reach the handler" in rt[1]
    monkeypatch.setattr(gate, "evaluate", lambda *a: {"problems": [], "findings": [finding("stage crashed", True)]})
    assert lc.split_by_stage(tmp_path, 2)[1][1].startswith("a check could not run")


def test_error_codes_in_api_standards_use_the_catalog_template(calls):
    """Run inside api-standards, the default service catalog is the shared one: the samples' business codes come from
    docs/catalog.example.yaml instead, or every business code would be a false ERR-002."""
    sample = lc.STANDARDS / "examples" / "orders.openapi.yaml"
    status, note = lc.step_error_codes([sample], lc.STANDARDS, lc.STANDARDS / "errors" / "catalog.yaml")
    cmd = calls[-1]
    assert cmd[cmd.index("--catalog") + 1] == str(lc.STANDARDS / "docs" / "catalog.example.yaml")
    assert status == lc.PASS and "docs/catalog.example.yaml" in note


def test_error_codes_in_a_service_keep_its_own_catalog(tmp_path, calls):
    full_service(tmp_path)
    lc.step_error_codes([tmp_path / "api" / "openapi.yaml"], tmp_path, tmp_path / "errors" / "catalog.yaml")
    cmd = calls[-1]
    assert cmd[cmd.index("--catalog") + 1] == str(tmp_path / "errors" / "catalog.yaml")


def test_orders_sample_error_codes_pass_in_api_standards():
    """The real command on the sample: ORDER_ALREADY_SHIPPED is in the template catalog, so ERR-002 passes."""
    status, note = lc.step_error_codes([lc.STANDARDS / "examples" / "orders.openapi.yaml"], lc.STANDARDS,
                                       lc.STANDARDS / "errors" / "catalog.yaml")
    assert status == lc.PASS, note
