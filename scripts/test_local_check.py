"""Tests for scripts/local_check.py: which steps run, and that a check that cannot run never passes."""
import local_check as lc
import pytest


@pytest.fixture
def calls(monkeypatch):
    """Record the commands instead of running them; every command succeeds."""
    seen = []
    monkeypatch.setattr(lc, "run", lambda cmd, cwd, env=None: seen.append([str(c) for c in cmd]) or 0)
    return seen


def full_service(root):
    (root / "api").mkdir()
    (root / "api" / "openapi.yaml").write_text("openapi: 3.1.0\n")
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
