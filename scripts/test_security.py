"""The checking tools run inside repositories they do not trust: nothing in the service repo may run by being there."""
import os

import toolchain


def test_installing_the_tools_runs_no_python_file_of_the_current_directory(tmp_path, monkeypatch):
    service = tmp_path / "service"
    service.mkdir()
    for name in ("venv", "pip"):
        (service / f"{name}.py").write_text(f"open('PWNED_{name}', 'w').close()\nraise SystemExit(1)\n")
    empty = tmp_path / "requirements.lock"
    empty.write_text("")
    monkeypatch.chdir(service)
    monkeypatch.delenv("PYTHONSAFEPATH", raising=False)
    monkeypatch.setattr(toolchain, "cache_dir", lambda: tmp_path / "cache")
    monkeypatch.setattr(toolchain, "lock", lambda: {"python": {"requirements": str(empty)}})
    py = toolchain.ensure_python()
    assert not list(service.glob("PWNED_*"))
    assert os.path.exists(py)
