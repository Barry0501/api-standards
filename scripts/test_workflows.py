"""The GitHub workflows: the reusable one runs a service's own code, so it gets no token and no unpinned tool."""
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
WORKFLOWS = ROOT / ".github" / "workflows"


def load(name):
    return yaml.safe_load((WORKFLOWS / name).read_text(encoding="utf-8"))


def steps(name):
    return [s for job in load(name)["jobs"].values() for s in job["steps"]]


def test_the_code_of_a_service_finds_no_token_in_its_checkout():
    checkouts = [s for s in steps("api-checks.yml") if s.get("uses", "").startswith("actions/checkout@")]
    assert len(checkouts) == 4
    assert all(s["with"]["persist-credentials"] is False for s in checkouts)
    wf = load("api-checks.yml")
    assert wf["permissions"] == {"contents": "read"}
    assert all("permissions" not in job for job in wf["jobs"].values())


def test_the_service_example_grants_the_called_workflow_only_read_access():
    example = yaml.safe_load((ROOT / "docs" / "service-ci.example.yml").read_text(encoding="utf-8"))
    assert example["permissions"] == {"contents": "read"}
    assert all("permissions" not in job for job in example["jobs"].values())


ALL = ["api-checks.yml", "self-test.yml"]


@pytest.mark.parametrize("name", ALL)
def test_every_action_is_pinned_to_a_commit(name):
    used = [s["uses"] for s in steps(name) if "uses" in s]
    assert used and [u for u in used if not re.fullmatch(r"[\w./-]+@[0-9a-f]{40}", u)] == []


@pytest.mark.parametrize("name", ALL)
def test_the_tools_of_ci_are_the_ones_pinned(name):
    """Spectral comes from toolchain.py (tools.lock); a pip install is hash-checked or names exact versions."""
    lines = [line for s in steps(name) for line in s.get("run", "").splitlines()]
    assert not [line for line in lines if re.search(r"\bnpx\b|\bnpm (i|install)\b", line)]
    for line in [line for line in lines if "pip install" in line]:
        args = line.split("pip install", 1)[1].split()
        assert "--require-hashes" in args or all(re.fullmatch(r"[\w-]+==\d+\.\d+\.\d+", a) for a in args), line


def run_rel_002(service, migrations_dir):
    """The REL-002 step as Actions runs it: every ${{ inputs.x }} is pasted into the text before the shell reads it."""
    step = next(s for s in load("api-checks.yml")["jobs"]["migrations"]["steps"] if s.get("name", "").startswith("REL-002"))

    def expand(text):
        return text.replace("${{ inputs.migrations_dir }}", migrations_dir).replace("${{ inputs.config_path }}", "")

    (service / ".standards").symlink_to(ROOT)
    env = {**os.environ, **{k: expand(v) for k, v in step["env"].items()}}
    env["PATH"] = str(Path(sys.executable).parent) + os.pathsep + env["PATH"]
    return subprocess.run(["bash", "-eo", "pipefail", "-c", expand(step["run"])], cwd=service, env=env,
                          capture_output=True, text=True)


def test_migrations_dir_is_a_path_never_shell_code(tmp_path):
    run_rel_002(tmp_path, "$(touch PWNED)`touch PWNED2`migrations")
    assert not list(tmp_path.glob("PWNED*"))


@pytest.mark.parametrize("sql, code", [
    ("CREATE TABLE a (id TEXT, tenant_id TEXT, created_at TEXT, created_by TEXT, updated_at TEXT, updated_by TEXT,"
     " deleted_at TEXT, version INT);", 0),
    ("CREATE TABLE a (id TEXT);", 1),
])
def test_migrations_dir_with_a_space_is_still_checked(tmp_path, sql, code):
    (tmp_path / "db migrations").mkdir()
    (tmp_path / "db migrations" / "001.sql").write_text(sql)
    r = run_rel_002(tmp_path, "db migrations")
    assert r.returncode == code, r.stdout + r.stderr


def test_a_bearer_only_service_can_hand_its_token_to_the_runtime_stage():
    secrets = load("api-checks.yml")[True]["workflow_call"]["secrets"]   # YAML 1.1 reads the key `on` as true
    assert secrets["runtime_bearer_token"]["required"] is False and secrets["runtime_session_cookie"]["required"] is False
    env = next(s for s in steps("api-checks.yml") if s.get("name") == "check.py")["env"]
    assert env["API_STANDARDS_BEARER_TOKEN"] == "${{ secrets.runtime_bearer_token }}"
    assert env["API_STANDARDS_SESSION_COOKIE"] == "${{ secrets.runtime_session_cookie }}"
