"""Tests for the OpenAPI 3.1 preflight check and stage base.coverage of scripts/check.py."""
import json
import sys
from pathlib import Path

import pytest

import check
import project_config
import sync_copies

ROOT = Path(__file__).resolve().parent.parent
SPEC = """openapi: 3.1.0
servers:
  - url: https://api.example.com/api/v1
paths:
  /orders:
    get: {}
    post: {}
  /orders/{order_id}:
    get: {}
"""


def ctx_for(tmp_path, spec_text=SPEC, routes=None, infra=()):
    (tmp_path / "api").mkdir(exist_ok=True)
    spec = tmp_path / "api" / "openapi.yaml"
    spec.write_text(spec_text)
    cfg = project_config.load_full(tmp_path / "absent.yaml")[0]
    if routes is not None:
        (tmp_path / "routes.json").write_text(json.dumps(routes))
        cfg["service"]["routes_command"] = f"{sys.executable} -c \"import sys;print(open('routes.json').read())\""
    cfg["service"]["infra_routes"] = list(infra)
    ctx = check.Ctx(tmp_path, cfg, [{"name": "api", "path": spec, "rel": "api/openapi.yaml"}], tmp_path)
    return ctx


def test_norm_route_accepts_both_placeholder_styles():
    assert check.norm_route("/api/v1/orders/:id/") == check.norm_route("/api/v1/orders/{order_id}") == "/api/v1/orders/{}"
    assert check.server_prefix({"servers": [{"url": "https://x.io/api/v1/"}]}) == "/api/v1"
    assert check.server_prefix({"servers": [{"url": "/v1"}]}) == "/v1"


def test_preflight_reports_openapi_3_0_but_keeps_the_spec(tmp_path):
    ctx = ctx_for(tmp_path, SPEC.replace("3.1.0", "3.0.3"))
    out = check.stage_preflight(ctx)
    assert [f["tool_id"] for f in out] == ["spec-not-3.1"] and out[0]["rule"] == "GEN-001"
    assert ctx.specs_ok, "a 3.0 spec is still checked by the other stages"


def test_preflight_accepts_3_1(tmp_path):
    ctx = ctx_for(tmp_path)
    assert check.stage_preflight(ctx) == []


def test_coverage_both_ways(tmp_path):
    routes = [{"method": "GET", "path": "/api/v1/orders", "location": "r.go:1"},
              {"method": "GET", "path": "/api/v1/orders/:id"},
              {"method": "DELETE", "path": "/api/v1/orders/:id", "location": "r.go:3"},
              {"method": "GET", "path": "/healthz"},
              {"method": "OPTIONS", "path": "/api/v1/orders"}]
    ctx = ctx_for(tmp_path, routes=routes, infra=["/healthz"])
    check.stage_preflight(ctx)
    out = check.stage_coverage(ctx)
    by_id = {f["tool_id"]: f for f in out}
    assert sorted(f["tool_id"] for f in out) == ["route-not-in-spec", "spec-not-served"]
    assert by_id["route-not-in-spec"]["target"] == "route:DELETE /api/v1/orders/:id"
    assert by_id["spec-not-served"]["target"] == "api:paths./orders.post"
    assert all(f["rule"] == "GEN-001" for f in out)


@pytest.mark.parametrize("listed", [["GET", "HEAD", "OPTIONS"], ["GET"]], ids=["listed", "not-listed"])
def test_coverage_does_not_compare_head_and_options(tmp_path, listed):
    """Listed by routes_command or not (frameworks add them, the FastAPI and Flask recipes leave them out), they are
    not reported as unserved. A spec that declares them already fails MTH-001."""
    spec = "openapi: 3.1.0\npaths:\n  /v1/files:\n    get: {}\n    head: {}\n    options: {}\n"
    ctx = ctx_for(tmp_path, spec, routes=[{"method": m, "path": "/v1/files"} for m in listed])
    check.stage_preflight(ctx)
    assert check.stage_coverage(ctx) == []


BY_REF = "openapi: 3.1.0\npaths:\n  /v1/files:\n    $ref: "
ITEM = "get: {}\npost: {}\n"


@pytest.mark.parametrize("ref, files", [
    ("'#/components/pathItems/Files'\ncomponents:\n  pathItems:\n    Files:\n      get: {}\n      post: {}\n", {}),
    ("./paths/files.yaml\n", {"paths/files.yaml": ITEM}),
    # a chain: the second $ref is relative to the file it is written in
    ("'./paths/index.yaml#/files'\n",
     {"paths/index.yaml": "files:\n  $ref: ./files.yaml\n", "paths/files.yaml": ITEM}),
], ids=["components", "other-file", "chain"])
def test_coverage_follows_a_path_item_given_by_ref(tmp_path, ref, files):
    for name, text in files.items():
        (tmp_path / "api" / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / "api" / name).write_text(text)
    ctx = ctx_for(tmp_path, BY_REF + ref, routes=[{"method": "GET", "path": "/v1/files"}])
    assert check.stage_preflight(ctx) == []
    out = check.stage_coverage(ctx)
    assert [(f["tool_id"], f["target"]) for f in out] == [("spec-not-served", "api:paths./v1/files.post")]


@pytest.mark.parametrize("ref", ["./absent.yaml", "'#/components/pathItems/Absent'", "'#/paths/~1v1~1files'"],
                         ids=["no-file", "no-target", "itself"])
def test_a_path_item_ref_that_cannot_be_followed_has_no_operation(tmp_path, ref):
    """No crash and no hang: base.spec reports the broken $ref."""
    ctx = ctx_for(tmp_path, BY_REF + ref + "\n")
    assert [f["tool_id"] for f in check.stage_preflight(ctx)] == ["spec-no-operations"]
    assert check.spec_operations(ctx.specs_ok) == {}


def test_coverage_bad_command_output_is_an_engine_failure(tmp_path):
    ctx = ctx_for(tmp_path, routes=[])
    check.stage_preflight(ctx)
    out = check.stage_coverage(ctx)
    assert [f["rule"] for f in out] == ["ENG-001"]


def test_infra_routes_with_method_and_glob():
    assert check.is_infra("GET", "/metrics", ["GET /metrics"])
    assert not check.is_infra("POST", "/metrics", ["GET /metrics"])
    assert check.is_infra("GET", "/docs/a/b", ["/docs/*"])


def test_codeowners_without_src_leaves_out_the_src_areas(tmp_path):
    target = tmp_path / ".github" / "CODEOWNERS"
    src = ROOT / "docs" / "CODEOWNERS.example"
    assert sync_copies.protected_paths("g", src, target, "acme/api-standards", "v1", True, root=tmp_path)
    text = target.read_text()
    assert "/src/" not in text.replace("no src/", "") and "this repo has no src/" in text
    assert sync_copies.protected_paths("g", src, target, "acme/api-standards", "v1", False, root=tmp_path) == []
    (tmp_path / "src").mkdir()
    missing = sync_copies.protected_paths("g", src, target, "acme/api-standards", "v1", False, root=tmp_path)
    assert missing and "/src/auth/" in missing[0]
