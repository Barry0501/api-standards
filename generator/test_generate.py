"""Tests for generate.py: an ontology module in, an OpenAPI 3.1 spec out (docs/roadmap.md, phase 2).

Run: python3 -m pytest generator/

Three independent judges of the output: ontology/check_conformance.py (does it say what the ontology says), tier 1's
check.py (does it follow the conventions), and the hand-written examples/orders.openapi.yaml (is it the same API).
"""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SCRIPT = HERE / "generate.py"
ORDERS = ROOT / "ontology" / "examples" / "orders.ontology.yaml"
SAMPLE = ROOT / "examples" / "orders.openapi.yaml"
GOLDEN = HERE / "examples" / "orders.openapi.yaml"
sys.path.insert(0, str(ROOT / "ontology"))
import check_conformance as cc  # noqa: E402


def run(*args, env=None):
    p = subprocess.run([sys.executable, "-B", str(SCRIPT), *map(str, args)], capture_output=True, text=True,
                       env={**os.environ, **(env or {})})
    return p.returncode, p.stdout + p.stderr


@pytest.fixture
def api(tmp_path):
    """An api/ directory as a service has it: common.yaml beside the specs."""
    d = tmp_path / "api"
    d.mkdir()
    shutil.copy(ROOT / "schemas" / "v1" / "common.yaml", d / "common.yaml")
    return d


@pytest.fixture
def onto(tmp_path):
    d = tmp_path / "ontology"
    d.mkdir()
    shutil.copy(ORDERS, d / ORDERS.name)
    return d


def generate(onto, api, *extra):
    return run(onto, "--out", api, *extra)


def change(onto, fn):
    path = onto / ORDERS.name
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    fn(data)
    path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")


# ---------- the three judges ----------

def test_the_output_says_what_the_ontology_says(onto, api):
    code, out = generate(onto, api)
    assert code == 0, out
    assert cc.run(onto / ORDERS.name, api / "orders.openapi.yaml") == ([], 0)


def tier1(spec: Path):
    if not shutil.which("node") or not shutil.which("npm"):
        pytest.skip("tier 1 needs node and npm")
    p = subprocess.run([sys.executable, "-B", str(ROOT / "scripts" / "check.py"), "--root", str(spec.parent.parent),
                        "--spec", str(spec), "--stage", "spec", "--format", "json"], capture_output=True, text=True)
    assert p.returncode in (0, 1), p.stdout + p.stderr
    return json.loads(p.stdout)


def test_the_output_passes_tier_1_with_no_finding_at_all(onto, api):
    assert generate(onto, api)[0] == 0
    res = tier1(api / "orders.openapi.yaml")
    assert res["exit_code"] == 0 and res["findings"] == [], json.dumps(res["findings"], indent=2)


ANNOTATIONS = {"description", "summary", "title", "tags", "info", "readOnly", "example", "examples"}


def wire(path: Path):
    """The API a spec describes: every $ref followed and everything that is only prose taken out."""
    spec = cc.Spec(path)

    def walk(node, file):
        node, file, _ = spec.deref(node, file)
        if isinstance(node, list):
            return [walk(x, file) for x in node]
        if not isinstance(node, dict):
            return node
        out = {}
        for k, v in node.items():
            if k in ANNOTATIONS and not (k in ("description",) and isinstance(v, dict)):
                continue
            out[k] = walk(v, file)
        if "allOf" in out and len(out["allOf"]) == 1 and len(out) == 1:
            return out["allOf"][0]
        if isinstance(out.get("required"), list):
            out["required"] = sorted(out["required"])
        if isinstance(out.get("parameters"), list):
            out["parameters"] = sorted(out["parameters"], key=lambda p: (p["in"], p["name"]))
        return out

    doc = walk(spec.root, spec.path)
    return {"servers": doc["servers"], "security": doc["security"], "paths": doc["paths"],
            "securitySchemes": doc["components"]["securitySchemes"]}


def test_the_output_is_the_same_api_as_the_hand_written_sample(onto, api):
    """Response limits and the values of a filter are not compared by check_conformance.py; this compares them."""
    assert generate(onto, api)[0] == 0
    got, want = wire(api / "orders.openapi.yaml"), wire(SAMPLE)
    assert sorted(got["paths"]) == sorted(want["paths"])
    for path, item in want["paths"].items():
        for key, value in item.items():
            assert got["paths"][path].get(key) == value, f"{key.upper()} {path}"
        assert sorted(got["paths"][path]) == sorted(item), path
    assert got == want


