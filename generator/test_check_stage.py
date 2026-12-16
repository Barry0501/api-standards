"""Stage base.generate of tier 1's check.py: a service whose config names an ontology is checked against it.

Run: python3 -m pytest generator/

check.py is run as a command, as a service runs it.
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
ORDERS = ROOT / "ontology" / "examples" / "orders.ontology.yaml"
VERSION = (ROOT / "VERSION").read_text().strip() if (ROOT / "VERSION").is_file() else None
SPEC = "api/orders.openapi.yaml"


def version():
    p = subprocess.run([sys.executable, "-B", "-c", "import sys; sys.path.insert(0, sys.argv[1]); import toolchain; "
                        "print(toolchain.version())", str(ROOT / "scripts")], capture_output=True, text=True, check=True)
    return p.stdout.strip()


def config(root: Path, **over):
    cfg = {"version": 2, "standards_version": version(), "specs": [{"name": "orders", "path": SPEC}],
           "ontology": {"dir": "ontology"}}
    cfg.update(over)
    cfg = {k: v for k, v in cfg.items() if v is not None}
    (root / "api-standards.config.yaml").write_text(yaml.safe_dump(cfg, sort_keys=False), encoding="utf-8")


@pytest.fixture
def service(tmp_path):
    if not shutil.which("node") or not shutil.which("npm"):
        pytest.skip("check.py needs node and npm")
    (tmp_path / "api").mkdir()
    (tmp_path / "ontology").mkdir()
    shutil.copy(ROOT / "schemas" / "v1" / "common.yaml", tmp_path / "api" / "common.yaml")
    shutil.copy(ORDERS, tmp_path / "ontology" / ORDERS.name)
    config(tmp_path)
    (tmp_path / "errors").mkdir()
    (tmp_path / "errors" / "catalog.yaml").write_text("codes: {}\n", encoding="utf-8")
    p = subprocess.run([sys.executable, "-B", str(ROOT / "generator" / "generate.py"), "--service", str(tmp_path)],
                       capture_output=True, text=True)
    assert p.returncode == 0, p.stdout + p.stderr
    return tmp_path


def check(root: Path, *args):
    p = subprocess.run([sys.executable, "-B", str(ROOT / "scripts" / "check.py"), "--root", str(root), "--format", "json",
                        *args], capture_output=True, text=True)
    try:
        return p.returncode, json.loads(p.stdout)
    except ValueError:
        return p.returncode, p.stdout + p.stderr


def stage(root: Path):
    code, res = check(root, "--stage", "generate")
    assert isinstance(res, dict), res
    return code, [(f["rule"], f["tool_id"], f["message"]) for f in res["findings"]]


def test_a_freshly_generated_service_passes(service):
    assert stage(service) == (0, [])


def test_a_hand_edit_of_a_generated_spec_fails(service):
    f = service / SPEC
    f.write_text(f.read_text().replace("maxLength: 500", "maxLength: 5000", 1))
    code, found = stage(service)
    assert code == 1
    assert [(r, t) for r, t, _ in found] == [("GEN-001", "generated-differs")]
    assert SPEC in found[0][2] and str(service) not in found[0][2]


def test_a_hand_edit_that_is_valid_for_tier_1_still_fails(service):
    f = service / SPEC
    f.write_text(f.read_text() + "# a harmless comment\n")
    assert check(service, "--stage", "spec")[0] == 0
    assert stage(service)[0] == 1


def test_the_ontology_changed_and_nobody_regenerated(service):
    f = service / "ontology" / ORDERS.name
    f.write_text(f.read_text().replace("max_length: 500", "max_length: 900", 1))
    code, found = stage(service)
    assert code == 1 and [(r, t) for r, t, _ in found] == [("GEN-001", "generated-differs")]


def test_a_generated_spec_was_deleted(service):
    (service / SPEC).unlink()
    code, found = stage(service)
    assert code == 1 and ("GEN-001", "generated-missing") in [(r, t) for r, t, _ in found]


def test_a_generated_spec_replaced_by_a_symlink_to_the_same_bytes(service):
    f = service / SPEC
    (service / "api" / "real").mkdir()
    f.rename(service / "api" / "real" / f.name)
    f.symlink_to(Path("real") / f.name)
    code, found = stage(service)
    assert code != 0 and ("GEN-001", "generated-symlink") in [(r, t) for r, t, _ in found]


def test_a_generated_spec_no_module_gives(service):
    shutil.copy(service / SPEC, service / "api" / "old.openapi.yaml")
    code, found = stage(service)
    assert code == 1 and [(r, t) for r, t, _ in found] == [("GEN-001", "generated-orphan")]


def test_a_generated_spec_that_is_not_listed_would_escape_tier_1(service):
    (service / "api" / "other.yaml").write_text((service / SPEC).read_text())
    config(service, specs=[{"name": "other", "path": "api/other.yaml"}])
    code, found = stage(service)
    assert code == 1 and [(r, t) for r, t, _ in found] == [("GEN-001", "generated-unlisted")]


def test_a_module_code_missing_from_the_catalog_fails(service):
    (service / "errors" / "catalog.yaml").write_text("codes: {}\n", encoding="utf-8")
    code, found = stage(service)
    assert code == 1 and [(r, t) for r, t, _ in found] == [("GEN-001", "generated-catalog")]


def test_an_invalid_ontology_is_reported_with_its_own_code(service):
    f = service / "ontology" / ORDERS.name
    data = yaml.safe_load(f.read_text())
    del data["actions"]["ORD-ACT-001"]["auth"]
    f.write_text(yaml.safe_dump(data, sort_keys=False))
    code, found = stage(service)
    assert code == 1 and {r for r, _, _ in found} == {"ONT-008"}


def test_something_not_supported_yet_is_not_a_pass(service):
    f = service / "ontology" / ORDERS.name
    data = yaml.safe_load(f.read_text())
    data["actions"]["ORD-ACT-001"]["filters"].append({"search": ["order_number"]})
    f.write_text(yaml.safe_dump(data, sort_keys=False))
    code, found = stage(service)
    assert code == 2 and [r for r, _, _ in found] == ["ENG-001"] and "not supported yet" in found[0][2]


def test_a_misnamed_module_file_is_not_a_pass(service):
    (service / "ontology" / "payments.yaml").write_text("", encoding="utf-8")
    code, found = stage(service)
    assert code == 2 and [r for r, _, _ in found] == ["ENG-001"] and "payments.yaml" in found[0][2]


def test_the_configured_directory_does_not_exist(service):
    config(service, ontology={"dir": "nowhere"})
    code, found = stage(service)
    assert code == 2 and [r for r, _, _ in found] == ["ENG-001"]


def test_the_cookie_name_of_the_config_is_the_one_generated(service):
    config(service, session_cookie_name="acme")
    code, found = stage(service)
    assert code == 1 and [(r, t) for r, t, _ in found] == [("GEN-001", "generated-differs")]


def test_the_stage_runs_by_default_when_the_config_names_an_ontology(service):
    code, res = check(service)
    assert isinstance(res, dict), res
    assert "base.generate" in res["required_stages"]


def test_without_an_ontology_in_the_config_nothing_changes(service):
    config(service, ontology=None)
    code, res = check(service)
    assert isinstance(res, dict), res
    assert "base.generate" not in res["required_stages"]


def test_asking_for_the_stage_without_an_ontology_is_an_error(service):
    config(service, ontology=None)
    code, res = check(service, "--stage", "generate")
    assert code == 2 and "needs ontology" in res


@pytest.mark.parametrize("value", ["ontology", {"dir": "../elsewhere"}, {"dir": "/abs"}, {"out": "api"},
                                   {"dir": "ontology", "outt": "api"}, {"dir": "ontology", "out": "../x"}])
def test_a_bad_ontology_key_is_a_config_error(service, value):
    config(service, ontology=value)
    code, res = check(service)
    assert code == 2 and "config error" in res and "ontology" in res
