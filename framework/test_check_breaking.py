"""Tests for check_breaking.py (API-11): each spec against the same spec at the merge base, with the pinned oasdiff.

Run: python3 -m pytest framework/

The tests run the real oasdiff of tools.lock (installed on demand by scripts/toolchain.py): what counts as breaking is
oasdiff's call, and a fake would only test our own guess. A machine that cannot install it fails these tests, it does
not skip them.
"""
import copy
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SCRIPT = HERE / "check_breaking.py"
sys.path.insert(0, str(ROOT / "scripts"))
import toolchain  # noqa: E402

TODAY = "2026-12-18"


@pytest.fixture(scope="session")
def oasdiff():
    try:
        return toolchain.ensure_oasdiff()
    except toolchain.ToolchainError as e:
        pytest.fail(f"the pinned oasdiff is not available: {e}")


def order_schema(*, note=True, priority=False):
    props = {"id": {"type": "string"}, "number": {"type": "string"}}
    required = ["id", "number"]
    if note:
        props["note"] = {"type": ["string", "null"]}
        required.append("note")
    if priority:
        props["priority"] = {"type": ["string", "null"]}
    return {"type": "object", "required": ["data"], "properties": {"data": {
        "type": "object", "required": required, "properties": props}}}


def get_orders(**kw):
    return {"get": {"operationId": "get_order", "responses": {"200": {"description": "OK", "content": {
        "application/json": {"schema": order_schema(**kw)}}}}}}


def spec(paths, servers=None):
    doc = {"openapi": "3.1.0", "info": {"title": "T", "version": "1.0.0"}, "paths": paths}
    if servers is not None:
        doc["servers"] = [{"url": u} for u in servers]
    return doc


BASE = spec({"/v1/orders": get_orders()})


def tree(root: Path, docs: dict) -> Path:
    for rel, doc in docs.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(yaml.safe_dump(doc, sort_keys=False), encoding="utf-8")
    return root


def run_check(oasdiff, tmp_path, base_docs, head_docs, *extra, specs=("api=api/openapi.yaml",), base_specs=(), today=TODAY):
    base_root = tree(tmp_path / "base", base_docs)
    root = tree(tmp_path / "head", head_docs)
    cmd = [sys.executable, "-B", str(SCRIPT), "--root", str(root), "--base-root", str(base_root), "--oasdiff", str(oasdiff),
           "--today", today, "--format", "json"]
    for s in specs:
        cmd += ["--spec", s]
    for b in base_specs:
        cmd += ["--base-spec", b]
    p = subprocess.run(cmd + list(extra), capture_output=True, text=True, env={**os.environ})
    return p.returncode, json.loads(p.stdout), p.stdout


def approvals_file(tmp_path, entries):
    rel = "standards/breaking-changes.yaml"
    path = tmp_path / "head" / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump({"approvals": entries}, sort_keys=False), encoding="utf-8")
    return rel


def approval(**over):
    entry = {"id": "BC-001", "operation": "GET /v1/orders", "change": "response-required-property-removed",
             "reason": "the clients agreed", "approved_by": "@owner", "created": "2026-12-17", "expires": "2026-12-30"}
    return {**entry, **over}


# ---------- the five checks of the spec ----------

def test_a_removed_required_response_field_is_one_api_11_finding_and_major(oasdiff, tmp_path):
    head = spec({"/v1/orders": get_orders(note=False)})
    code, res, _ = run_check(oasdiff, tmp_path, {"api/openapi.yaml": BASE}, {"api/openapi.yaml": head})
    assert code == 1 and res["classification"] == "major"
    assert len(res["findings"]) == 1
    f = res["findings"][0]
    assert (f["rule"], f["tool"], f["tool_id"], f["spec"]) == ("API-11", "oasdiff", "response-required-property-removed", "api")
    assert f["target"] == "api:paths./v1/orders.get" and f["location"] == "api/openapi.yaml"
    assert "GET /v1/orders" in f["message"] and "data/note" in f["message"]