# ---------- same input, same output ----------

def test_two_runs_give_the_same_bytes_whatever_the_hash_seed(onto, api, tmp_path):
    out = {}
    for seed in ("1", "2", "3"):
        d = tmp_path / f"api-{seed}"
        shutil.copytree(api, d)
        code, text = run(onto, "--out", d, env={"PYTHONHASHSEED": seed})
        assert code == 0, text
        out[seed] = (d / "orders.openapi.yaml").read_bytes()
    assert out["1"] == out["2"] == out["3"]


def test_the_committed_output_is_what_the_generator_gives():
    """A hand edit of generator/examples/, or a generator change without regenerating, fails here and so in CI."""
    code, out = run(ORDERS, "--out", GOLDEN.parent, "--common", ROOT / "schemas" / "v1" / "common.yaml", "--check")
    assert code == 0, out


# ---------- --check ----------

def test_check_passes_right_after_generating_and_writes_nothing(onto, api):
    assert generate(onto, api)[0] == 0
    before = {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in api.iterdir()}
    assert generate(onto, api, "--check")[0] == 0
    assert before == {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in api.iterdir()}


def test_check_fails_on_a_hand_edit_and_leaves_it_alone(onto, api):
    assert generate(onto, api)[0] == 0
    f = api / "orders.openapi.yaml"
    edited = f.read_text().replace("maxLength: 500", "maxLength: 5000", 1)
    assert edited != f.read_text()
    f.write_text(edited)
    code, out = generate(onto, api, "--check")
    assert code == 1 and "orders.openapi.yaml" in out and "differs" in out
    assert f.read_text() == edited


def test_check_fails_when_the_header_was_deleted_too(onto, api):
    assert generate(onto, api)[0] == 0
    f = api / "orders.openapi.yaml"
    f.write_text("".join(line for line in f.read_text().splitlines(True) if not line.startswith("#")))
    code, out = generate(onto, api, "--check")
    assert code == 1 and "orders.openapi.yaml" in out


def test_check_fails_when_the_ontology_moved_on(onto, api):
    assert generate(onto, api)[0] == 0
    change(onto, lambda d: d["entities"]["Order"]["fields"]["note"].update(max_length=900))
    code, out = generate(onto, api, "--check")
    assert code == 1 and "differs" in out


def test_check_fails_when_the_file_is_missing(onto, api):
    code, out = generate(onto, api, "--check")
    assert code == 1 and "missing" in out


def test_check_fails_on_a_generated_file_no_module_gives_any_more(onto, api):
    assert generate(onto, api)[0] == 0
    change(onto, lambda d: d["module"].update(name="purchases"))
    assert generate(onto, api)[0] == 0
    code, out = generate(onto, api, "--check")
    assert code == 1 and "orders.openapi.yaml" in out and "no module" in out


def test_json_output_names_each_problem(onto, api):
    code, out = generate(onto, api, "--check", "--format", "json")
    assert code == 1
    data = json.loads(out)
    assert [(p["kind"], Path(p["path"]).name) for p in data["problems"]] == [("missing", "orders.openapi.yaml")]


# ---------- it refuses rather than guesses ----------

def test_an_invalid_ontology_writes_nothing(onto, api):
    change(onto, lambda d: d["actions"]["ORD-ACT-001"].pop("auth"))
    code, out = generate(onto, api)
    assert code == 2 and "ONT-008" in out
    assert not (api / "orders.openapi.yaml").exists()


def test_what_is_not_supported_yet_writes_nothing(onto, api):
    change(onto, lambda d: d["actions"]["ORD-ACT-001"]["filters"].append({"search": ["order_number"]}))
    code, out = generate(onto, api)
    assert code == 2 and "not supported yet" in out
    assert not (api / "orders.openapi.yaml").exists()


def test_nullable_money_writes_nothing(onto, api):
    """There is no way to write it that tier 1 accepts: DAT-005 does not look through anyOf."""
    change(onto, lambda d: d["entities"]["Order"]["fields"]["total_amount"].update(nullable=True))
    code, out = generate(onto, api)
    assert code == 2 and "not supported yet" in out and "money" in out
    assert not (api / "orders.openapi.yaml").exists()


def test_a_hand_written_spec_is_never_overwritten(onto, api):
    f = api / "orders.openapi.yaml"
    f.write_text("openapi: 3.1.0\n# mine\n")
    code, out = generate(onto, api)
    assert code == 2 and "not generated" in out
    assert f.read_text() == "openapi: 3.1.0\n# mine\n"


