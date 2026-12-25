"""The GitHub workflows: the reusable one runs a service's own code, so it gets no token and no unpinned tool."""
import re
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