def test_a_new_major_version_next_to_the_old_one_is_no_finding_and_major(oasdiff, tmp_path):
    head = spec({"/v1/orders": get_orders(), "/v2/orders": get_orders(note=False)})
    code, res, _ = run_check(oasdiff, tmp_path, {"api/openapi.yaml": BASE}, {"api/openapi.yaml": head})
    assert (code, res["findings"], res["classification"]) == (0, [], "major")
    assert res["specs"][0]["new_versions"] == ["v2"]


def test_replacing_v1_by_v2_is_a_finding_for_every_operation_v1_had(oasdiff, tmp_path):
    # the clients of /v1 still call it: a /v2 that takes its place does not make the removal safe
    head = spec({"/v2/orders": get_orders(note=False)})
    code, res, _ = run_check(oasdiff, tmp_path, {"api/openapi.yaml": BASE}, {"api/openapi.yaml": head})
    assert code == 1 and res["classification"] == "major"
    assert [f["tool_id"] for f in res["findings"]] == ["api-path-removed-without-deprecation"]
    assert "GET /v1/orders" in res["findings"][0]["message"]


def test_adding_an_optional_field_or_an_operation_is_minor_and_no_finding(oasdiff, tmp_path):
    for head in (spec({"/v1/orders": get_orders(priority=True)}),
                 spec({"/v1/orders": get_orders(), "/v1/reports": get_orders()})):
        code, res, _ = run_check(oasdiff, tmp_path / str(len(head["paths"])), {"api/openapi.yaml": BASE}, {"api/openapi.yaml": head})
        assert (code, res["findings"], res["classification"]) == (0, [], "minor")


def test_a_change_that_is_neither_added_nor_breaking_is_patch(oasdiff, tmp_path):
    head = copy.deepcopy(BASE)
    head["paths"]["/v1/orders"]["get"]["summary"] = "Get an order"
    code, res, _ = run_check(oasdiff, tmp_path, {"api/openapi.yaml": BASE}, {"api/openapi.yaml": head})
    assert (code, res["findings"], res["classification"]) == (0, [], "patch")


def test_the_same_inputs_give_byte_identical_findings(oasdiff, tmp_path):
    head = spec({"/v1/orders": get_orders(note=False), "/v1/orders/{order_id}": get_orders(note=False)})
    base = spec({"/v1/orders": get_orders(), "/v1/orders/{order_id}": get_orders()})
    outs = []
    for n in (1, 2):
        _, res, out = run_check(oasdiff, tmp_path / str(n), {"api/openapi.yaml": base}, {"api/openapi.yaml": head})
        outs.append(out)
    assert outs[0] == outs[1] and len(json.loads(outs[0])["findings"]) == 2


# ---------- the path a client calls, not the key in the file ----------

def test_the_server_path_is_part_of_the_path_so_changing_it_cannot_hide_a_break(oasdiff, tmp_path):
    base = spec({"/orders": get_orders()}, servers=["/v1"])
    head = spec({"/orders": get_orders()}, servers=["/v2"])
    code, res, _ = run_check(oasdiff, tmp_path, {"api/openapi.yaml": base}, {"api/openapi.yaml": head})
    assert code == 1 and "GET /v1/orders" in res["findings"][0]["message"]
    # the same spec with the version in the path: identical to the head with the version in the server
    code, res, _ = run_check(oasdiff, tmp_path / "same", {"api/openapi.yaml": base}, {"api/openapi.yaml": spec({"/v1/orders": get_orders()})})
    assert (code, res["findings"]) == (0, [])


def test_servers_with_different_paths_are_a_check_that_could_not_run(oasdiff, tmp_path):
    odd = spec({"/orders": get_orders()}, servers=["/v1", "/v2"])
    code, res, _ = run_check(oasdiff, tmp_path, {"api/openapi.yaml": BASE}, {"api/openapi.yaml": odd})
    assert code == 2 and "different paths" in res["error"]