def test_no_module_is_not_a_success(tmp_path, api):
    empty = tmp_path / "empty"
    empty.mkdir()
    code, out = run(empty, "--out", api)
    assert code == 2


# ---------- the service's error catalog (ONT-006) ----------

HAND_WRITTEN = """# This service's business error codes.
codes:
  # payments came first
  PAYMENT_DECLINED: { http: 409, meaning: "The bank said no" }

# a comment below the codes
"""


def with_catalog(tmp_path, text):
    f = tmp_path / "errors" / "catalog.yaml"
    f.parent.mkdir()
    f.write_text(text, encoding="utf-8")
    return f


def module_codes():
    return yaml.safe_load(ORDERS.read_text(encoding="utf-8"))["errors"]


@pytest.mark.parametrize("before", ["codes: {}\n", "# empty\ncodes: {}   # none yet\n", "codes:\n"])
def test_module_codes_are_written_into_an_empty_catalog(onto, api, tmp_path, before):
    f = with_catalog(tmp_path, before)
    code, out = generate(onto, api, "--catalog", f)
    assert code == 0, out
    assert yaml.safe_load(f.read_text())["codes"] == module_codes()


def test_module_codes_are_added_and_the_rest_of_the_catalog_is_untouched(onto, api, tmp_path):
    f = with_catalog(tmp_path, HAND_WRITTEN)
    assert generate(onto, api, "--catalog", f)[0] == 0
    codes = yaml.safe_load(f.read_text())["codes"]
    assert codes == {"PAYMENT_DECLINED": {"http": 409, "meaning": "The bank said no"}, **module_codes()}
    after = f.read_text()
    for line in HAND_WRITTEN.splitlines():
        assert line in after
    assert generate(onto, api, "--catalog", f)[0] == 0 and f.read_text() == after


def test_a_code_that_is_there_keeps_its_wording(onto, api, tmp_path):
    name, entry = next(iter(module_codes().items()))
    f = with_catalog(tmp_path, f'codes:\n  {name}: {{ http: {entry["http"]}, meaning: "our own words" }}\n')
    assert generate(onto, api, "--catalog", f)[0] == 0
    assert yaml.safe_load(f.read_text())["codes"][name]["meaning"] == "our own words"


def test_a_code_with_another_status_is_never_changed(onto, api, tmp_path):
    """ERR-003: a released code keeps its status."""
    name = next(iter(module_codes()))
    text = f'codes:\n  {name}: {{ http: 422, meaning: "released long ago" }}\n'
    f = with_catalog(tmp_path, text)
    code, out = generate(onto, api, "--catalog", f)
    assert code == 2 and name in out and "422" in out
    assert f.read_text() == text and not (api / "orders.openapi.yaml").exists()
    code, out = generate(onto, api, "--catalog", f, "--check")
    assert code == 2 and name in out


def test_check_fails_on_a_code_that_is_not_in_the_catalog(onto, api, tmp_path):
    f = with_catalog(tmp_path, "codes: {}\n")
    assert generate(onto, api)[0] == 0
    code, out = generate(onto, api, "--catalog", f, "--check", "--format", "json")
    problems = json.loads(out)["problems"]
    assert code == 1 and [p["kind"] for p in problems] == ["catalog"]
    assert all(name in problems[0]["message"] for name in module_codes())
    assert f.read_text() == "codes: {}\n"


def test_a_catalog_that_cannot_be_extended_safely_writes_nothing(onto, api, tmp_path):
    text = "codes: { PAYMENT_DECLINED: { http: 409, meaning: no } }\n"
    f = with_catalog(tmp_path, text)
    code, out = generate(onto, api, "--catalog", f)
    assert code == 2 and "by hand" in out
    assert f.read_text() == text and not (api / "orders.openapi.yaml").exists()


# ---------- found by the independent review ----------

def refused(onto, api, fn, *words):
    change(onto, fn)
    code, out = generate(onto, api)
    assert code == 2 and "Traceback" not in out, out
    for w in words:
        assert w in out, out
    assert sorted(p.name for p in api.iterdir()) == ["common.yaml"]


