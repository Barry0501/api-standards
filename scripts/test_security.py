"""The checking tools run inside repositories they do not trust: nothing in the service repo may run by being there."""
import os
import subprocess
from types import SimpleNamespace

import pytest

import check
import project_config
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


@pytest.mark.parametrize("branch", ["--upload-pack=touch PWNED", "-q"])
def test_a_base_branch_that_looks_like_an_option_is_a_config_error(branch):
    with pytest.raises(project_config.ConfigError, match="base_branch"):
        project_config.validate_v2({"standards_version": "v1.9.0", "standards_repo": "o/r", "base_branch": branch})


def test_an_ordinary_base_branch_is_accepted():
    cfg = project_config.validate_v2({"standards_version": "v1.9.0", "standards_repo": "o/r", "base_branch": "release/1.x-rc"})
    assert cfg["base_branch"] == "release/1.x-rc"


def test_git_fetch_never_reads_the_branch_as_an_option(tmp_path):
    def git(where, *args):
        subprocess.run(["git", "-C", str(where), *args], check=True, capture_output=True)

    remote, service = tmp_path / "remote", tmp_path / "service"
    for d in (remote, service):
        d.mkdir()
        git(d, "init", "--quiet")
    git(service, "remote", "add", "origin", str(remote))
    ctx = SimpleNamespace(root=service, cfg={"base_branch": f"--upload-pack=touch {tmp_path / 'PWNED'};"}, _base=None)
    sha, why = check.base_ref(ctx)
    assert sha is None and "cannot be resolved" in why
    assert not (tmp_path / "PWNED").exists()