def test_refs_to_a_shared_file_are_followed_and_a_url_is_never_fetched(oasdiff, tmp_path):
    shared = {"components": {"schemas": {"Order": order_schema()["properties"]["data"]}}}
    def with_ref(ref):
        return spec({"/v1/orders": {"get": {"operationId": "g", "responses": {"200": {"description": "OK", "content": {
            "application/json": {"schema": {"type": "object", "required": ["data"], "properties": {"data": {"$ref": ref}}}}}}}}}})
    docs = {"api/openapi.yaml": with_ref("./common.yaml#/components/schemas/Order"), "api/common.yaml": shared}
    code, res, _ = run_check(oasdiff, tmp_path / "ok", docs, docs)
    assert (code, res["findings"]) == (0, [])
    # a field removed in the shared file is a breaking change of every operation that uses it
    smaller = {"components": {"schemas": {"Order": order_schema(note=False)["properties"]["data"]}}}
    code, res, _ = run_check(oasdiff, tmp_path / "shared", docs, {**docs, "api/common.yaml": smaller})
    assert code == 1 and res["findings"][0]["tool_id"] == "response-required-property-removed"
    remote = {"api/openapi.yaml": with_ref("https://example.invalid/common.yaml#/components/schemas/Order")}
    code, res, _ = run_check(oasdiff, tmp_path / "url", remote, remote)
    assert code == 2 and "could not be read" in res["error"]


# ---------- oasdiff's own exceptions do not apply: deprecating or "alpha" first must not open the door ----------

def full_orders(**op_extra):
    body = {"type": "object", "properties": {"a": {"type": "string"}, "b": {"type": "string"}}}
    return {"post": {"operationId": "c", **op_extra,
                     "parameters": [{"name": "q", "in": "query", "schema": {"type": "string"}}],
                     "requestBody": {"content": {"application/json": {"schema": body}}},
                     "responses": {"200": {"description": "OK", "content": {
                         "application/json": {"schema": order_schema()}}}}}}


def op_of(doc):
    return doc["paths"]["/v1/orders"]["post"]


def answer(doc):
    return op_of(doc)["responses"]["200"]["content"]["application/json"]["schema"]["properties"]["data"]


def request(doc):
    return op_of(doc)["requestBody"]["content"]["application/json"]["schema"]


@pytest.mark.parametrize("mark,remove,change", [
    (lambda d: op_of(d).update(deprecated=True), lambda d: d["paths"].pop("/v1/orders"), "api-path-removed-without-deprecation"),
    (lambda d: op_of(d).update({"deprecated": True, "x-sunset": "2020-01-01"}), lambda d: d["paths"].pop("/v1/orders"),
     "api-path-removed-without-deprecation"),
    (lambda d: answer(d)["properties"]["note"].update(deprecated=True),
     lambda d: (answer(d)["properties"].pop("note"), answer(d)["required"].remove("note")), "response-required-property-removed"),
    (lambda d: request(d)["properties"]["b"].update(deprecated=True), lambda d: request(d)["properties"].pop("b"),
     "request-property-removed"),
    (lambda d: op_of(d)["parameters"][0].update(deprecated=True), lambda d: op_of(d).update(parameters=[]),
     "request-parameter-removed"),
    (lambda d: op_of(d).update({"x-stability-level": "alpha"}), lambda d: d["paths"].pop("/v1/orders"),
     "api-path-removed-without-deprecation"),
    (lambda d: op_of(d).update({"x-stability-level": "draft"}), lambda d: request(d)["properties"].pop("b"),
     "request-property-removed"),
])
def test_marking_first_and_removing_later_is_still_a_breaking_change(oasdiff, tmp_path, mark, remove, change):
    live = spec({"/v1/orders": full_orders()})
    marked = copy.deepcopy(live)
    mark(marked)
    # step 1: the marker alone breaks nothing
    code, res, _ = run_check(oasdiff, tmp_path / "mark", {"api/openapi.yaml": live}, {"api/openapi.yaml": marked})
    assert (code, res["findings"]) == (0, [])
    # step 2: the removal, compared with the marked spec, is a finding
    gone = copy.deepcopy(marked)
    remove(gone)
    code, res, _ = run_check(oasdiff, tmp_path / "remove", {"api/openapi.yaml": marked}, {"api/openapi.yaml": gone})
    assert code == 1 and [f["tool_id"] for f in res["findings"]] == [change] and res["classification"] == "major"