def test_a_generated_spec_that_is_a_symlink_is_not_up_to_date(onto, api):
    """A $ref in it would be read from wherever the link points, so the same bytes could mean another API."""
    assert generate(onto, api)[0] == 0
    f = api / "orders.openapi.yaml"
    (api / "real").mkdir()
    f.rename(api / "real" / f.name)
    f.symlink_to(Path("real") / f.name)
    code, out = generate(onto, api, "--check")
    assert code == 1 and "symbolic link" in out
    code, out = generate(onto, api)
    assert code == 2 and "symbolic link" in out and f.is_symlink()


def test_an_embedded_entity_named_like_a_request_schema(onto, api):
    def fn(d):
        d["entities"]["CreateOrderRequest"] = {"description": "clashes", "embedded": True,
                                               "fields": {"label": {"type": "string", "class": "INTERNAL"}}}
        d["entities"]["Order"]["fields"]["lines"] = {"type": "list", "of": "CreateOrderRequest", "class": "INTERNAL", "read_only": True}
        d["actions"]["ORD-ACT-003"]["output"].append("lines")
    refused(onto, api, fn, "CreateOrderRequest")


def test_a_list_that_may_be_null(onto, api):
    refused(onto, api, lambda d: d["entities"]["Order"]["fields"]["items"].update(nullable=True), "not supported yet", "items")


def test_two_operations_with_one_name(onto, api):
    def fn(d):
        a = next(a for a in d["actions"].values() if a["kind"] == "command" and "rest" in a["exposure"])
        a["name"] = "get_job"
    refused(onto, api, fn, "get_job")


def test_a_filter_named_like_a_pagination_parameter(onto, api):
    def fn(d):
        d["entities"]["Order"]["fields"]["page"] = {"type": "string", "class": "INTERNAL", "read_only": True}
        d["actions"]["ORD-ACT-001"]["filters"].append("page")
    refused(onto, api, fn, "query parameter named page")


def test_two_filters_that_give_one_parameter(onto, api):
    def fn(d):
        d["entities"]["Order"]["fields"]["created_at_from"] = {"type": "string", "class": "INTERNAL", "read_only": True}
        d["actions"]["ORD-ACT-001"]["filters"] += ["created_at_from"] + ([] if "created_at" in d["actions"]["ORD-ACT-001"]["filters"] else ["created_at"])
    refused(onto, api, fn, "query parameter named created_at_from")


def test_an_action_on_another_modules_entity(onto, api):
    other = {"ontology": 1, "layer": "module", "extends": "base",
             "module": {"code": "CMT", "name": "comments", "tenancy": "multi", "description": "Reads orders."},
             "purposes": yaml.safe_load(ORDERS.read_text())["purposes"],
             "permissions": {"comments.read": {"description": "See"}}, "errors": {}, "entities": {"Comment": {"description": "A comment", "resource": "comments", "deletion": "hard", "fields": {
                 "text": {"type": "string", "class": "INTERNAL"}}}},
             "actions": {"CMT-ACT-001": {"name": "peek_orders", "kind": "list", "entity": "Order",
                                         "access": [{"permission": "comments.read", "scope": "all"}], "output": ["id"],
                                         "exposure": ["rest"], "auth": ["cookie"], "nfr": {"critical": False},
                                         "description": "Someone else's entity."}}}
    (onto / "comments.ontology.yaml").write_text(yaml.safe_dump(other, sort_keys=False), encoding="utf-8")
    code, out = generate(onto, api)
    assert code == 2 and "Traceback" not in out and "another module" in out, out


@pytest.mark.parametrize("read_only", [False, True])
def test_an_embedded_entity_that_contains_itself(onto, api, read_only):
    def fn(d):
        d["entities"]["Node"] = {"description": "a tree", "embedded": True, "fields": {
            "children": {"type": "list", "of": "Node", "class": "INTERNAL", "max_items": 5}}}
        d["entities"]["Order"]["fields"]["tree"] = {"type": "list", "of": "Node", "class": "INTERNAL", "max_items": 5, "read_only": read_only}
        get = next(a for a in d["actions"].values() if a["kind"] == "get" and a["entity"] == "Order")
        get["output"].append("tree")
        if not read_only:
            for a in d["actions"].values():
                if a["kind"] in ("create", "replace") and a["entity"] == "Order":
                    a["input"].append("tree")
    refused(onto, api, fn, "Node")


@pytest.mark.parametrize("entry", ["{}", "null", "soon", "{ meaning: no status }"])
def test_a_code_that_is_in_the_catalog_without_a_status(onto, api, tmp_path, entry):
    name = next(iter(module_codes()))
    text = f"codes:\n  {name}: {entry}\n"
    f = with_catalog(tmp_path, text)
    code, out = generate(onto, api, "--catalog", f)
    assert code == 2 and name in out and "Traceback" not in out, out
    assert f.read_text() == text


