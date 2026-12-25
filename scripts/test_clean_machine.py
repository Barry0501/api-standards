"""On a machine without PyYAML every command still works: it runs again in the toolchain venv ("Nothing is taken from
the machine's own packages", docs/reference.md)."""
import os
import subprocess
import venv
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
ONTOLOGY = ROOT / "ontology" / "examples" / "orders.ontology.yaml"
SPEC = ROOT / "examples" / "orders.openapi.yaml"
COMMANDS = {
    "init": ["scripts/init.py", "--root", "{tmp}", "--repo", "acme/api-standards", "--tenancy", "multi"],
    "sync_copies": ["scripts/sync_copies.py", "--write", "--repo", "acme/api-standards", "--ref", "v1.9.0", "--root", "{tmp}",
                    "--config", "{tmp}/config.yaml"],
    "check_migrations": ["scripts/check_migrations.py", "--dir", "{tmp}/migrations", "--config", "{tmp}/config.yaml"],
    "check_error_codes": ["scripts/check_error_codes.py", "--catalog", str(ROOT / "docs" / "catalog.example.yaml")],
    "generate": ["generator/generate.py", str(ONTOLOGY), "--out", "{tmp}/out"],
    "graph": ["graph/graph.py", "build", "--ontology", "{tmp}/ontology", "--graph", "{tmp}/graph.json"],
    "check_ontology": ["ontology/check_ontology.py", str(ONTOLOGY)],
    "check_conformance": ["ontology/check_conformance.py", str(ONTOLOGY), "{tmp}/spec.yaml"],
}


@pytest.fixture(scope="module")
def bare_python(tmp_path_factory):
    """A Python with the standard library only."""
    d = tmp_path_factory.mktemp("bare")
    venv.EnvBuilder(with_pip=False).create(d)
    python = d / "bin" / "python"
    assert subprocess.run([str(python), "-I", "-c", "import yaml"], capture_output=True).returncode != 0
    return str(python)


@pytest.mark.parametrize("name", COMMANDS)
def test_a_command_runs_without_the_machines_pyyaml(bare_python, tmp_path, name):
    (tmp_path / "config.yaml").write_text("version: 2\nstandards_version: v1.9.0\nstandards_repo: acme/api-standards\n")
    (tmp_path / "migrations").mkdir()
    (tmp_path / "ontology").mkdir()
    (tmp_path / "ontology" / ONTOLOGY.name).write_text(ONTOLOGY.read_text())
    (tmp_path / "spec.yaml").write_text(SPEC.read_text())
    env = {k: v for k, v in os.environ.items() if k != "API_STANDARDS_VENV"}
    args = [a.replace("{tmp}", str(tmp_path)) for a in COMMANDS[name]]
    p = subprocess.run([bare_python, str(ROOT / args[0]), *args[1:]], cwd=tmp_path, capture_output=True, text=True, env=env)
    assert "ModuleNotFoundError" not in p.stderr, p.stderr
    assert p.returncode in (0, 1, 3), p.stdout + p.stderr   # a verdict, not a crash