def test_a_field_that_is_called_deprecated_is_a_field_not_a_marker(oasdiff, tmp_path):
    base = spec({"/v1/orders": full_orders()})
    answer(base)["properties"]["deprecated"] = {"type": "boolean"}
    answer(base)["required"].append("deprecated")
    code, res, _ = run_check(oasdiff, tmp_path, {"api/openapi.yaml": base}, {"api/openapi.yaml": spec({"/v1/orders": full_orders()})})
    assert code == 1 and "data/deprecated" in res["findings"][0]["message"]


# ---------- specs that are new, or gone ----------

def test_a_spec_that_did_not_exist_at_the_merge_base_has_nothing_to_compare(oasdiff, tmp_path):
    code, res, _ = run_check(oasdiff, tmp_path, {"api/other.yaml": BASE}, {"api/openapi.yaml": BASE, "api/other.yaml": BASE})
    assert (code, res["findings"], res["classification"]) == (0, [], "minor")
    assert res["specs"][0]["status"] == "new" and any("new in this change" in n for n in res["notes"])


def test_a_spec_the_head_no_longer_lists_is_a_removal(oasdiff, tmp_path):
    docs = {"api/openapi.yaml": BASE, "api/admin.yaml": spec({"/v1/admin/users": get_orders()})}
    code, res, _ = run_check(oasdiff, tmp_path, docs, {"api/openapi.yaml": BASE}, base_specs=("api/openapi.yaml", "api/admin.yaml"))
    assert code == 1 and res["findings"][0]["spec"] == "admin"
    assert "GET /v1/admin/users" in res["findings"][0]["message"]


# ---------- approvals: an owner writes them, they name one operation and one change, and they run out ----------

def test_an_approval_lets_the_one_change_it_names_through(oasdiff, tmp_path):
    head = spec({"/v1/orders": get_orders(note=False)})
    rel = approvals_file(tmp_path, [approval()])
    code, res, _ = run_check(oasdiff, tmp_path, {"api/openapi.yaml": BASE}, {"api/openapi.yaml": head}, "--approvals", rel)
    assert (code, res["findings"], res["classification"]) == (0, [], "major")
    assert res["approved"] == [{"approval": "BC-001", "spec": "api", "operation": "GET /v1/orders",
                                "change": "response-required-property-removed"}]


def test_an_approval_for_another_operation_or_change_or_an_expired_one_lets_nothing_through(oasdiff, tmp_path):
    head = spec({"/v1/orders": get_orders(note=False)})
    for n, entry in enumerate((approval(operation="GET /v1/invoices"), approval(operation="POST /v1/orders"),
                               approval(change="response-property-removed"),
                               approval(created="2026-11-20", expires="2026-12-10"))):
        rel = approvals_file(tmp_path / str(n), [entry])
        code, res, _ = run_check(oasdiff, tmp_path / str(n), {"api/openapi.yaml": BASE}, {"api/openapi.yaml": head}, "--approvals", rel)
        assert code == 1 and len(res["findings"]) == 1, entry
        assert any("matches no breaking change" in note for note in res["notes"]), entry


def test_a_glob_approval_can_retire_a_whole_version(oasdiff, tmp_path):
    base = spec({"/v1/orders": get_orders(), "/v1/invoices": get_orders()})
    head = spec({"/v2/orders": get_orders(), "/v2/invoices": get_orders()})
    rel = approvals_file(tmp_path, [approval(operation="* /v1/*", change="api-path-removed-without-deprecation")])
    code, res, _ = run_check(oasdiff, tmp_path, {"api/openapi.yaml": base}, {"api/openapi.yaml": head}, "--approvals", rel)
    assert (code, res["findings"]) == (0, []) and len(res["approved"]) == 2


@pytest.mark.parametrize("entry,why", [
    (approval(change="*"), "no wildcard"),
    (approval(expires="2027-03-01"), "within 30 days"),
    (approval(expires="2026-12-01"), "within 30 days"),
    (approval(reason=""), "missing reason"),
    (approval(approved_by=None), "missing approved_by"),
    (approval(operation="orders"), "METHOD /path"),
    (approval(operation="FETCH /v1/orders"), "METHOD /path"),
    ({**approval(), "extra": 1}, "unknown key"),
])
def test_a_malformed_approval_is_exit_2_never_approve_nothing_or_everything(oasdiff, tmp_path, entry, why):
    head = spec({"/v1/orders": get_orders(note=False)})
    rel = approvals_file(tmp_path, [entry])
    code, res, _ = run_check(oasdiff, tmp_path, {"api/openapi.yaml": BASE}, {"api/openapi.yaml": head}, "--approvals", rel)
    assert code == 2 and why in res["error"] and res["findings"] == []