@pytest.mark.parametrize("text", ["codes:\n  ORDER_X: [unclosed\n", "- a\n", "codes: [a]\n"])
def test_a_catalog_that_cannot_be_read(onto, api, tmp_path, text):
    f = with_catalog(tmp_path, text)
    code, out = generate(onto, api, "--catalog", f)
    assert code == 2 and "catalog.yaml" in out and "Traceback" not in out, out
    assert f.read_text() == text and not (api / "orders.openapi.yaml").exists()


@pytest.mark.skipif(hasattr(os, "geteuid") and os.geteuid() == 0, reason="root can write anything")
def test_a_read_only_catalog_leaves_nothing_half_written(onto, api, tmp_path):
    f = with_catalog(tmp_path, "codes: {}\n")
    f.chmod(0o444)
    try:
        code, out = generate(onto, api, "--catalog", f)
    finally:
        f.chmod(0o644)
    assert code == 2 and "Traceback" not in out, out
    assert f.read_text() == "codes: {}\n"
    assert sorted(p.name for p in api.iterdir()) == ["common.yaml"]


def test_out_is_a_file(onto, tmp_path):
    f = tmp_path / "outfile"
    f.write_text("x")
    code, out = run(onto, "--out", f, "--common", ROOT / "schemas" / "v1" / "common.yaml")
    assert code == 2 and "Traceback" not in out and f.read_text() == "x", out


def test_a_module_file_that_is_not_utf8(onto, api):
    (onto / ORDERS.name).write_bytes(b"ontology: 1\n# caf\xe9\n")
    code, out = generate(onto, api)
    assert code == 2 and "ONT-001" in out and "Traceback" not in out, out


def test_a_catalog_with_crlf_keeps_its_line_endings(onto, api, tmp_path):
    f = with_catalog(tmp_path, "")
    before = b'# ours\r\ncodes:\r\n  PAYMENT_DECLINED: { http: 409, meaning: "no" }\r\n'
    f.write_bytes(before)
    assert generate(onto, api, "--catalog", f)[0] == 0
    after = f.read_bytes()
    assert after.startswith(before) and after.count(b"\n") == after.count(b"\r\n") > 3


# ---------- what comes from outside the ontology ----------

def test_service_takes_every_path_and_the_cookie_name_from_the_config(onto, api, tmp_path):
    with_catalog(tmp_path, "codes: {}\n")
    version = (ROOT / "VERSION").read_text().strip()
    (tmp_path / "api-standards.config.yaml").write_text(
        f"version: 2\nstandards_version: {version}\nsession_cookie_name: acme\nontology:\n  dir: ontology\n", encoding="utf-8")
    code, out = run("--service", tmp_path)
    assert code == 0, out
    doc = yaml.safe_load((api / "orders.openapi.yaml").read_text())
    assert doc["components"]["securitySchemes"]["SessionCookie"]["name"] == "__Host-acme"
    assert yaml.safe_load((tmp_path / "errors" / "catalog.yaml").read_text())["codes"] == module_codes()
    assert run("--service", tmp_path, "--check")[0] == 0


def test_service_without_an_ontology_key_says_so(tmp_path):
    code, out = run("--service", tmp_path)
    assert code == 2 and "ontology" in out



def test_the_cookie_name_comes_from_the_service(onto, api):
    assert generate(onto, api, "--cookie-name", "acme_session")[0] == 0
    doc = yaml.safe_load((api / "orders.openapi.yaml").read_text())
    assert doc["components"]["securitySchemes"]["SessionCookie"]["name"] == "__Host-acme_session"


def test_the_path_to_common_yaml_is_relative_to_the_output(onto, tmp_path):
    out, shared = tmp_path / "api" / "generated", tmp_path / "api"
    out.mkdir(parents=True)
    shutil.copy(ROOT / "schemas" / "v1" / "common.yaml", shared / "common.yaml")
    code, text = run(onto, "--out", out, "--common", shared / "common.yaml")
    assert code == 0, text
    body = (out / "orders.openapi.yaml").read_text()
    assert "../common.yaml#/components/schemas/Id" in body and str(tmp_path) not in body


# ---------- a module that is not orders ----------

