"""Tests for scripts/local_check.py: which steps run, and that a check that cannot run never passes."""
import local_check as lc
import pytest


@pytest.fixture
def calls(monkeypatch):
    """Record the commands instead of running them; every tool is installed and succeeds."""
    seen = []
    monkeypatch.setattr(lc, "run", lambda cmd, cwd, env=None: seen.append([str(c) for c in cmd]) or 0)
    monkeypatch.setattr(lc.shutil, "which", lambda tool: f"/bin/{tool}")
    monkeypatch.delenv(lc.SESSION_ENV, raising=False)
    return seen


def rust_service(root):
    (root / "src").mkdir()
    (root / "src" / "main.rs").write_text("fn main() {}\n")
    (root / "Cargo.toml").write_text("[package]\n")
    (root / "migrations").mkdir()


def test_spec_only_project(tmp_path, calls, capsys):
    assert lc.main(["--root", str(tmp_path), "--spec", "a.yaml"]) == 0
    assert len(calls) == 1 and calls[0][-2:] == ["--stage", "spec"]
    assert "NOT RUN  contract" in capsys.readouterr().out


def test_rust_service_runs_every_code_step(tmp_path, calls):
    rust_service(tmp_path)
    assert lc.main(["--root", str(tmp_path)]) == 0
    text = [" ".join(c) for c in calls]
    for part in ("check.py", "ast-grep scan", "check_error_codes.py", "check_migrations.py", "cargo test"):
        assert any(part in t for t in text), part
    assert "--stage" not in text[0]


def test_missing_tool_is_not_a_pass(tmp_path, calls, monkeypatch):
    rust_service(tmp_path)
    monkeypatch.setattr(lc.shutil, "which", lambda tool: None)
    assert lc.main(["--root", str(tmp_path)]) == 2


def test_violation_wins_over_missing_tool(tmp_path, calls, monkeypatch):
    rust_service(tmp_path)
    monkeypatch.setattr(lc.shutil, "which", lambda tool: None)
    monkeypatch.setattr(lc, "run", lambda cmd, cwd, env=None: 1)
    assert lc.main(["--root", str(tmp_path)]) == 1


def test_contract_needs_a_session(tmp_path, calls, monkeypatch):
    argv = ["--root", str(tmp_path), "--spec", "a.yaml", "--url", "http://localhost:8080"]
    assert lc.main(argv) == 2
    monkeypatch.setenv(lc.SESSION_ENV, "abc")
    assert lc.main(argv) == 0
    assert any("Cookie: session_dev=abc" in c for c in calls)


def test_contract_headers():
    assert lc.contract_headers("http://localhost:8080", "s", "v", None)[1::2] == ["Cookie: s_dev=v", "Origin: http://localhost:8080"]
    assert lc.contract_headers("https://a.test/api", "s", "v", None)[1::2] == ["Cookie: __Host-s=v", "Origin: https://a.test"]
    assert lc.contract_headers("https://a.test", "s", "v", "https://app.test")[3] == "Origin: https://app.test"