def test_two_approvals_with_one_id_and_a_file_that_is_not_yaml_are_exit_2(oasdiff, tmp_path):
    head = spec({"/v1/orders": get_orders(note=False)})
    rel = approvals_file(tmp_path, [approval(), approval(operation="GET /v1/other")])
    code, res, _ = run_check(oasdiff, tmp_path, {"api/openapi.yaml": BASE}, {"api/openapi.yaml": head}, "--approvals", rel)
    assert code == 2 and "used twice" in res["error"]
    broken = tmp_path / "again" / "head" / rel
    broken.parent.mkdir(parents=True)
    broken.write_text("approvals: [unclosed")
    code, res, _ = run_check(oasdiff, tmp_path / "again", {"api/openapi.yaml": BASE}, {"api/openapi.yaml": head}, "--approvals", rel)
    assert code == 2 and "not valid YAML" in res["error"]


# ---------- the tool ----------

def test_a_broken_oasdiff_is_exit_2_never_no_findings(tmp_path):
    fake = tmp_path / "oasdiff"
    fake.write_text("#!/bin/sh\necho 'boom' >&2\nexit 100\n")
    fake.chmod(0o755)
    code, res, _ = run_check(fake, tmp_path, {"api/openapi.yaml": BASE}, {"api/openapi.yaml": BASE})
    assert code == 2 and "boom" in res["error"] and res["findings"] == []
    fake.write_text("#!/bin/sh\necho 'not json'\n")
    code, res, _ = run_check(fake, tmp_path / "x", {"api/openapi.yaml": BASE}, {"api/openapi.yaml": BASE})
    assert code == 2 and "not JSON" in res["error"]


def test_oasdiff_runs_with_its_own_home_so_a_config_of_the_machine_cannot_change_the_result(oasdiff, tmp_path):
    # a user's .oasdiff.yaml that turns every check off must not hide a break
    home = tmp_path / "home"
    home.mkdir()
    (home / ".oasdiff.yaml").write_text("severity-levels: /nonexistent\n")
    head = spec({"/v1/orders": get_orders(note=False)})
    base_root = tree(tmp_path / "base", {"api/openapi.yaml": BASE})
    root = tree(tmp_path / "head", {"api/openapi.yaml": head})
    p = subprocess.run([sys.executable, "-B", str(SCRIPT), "--root", str(root), "--base-root", str(base_root), "--oasdiff",
                        str(oasdiff), "--spec", "api=api/openapi.yaml", "--format", "json"],
                       capture_output=True, text=True, env={**os.environ, "HOME": str(home), "OASDIFF_CONFIG": str(home / ".oasdiff.yaml")})
    assert p.returncode == 1 and len(json.loads(p.stdout)["findings"]) == 1


def test_no_spec_is_a_check_that_could_not_run(oasdiff, tmp_path):
    code, res, _ = run_check(oasdiff, tmp_path, {"api/openapi.yaml": BASE}, {"api/openapi.yaml": BASE}, specs=())
    assert code == 2 and "no --spec" in res["error"]


@pytest.mark.parametrize("today, code", [("2026-12-15", 2), ("2026-12-16", 0), ("2026-12-17", 0)])
def test_an_approval_dated_at_most_one_day_ahead_is_accepted(oasdiff, tmp_path, today, code):
    head = spec({"/v1/orders": get_orders(note=False)})
    rel = approvals_file(tmp_path, [approval()])   # created 2026-12-17, expires 2026-12-30
    got, res, _ = run_check(oasdiff, tmp_path, {"api/openapi.yaml": BASE}, {"api/openapi.yaml": head},
                            "--approvals", rel, "--today", today)
    assert got == code, res
    assert code == 0 or "more than one day after today" in res["error"]