CATALOG = {
    "ontology": 1, "layer": "module", "extends": "base",
    "module": {"code": "CAT", "name": "catalog", "tenancy": "single", "description": "Products a shop sells."},
    "purposes": {},
    "permissions": {"products.read": {"description": "See products"}, "products.manage": {"description": "Change products"}},
    "errors": {"PRODUCT_IN_USE": {"http": 409, "meaning": "The product is on an open order"}},
    "entities": {
        "Product": {"description": "Something for sale", "resource": "products", "deletion": "hard", "fields": {
            "name": {"type": "string", "class": "INTERNAL", "required": True, "max_length": 120},
            "price": {"type": "money", "class": "INTERNAL", "required": True},
            "kind": {"type": "enum", "class": "INTERNAL", "values": ["GOOD", "SERVICE"], "nullable": True},
            "stock": {"type": "integer", "class": "INTERNAL", "minimum": 0},
            "active": {"type": "boolean", "class": "INTERNAL"},
            "launch_date": {"type": "date", "class": "INTERNAL", "nullable": True},
            "brand_id": {"type": "id", "class": "INTERNAL", "nullable": True},
            "reviewed_at": {"type": "timestamp", "class": "INTERNAL", "nullable": True},
            "variants": {"type": "list", "of": "Variant", "class": "INTERNAL", "max_items": 20},
        }},
        "Variant": {"description": "One variant", "embedded": True, "fields": {
            "sku": {"type": "string", "class": "INTERNAL", "required": True, "max_length": 40},
            "label": {"type": "string", "class": "INTERNAL", "nullable": True, "max_length": 80},
        }},
    },
    "actions": {
        "CAT-ACT-001": {"name": "list_products", "kind": "list", "entity": "Product",
                        "access": [{"permission": "products.read", "scope": "all"}],
                        "output": ["id", "name", "price", "kind", "active"], "filters": ["kind", "name", "updated_at"],
                        "sort": ["name"], "exposure": ["rest"], "auth": ["cookie"], "nfr": {"critical": False},
                        "description": "List products."},
        "CAT-ACT-002": {"name": "get_product", "kind": "get", "entity": "Product",
                        "access": [{"permission": "products.read", "scope": "all"}],
                        "output": ["id", "name", "price", "kind", "stock", "active", "launch_date", "brand_id", "reviewed_at", "variants", "created_at"],
                        "exposure": ["rest"], "auth": ["cookie"], "nfr": {"critical": False}, "description": "Get a product."},
        "CAT-ACT-003": {"name": "create_product", "kind": "create", "entity": "Product",
                        "access": [{"permission": "products.manage", "scope": "all"}],
                        "input": ["name", "price", "kind", "stock", "active", "launch_date", "brand_id", "reviewed_at", "variants"],
                        "output": ["id", "name", "price"], "exposure": ["rest"], "auth": ["cookie"],
                        "nfr": {"critical": False, "rate_per_minute": 10}, "description": "Add a product."},
        "CAT-ACT-004": {"name": "delete_product", "kind": "delete", "entity": "Product",
                        "access": [{"permission": "products.manage", "scope": "all"}], "errors": ["PRODUCT_IN_USE"],
                        "exposure": ["rest"], "auth": ["cookie"], "nfr": {"critical": False}, "description": "Remove a product."},
        "CAT-ACT-005": {"name": "archive_product", "kind": "command", "verb": "archive", "entity": "Product",
                        "access": [{"permission": "products.manage", "scope": "all"}], "input": [],
                        "output": ["id", "active"], "exposure": ["rest"], "auth": ["cookie"], "nfr": {"critical": True},
                        "description": "Take a product off sale."},
        "CAT-ACT-006": {"name": "count_products", "kind": "get", "entity": "Product",
                        "access": [{"permission": "products.read", "scope": "all"}], "output": ["id"],
                        "exposure": ["mcp"], "auth": ["bearer"], "nfr": {"critical": False}, "description": "Only on MCP."},
    },
}


def test_another_module_passes_both_judges(tmp_path, api):
    """Single tenant, no version, hard delete, cookie only, a different output per action, an action only on MCP."""
    module = tmp_path / "catalog.ontology.yaml"
    module.write_text(yaml.safe_dump(CATALOG, sort_keys=False), encoding="utf-8")
    code, out = run(module, "--out", api)
    assert code == 0, out
    spec = api / "catalog.openapi.yaml"
    assert cc.run(module, spec) == ([], 0)
    assert "count_products" not in spec.read_text()
    res = tier1(spec)
    assert res["exit_code"] == 0 and res["findings"] == [], json.dumps(res["findings"], indent=2)
