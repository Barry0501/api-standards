"""The GitHub workflows: the reusable one runs a service's own code, so it gets no token and no unpinned tool."""
from pathlib import Path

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
