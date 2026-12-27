"""grade.py fails a run that did not do its task, instead of giving an untouched module a good score."""
import subprocess
import sys
from pathlib import Path

import pytest

import grade
import make_big_service
import make_service

HERE = Path(__file__).resolve().parent
ORDERS = HERE.parents[1] / "ontology" / "examples" / "orders.ontology.yaml"


@pytest.fixture(scope="module")
def untouched(tmp_path_factory):
    """task -> the module an agent is given for it, unchanged."""
    small, big = tmp_path_factory.mktemp("small"), tmp_path_factory.mktemp("big")
    make_service.write(small)
    subprocess.run([sys.executable, str(HERE / "make_big_service.py"), str(big)], check=True, capture_output=True)
    paths = {f"T{n}": ORDERS for n in (1, 2, 3, 4)}
    paths |= {f"T{n}": small / "ontology" / "operations.ontology.yaml" for n in (5, 6, 7, 8)}
    paths |= {f"T{n}": big / "ontology" / "operations.ontology.yaml" for n in (9, 10, 11, 12)}
    return paths


@pytest.mark.parametrize("task", [f"T{n}" for n in range(1, 13)])
def test_an_untouched_module_is_not_a_completed_run(untouched, task):
    result = grade.grade(task, untouched[task])
    assert result["completed"] is False and result["not_done"], result
    assert not [item for item in result["rubric"] if item.startswith("done")]


@pytest.mark.parametrize("run, violations", [("haiku-q2-T9", 4), ("haiku-T10", 2), ("sonnet-T9", 0), ("base-T3", 1)])
def test_a_saved_run_is_completed_and_counts_as_published(run, violations):
    result = grade.grade(run.rsplit("-", 1)[1], HERE / "runs" / f"{run}.ontology.yaml")
    assert (result["completed"], result["violations"]) == (True, violations), result


def test_the_command_line_fails_a_run_that_did_not_do_the_task():
    cli = [sys.executable, str(HERE / "grade.py")]
    assert subprocess.run([*cli, "T1", str(ORDERS)], capture_output=True).returncode == 1
    assert subprocess.run([*cli, "T1", str(HERE / "runs" / "base-T1.ontology.yaml")], capture_output=True).returncode == 0
    assert subprocess.run([*cli, "T1", str(HERE / "absent.yaml")], capture_output=True).returncode == 2
