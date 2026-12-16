"""Tests for check_conformance.py: does an OpenAPI spec say what the module's ontology says.

Run: python3 -m pytest ontology/test_check_conformance.py

The matching spec is examples/orders.openapi.yaml as it is: the sample is the orders ontology written out by hand,
and every wrong spec below is that file with one thing changed. A change to the orders ontology changes the sample.
"""
import copy
import shutil
import sys
from pathlib import Path

import pytest
import yaml

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import check_conformance as cc  # noqa: E402

ORDERS = HERE / "examples" / "orders.ontology.yaml"
SAMPLE = ROOT / "examples" / "orders.openapi.yaml"
COMMON = "../schemas/v1/common.yaml#/components"


# The failure statuses of each operation, written out by hand from the table in ontology/README.md. It is not
# computed here on purpose: a test that derived them the way the checker does would agree with any mistake in it.
FAILURES = {
    ("get", "/orders"): "400 401 403 429",
    ("post", "/orders"): "400 401 403 409 413 422 429",
    ("get", "/orders/{order_id}"): "400 401 404",
    ("patch", "/orders/{order_id}"): "400 401 403 404 412 413 422",
    ("put", "/orders/{order_id}"): "400 401 403 404 412 413 422",
    ("delete", "/orders/{order_id}"): "400 401 403 404 412",
    ("post", "/orders/{order_id}/cancel"): "400 401 403 404 409",
    ("post", "/reports/sales-export"): "400 401 403 413 422",
    ("get", "/jobs/{job_id}"): "400 401 404",
}


def matching() -> dict:
    return yaml.safe_load(SAMPLE.read_text(encoding="utf-8"))


def compare(tmp_path: Path, spec: dict, ontology: dict | None = None):
    """(problems, exit code) for the spec, written where its relative $refs resolve."""
    (tmp_path / "examples").mkdir(exist_ok=True)
    shutil.copytree(ROOT / "schemas", tmp_path / "schemas", dirs_exist_ok=True)
    spec_path = tmp_path / "examples" / "spec.openapi.yaml"
    spec_path.write_text(yaml.safe_dump(spec, sort_keys=False), encoding="utf-8")
    module = ORDERS
    if ontology is not None:
        module = tmp_path / "m.ontology.yaml"
        module.write_text(yaml.safe_dump(ontology, sort_keys=False), encoding="utf-8")
    return cc.run(module, spec_path)


def test_the_sample_spec_says_what_the_orders_ontology_says():
    assert cc.run(ORDERS, SAMPLE) == ([], 0)


@pytest.mark.parametrize("method,path", sorted(FAILURES))
def test_the_sample_declares_the_failure_statuses_of_the_table(method, path):
    responses = matching()["paths"][path][method]["responses"]
    assert {c for c in responses if not c.startswith("2")} == set(FAILURES[method, path].split())


def test_the_spec_that_fooled_tier_1_fails(tmp_path):
    """B1 in docs/roadmap.md: one endpoint and two fields left, and check.py --stage spec says PASS."""
    d = matching()
    item = d["paths"]["/orders/{order_id}"]
    d["paths"] = {"/orders/{order_id}": {"parameters": item["parameters"], "get": item["get"]}}
    order = d["components"]["schemas"]["Order"]
    order["properties"] = {k: order["properties"][k] for k in ("id", "version")}
    order["required"] = ["id", "version"]
    problems, code = compare(tmp_path, d)
    text = "\n".join(problems)
    assert code == 1
    for missing in ("GET /orders:", "POST /orders:", "PATCH /orders/{order_id}:", "PUT /orders/{order_id}:",
                    "DELETE /orders/{order_id}:", "POST /orders/{order_id}/cancel:"):
        assert missing in text, f"{missing} was not reported:\n{text}"
    assert "total_amount" in text and "status" in text


def op(d, method, path):
    return d["paths"][path][method]


def schema(d, name):
    return d["components"]["schemas"][name]


ITEM = "/orders/{order_id}"
CANCEL = "/orders/{order_id}/cancel"


def drop_param(d, method, path, ending):
    o = op(d, method, path)
    o["parameters"] = [p for p in o["parameters"] if not (p.get("$ref", "").endswith(ending) or p.get("name") == ending)]


def drop_field(d, name, field):
    s = schema(d, name)
    del s["properties"][field]
    if field in s.get("required", []):
        s["required"].remove(field)


# One wrong thing each: (what is done to the matching spec, words the report must contain)
WRONG = {
    # operations
    "operation missing": (lambda d: d["paths"][ITEM].pop("delete"), ["DELETE /orders/{order_id}", "missing"]),
    "operation invented": (lambda d: d["paths"][CANCEL].update(get=copy.deepcopy(op(d, "get", ITEM))),
                           ["GET /orders/{order_id}/cancel", "no REST action"]),
    "wrong operationId": (lambda d: op(d, "get", ITEM).update(operationId="fetch"), ["operationId", "get_order"]),
    "wrong success status": (lambda d: op(d, "post", "/orders")["responses"].update(
        {"200": op(d, "post", "/orders")["responses"].pop("201")}), ["201"]),
    "a second success status": (lambda d: op(d, "get", ITEM)["responses"].update(
        {"206": copy.deepcopy(op(d, "get", ITEM)["responses"]["200"])}), ["206"]),
    # responses
    "output field missing": (lambda d: drop_field(d, "Order", "total_amount"), ["total_amount", "missing"]),
    "field not in output": (lambda d: schema(d, "Order")["properties"].update(card_number={"type": "string"}),
                            ["card_number", "not in the ontology"]),
    "internal field exposed": (lambda d: schema(d, "Order")["properties"].update(tenant_id={"type": "string"}),
                               ["tenant_id"]),
    "output field optional": (lambda d: schema(d, "Order")["required"].remove("note"), ["note", "required"]),
    "open response object": (lambda d: schema(d, "Order").update(additionalProperties=True), ["additionalProperties"]),
    "embedded field missing": (lambda d: drop_field(d, "OrderItem", "unit_price"), ["items[].unit_price"]),
    "wrong scalar type": (lambda d: schema(d, "Order")["properties"].update(order_number={"type": "integer"}),
                          ["order_number", "string"]),
    "wrong shared schema": (lambda d: schema(d, "Order")["properties"].update(total_amount={"type": "integer"}),
                            ["total_amount", "Money"]),
    "not nullable": (lambda d: schema(d, "Order")["properties"].update(note={"type": "string"}), ["note", "null"]),
    "wrongly nullable": (lambda d: schema(d, "Order")["properties"].update(order_number={"type": ["string", "null"]}),
                         ["order_number", "null"]),
    "enum value missing": (lambda d: schema(d, "OrderStatus")["enum"].remove("PAID"), ["status", "PAID"]),
    "list not paginated": (lambda d: drop_field(d, "OrderListResponse", "pagination"), ["pagination"]),
    "list of one": (lambda d: schema(d, "OrderListResponse")["properties"].update(
        data={"$ref": "#/components/schemas/Order"}), ["GET /orders", "array"]),
    "extra top-level key": (lambda d: schema(d, "OrderResponse")["properties"].update(debug={"type": "string"}),
                            ["debug"]),
    "body on a 204": (lambda d: op(d, "delete", ITEM)["responses"].update(
        {"204": copy.deepcopy(op(d, "get", ITEM)["responses"]["200"])}), ["DELETE", "no body"]),
    "no body on a 200": (lambda d: op(d, "get", ITEM)["responses"]["200"].pop("content"), ["GET", "application/json"]),
    # requests
    "input field missing": (lambda d: drop_field(d, "CreateOrderRequest", "note"), ["POST /orders", "note", "missing"]),
    "input field invented": (lambda d: schema(d, "UpdateOrderRequest")["properties"].update(status={"type": "string"}),
                             ["PATCH", "status", "not in the ontology"]),
    "read-only embedded field accepted": (
        lambda d: schema(d, "CreateOrderRequest")["properties"]["items"]["items"]["properties"].update(
            unit_price={"$ref": f"{COMMON}/schemas/Money"}), ["items[].unit_price", "not in the ontology"]),
    "max_length dropped": (lambda d: schema(d, "UpdateOrderRequest")["properties"]["note"].pop("maxLength"),
                           ["note", "maxLength"]),
    "maximum changed": (lambda d: schema(d, "CreateOrderRequest")["properties"]["items"]["items"]["properties"]
                        ["quantity"].update(maximum=5), ["quantity", "maximum"]),
    "min_items dropped": (lambda d: schema(d, "CreateOrderRequest")["properties"]["items"].pop("minItems"),
                          ["items", "minItems"]),
    "limit nobody asked for": (lambda d: schema(d, "UpdateOrderRequest")["properties"]["note"].update(pattern="^a$"),
                               ["note", "pattern"]),
    "replace field optional": (lambda d: schema(d, "ReplaceOrderRequest")["required"].remove("note"),
                               ["PUT", "note", "required"]),
    "body on a command without input": (lambda d: op(d, "post", CANCEL).update(
        requestBody=copy.deepcopy(op(d, "patch", ITEM)["requestBody"])), ["cancel", "no request body"]),
    "request body missing": (lambda d: op(d, "patch", ITEM).pop("requestBody"), ["PATCH", "request body"]),
    # parameters
    "filter missing": (lambda d: drop_param(d, "get", "/orders", "status"), ["'status'", "missing"]),
    "range end missing": (lambda d: drop_param(d, "get", "/orders", "created_at_to"), ["'created_at_to'"]),
    "page missing": (lambda d: drop_param(d, "get", "/orders", "/Page"), ["'page'"]),
    "filter invented": (lambda d: op(d, "get", "/orders")["parameters"].append(
        {"name": "note", "in": "query", "schema": {"type": "string"}}), ["'note'"]),
    "sort too wide": (lambda d: [p for p in op(d, "get", "/orders")["parameters"] if p.get("name") == "sort"][0]
                      ["schema"].update(pattern="^.*$"), ["sort"]),
    "sort too narrow": (lambda d: [p for p in op(d, "get", "/orders")["parameters"] if p.get("name") == "sort"][0]
                        ["schema"].update(pattern="^-?created_at$"), ["sort", "order_number"]),
    "If-Match missing": (lambda d: drop_param(d, "patch", ITEM, "/IfMatch"), ["PATCH", "If-Match"]),
    "Idempotency-Key missing": (lambda d: drop_param(d, "post", CANCEL, "/IdempotencyKey"), ["cancel", "Idempotency-Key"]),
    "Idempotency-Key on a non-critical write": (lambda d: op(d, "patch", ITEM)["parameters"].append(
        {"$ref": f"{COMMON}/parameters/IdempotencyKey"}), ["PATCH", "Idempotency-Key"]),
    "critical flag missing": (lambda d: op(d, "post", "/orders").pop("x-critical-write"), ["x-critical-write"]),
    "path parameter renamed": (lambda d: d["paths"].update({"/orders/{id}": d["paths"].pop(ITEM)}),
                               ["/orders/{order_id}", "missing"]),
    # auth
    "bearer dropped": (lambda d: op(d, "get", ITEM).update(security=[{"SessionCookie": []}]), ["security", "bearer"]),
    "made public": (lambda d: op(d, "post", CANCEL).update(security=[]), ["cancel", "security"]),
    "both at once": (lambda d: op(d, "get", ITEM).update(security=[{"SessionCookie": [], "BearerToken": []}]),
                     ["security"]),
    "marked x-public": (lambda d: op(d, "get", ITEM).update({"x-public": True}), ["x-public"]),
    "scheme is something else": (lambda d: d["components"]["securitySchemes"]["BearerToken"].update(scheme="basic"),
                                 ["security"]),
    # errors
    "error code missing": (lambda d: op(d, "post", CANCEL)["responses"]["409"].pop("x-error-codes"),
                           ["ORDER_ALREADY_SHIPPED"]),
    "error code under the wrong status": (lambda d: op(d, "post", CANCEL)["responses"].update(
        {"422": op(d, "post", CANCEL)["responses"].pop("409")}), ["ORDER_ALREADY_SHIPPED", "409"]),
    "error code invented": (lambda d: op(d, "get", ITEM)["responses"]["404"].update({"x-error-codes": ["ORDER_LOST"]}),
                            ["ORDER_LOST"]),
    # what cannot be read is reported
    "broken $ref": (lambda d: schema(d, "OrderResponse")["properties"].update(data={"$ref": "#/components/schemas/Nope"}),
                    ["Nope"]),
    "keyword it cannot compare": (lambda d: schema(d, "Order")["properties"].update(
        note={"not": {"type": "integer"}}), ["note", "not"]),
}


def param(d, method, path, name):
    """The operation's parameter of that name, inlined so a test can change it."""
    common = yaml.safe_load((ROOT / "schemas" / "v1" / "common.yaml").read_text(encoding="utf-8"))
    params = op(d, method, path)["parameters"]
    for i, p in enumerate(params):
        real = common["components"]["parameters"][p["$ref"].rsplit("/", 1)[-1]] if "$ref" in p else p
        if real["name"] == name:
            params[i] = copy.deepcopy(real)
            return params[i]
    raise KeyError(name)


def sort_pattern(pattern):
    return lambda d: param(d, "get", "/orders", "sort")["schema"].update(pattern=pattern)


def set_prop(name, field, value):
    return lambda d: schema(d, name)["properties"].update({field: value})


def rogue(path, method):
    """An operation nobody asked for, declared before the real paths."""
    def change(d):
        extra = {path: {method: {"operationId": "purge", "security": [], "responses": {"204": {"description": "x"}}}}}
        d["paths"] = {**extra, **d["paths"]}
    return change


STATUS = "#/components/schemas/OrderStatus"
# Found by the independent review of the first version: each of these was reported as a match.
WRONG.update({
    # a path that collided with a real one
    "public delete behind /v1": (rogue("/v1/orders/{order_id}", "delete"), ["DELETE /v1/orders/{order_id}", "no REST action"]),
    "operation under another version": (rogue("/v2/orders", "get"), ["/v2/orders", "no REST action"]),
    # $ref siblings and allOf
    "field added beside a $ref": (set_prop("OrderResponse", "data", {
        "$ref": "#/components/schemas/Order", "properties": {"card_number": {"type": "string"}}}), ["card_number"]),
    "enum narrowed beside a $ref": (set_prop("Order", "status", {"$ref": STATUS, "enum": ["PENDING"]}), ["status"]),
    "enum narrowed in an allOf": (set_prop("Order", "status", {"allOf": [{"enum": ["PENDING"]}, {"$ref": STATUS}]}),
                                  ["status"]),
    "two limits in an allOf": (set_prop("UpdateOrderRequest", "note", {
        "allOf": [{"type": ["string", "null"], "maxLength": 5}, {"maxLength": 500}]}), ["note", "maxLength"]),
    "shared schema contradicted": (set_prop("Order", "customer_id", {
        "allOf": [{"$ref": f"{COMMON}/schemas/Id"}, {"type": "integer"}]}), ["customer_id"]),
    # objects and envelopes
    "embedded object is a string": (lambda d: schema(d, "OrderItem").update(type="string"), ["items[]", "object"]),
    "entity is an array": (lambda d: schema(d, "Order").update(type="array"), ["object"]),
    "request is an array": (lambda d: schema(d, "UpdateOrderRequest").update(type="array"), ["PATCH", "object"]),
    "data may be null": (set_prop("OrderResponse", "data", {
        "anyOf": [{"$ref": "#/components/schemas/Order"}, {"type": "null"}]}), ["data", "null"]),
    "pagination is a string": (set_prop("OrderListResponse", "pagination", {"type": "string"}), ["pagination"]),
    "cursor pagination": (set_prop("OrderListResponse", "pagination",
                                   {"$ref": f"{COMMON}/schemas/CursorPagination"}), ["pagination"]),
    "data optional": (lambda d: schema(d, "OrderResponse").update(required=[]), ["data", "required"]),
    "oneOf in the envelope": (lambda d: schema(d, "OrderResponse").update(
        oneOf=[{"required": ["a"]}, {"required": ["b"]}]), ["oneOf"]),
    "returned field is writeOnly": (lambda d: schema(d, "Order")["properties"]["order_number"].update(writeOnly=True),
                                    ["order_number", "writeOnly"]),
    "sent field is readOnly": (lambda d: schema(d, "UpdateOrderRequest")["properties"]["note"].update(readOnly=True),
                               ["note", "readOnly"]),
    "maxProperties": (lambda d: schema(d, "UpdateOrderRequest").update(maxProperties=0), ["maxProperties"]),
    "a second media type": (lambda d: op(d, "get", ITEM)["responses"]["200"]["content"].update(
        {"text/csv": {"schema": {"type": "string"}}}), ["text/csv"]),
    "nested replace field optional": (lambda d: schema(d, "ReplaceOrderRequest")["properties"]["items"]["items"]
                                      .update(required=["product_id"]), ["PUT", "items[].quantity", "required"]),
    # parameters beyond their name
    "Idempotency-Key optional": (lambda d: param(d, "post", CANCEL, "Idempotency-Key").update(required=False),
                                 ["Idempotency-Key", "required"]),
    "If-Match optional": (lambda d: param(d, "patch", ITEM, "If-Match").pop("required"), ["If-Match", "required"]),
    "filter required": (lambda d: param(d, "get", "/orders", "status").update(required=True), ["status", "required"]),
    "enum filter is an integer": (lambda d: param(d, "get", "/orders", "status").update(schema={"type": "integer"}),
                                  ["status", "string"]),
    "range filter is a boolean": (lambda d: param(d, "get", "/orders", "created_at_from").update(
        schema={"type": "boolean"}), ["created_at_from", "Timestamp"]),
    "page_size of its own": (lambda d: param(d, "get", "/orders", "page_size")["schema"].update(maximum=5000),
                             ["page_size", "PageSize"]),
    # sort
    "sort unanchored": (sort_pattern("-?(created_at|order_number)"), ["sort"]),
    "sort open after the first term": (sort_pattern("^-?(created_at|order_number)(,.*)?$"), ["sort"]),
    "sort with a field of no entity": (sort_pattern(
        "^-?(created_at|order_number|password)(,-?(created_at|order_number|password))*$"), ["sort"]),
    "sort with a plus": (sort_pattern("^[-+]?(created_at|order_number)(,[-+]?(created_at|order_number))*$"), ["sort"]),
})


def test_a_copy_of_common_yaml_that_was_edited_is_not_the_shared_schema(tmp_path):
    d = matching()
    schema(d, "Order")["properties"]["customer_id"] = {"$ref": "other/common.yaml#/components/schemas/Id"}
    other = tmp_path / "examples" / "other"
    other.mkdir(parents=True)
    (other / "common.yaml").write_text(
        "components: {schemas: {Id: {type: object, properties: {card_number: {type: string}}}}}", encoding="utf-8")
    problems, code = compare(tmp_path, d)
    assert code == 1 and any("customer_id" in p for p in problems), problems


def test_a_shared_catalog_code_of_an_action_must_be_declared(tmp_path):
    o = yaml.safe_load(ORDERS.read_text(encoding="utf-8"))
    o["actions"]["ORD-ACT-007"]["errors"].append("IDEMPOTENCY_KEY_REUSED")
    catalog = yaml.safe_load((ROOT / "errors" / "catalog.yaml").read_text(encoding="utf-8"))
    status = str(catalog["codes"]["IDEMPOTENCY_KEY_REUSED"]["http"])
    d = matching()
    problems, code = compare(tmp_path, d, ontology=o)
    assert code == 1 and any("IDEMPOTENCY_KEY_REUSED" in p for p in problems), problems
    responses = op(d, "post", CANCEL)["responses"]
    responses.setdefault(status, {"$ref": f"{COMMON}/responses/Error"}).setdefault("x-error-codes", []).append(
        "IDEMPOTENCY_KEY_REUSED")
    assert compare(tmp_path, d, ontology=o) == ([], 0)


def test_a_nullable_enum_lists_null(tmp_path):
    o = yaml.safe_load(ORDERS.read_text(encoding="utf-8"))
    o["entities"]["Order"]["fields"]["status"]["nullable"] = True
    d = matching()
    values = schema(d, "OrderStatus")["enum"]
    d["components"]["schemas"]["OrderStatus"] = {"type": ["string", "null"], "enum": values + [None]}
    assert compare(tmp_path, d, ontology=o) == ([], 0)
    d["components"]["schemas"]["OrderStatus"] = {"type": ["string", "null"], "enum": values}
    problems, code = compare(tmp_path, d, ontology=o)
    assert code == 1 and any("status" in p and "null" in p for p in problems), problems


def test_an_id_that_may_be_null_is_written_inline(tmp_path):
    """Tier 1's DAT-006 does not look through anyOf."""
    o = yaml.safe_load(ORDERS.read_text(encoding="utf-8"))
    o["entities"]["Order"]["fields"]["customer_id"]["nullable"] = True
    del o["entities"]["Order"]["owner"]
    for a in o["actions"].values():
        for x in a["access"]:
            x["scope"] = "all"
    d = matching()
    props = schema(d, "Order")["properties"]
    props["customer_id"] = {"type": ["string", "null"]}
    assert compare(tmp_path, d, ontology=o) == ([], 0)
    props["customer_id"] = {"anyOf": [{"$ref": f"{COMMON}/schemas/Id"}, {"type": "null"}]}
    problems, code = compare(tmp_path, d, ontology=o)
    assert code == 1 and any("customer_id" in p for p in problems)


def test_json_with_a_charset_is_json(tmp_path):
    d = matching()
    content = op(d, "get", ITEM)["responses"]["200"]["content"]
    content["application/json; charset=utf-8"] = content.pop("application/json")
    assert compare(tmp_path, d) == ([], 0)


# Specs that made the first version raise. A traceback exits 1, which reads as "they differ".
UNREADABLE = {
    "empty response": lambda d: op(d, "get", ITEM)["responses"].update({"401": None}),
    "path item in a missing file": lambda d: d["paths"].update({CANCEL: {"$ref": "./paths/cancel.yaml"}}),
    "empty path item": lambda d: d["paths"].update({"/health": None}),
    "empty operation": lambda d: d["paths"]["/orders"].update(get=None),
    "empty properties": lambda d: schema(d, "UpdateOrderRequest").update(properties=None),
    "parameter without in": lambda d: op(d, "get", "/orders")["parameters"].append({"name": "x"}),
    "schema that is its own allOf": lambda d: d["components"]["schemas"].update(
        Order={"allOf": [{"$ref": "#/components/schemas/Order"}]}),
    "empty $ref": lambda d: schema(d, "OrderResponse")["properties"].update(data={"$ref": None}),
    "empty security requirement": lambda d: op(d, "get", ITEM).update(security=[None]),
}


@pytest.mark.parametrize("name", sorted(UNREADABLE))
def test_a_spec_it_cannot_read_never_raises(tmp_path, name):
    d = matching()
    UNREADABLE[name](d)
    problems, code = compare(tmp_path, d)
    assert code in (1, 2) and problems


EXPORT = "/reports/sales-export"
JOB = "/jobs/{job_id}"


def add_status(method, path, code):
    return lambda d: op(d, method, path)["responses"].update({code: {"$ref": f"{COMMON}/responses/Error"}})


def drop_status(method, path, code):
    return lambda d: op(d, method, path)["responses"].pop(code)


def export_schema(d):
    return op(d, "post", EXPORT)["requestBody"]["content"]["application/json"]["schema"]


# The decisions of 2026-12-16 (docs/roadmap.md, B2): required fields, the server URL, failure statuses, jobs.
WRONG.update({
    # required: true in the ontology, and only that, is required in a create, command or job body
    "create: required field optional": (lambda d: schema(d, "CreateOrderRequest")["required"].remove("items"),
                                        ["POST /orders", "'items'", "must be required"]),
    "create: optional field required": (lambda d: schema(d, "CreateOrderRequest")["required"].append("note"),
                                        ["POST /orders", "'note'", "must not be required"]),
    "create: nested required field optional": (lambda d: schema(d, "CreateOrderRequest")["properties"]["items"]["items"]
                                               .update(required=["product_id"]), ["items[].quantity", "must be required"]),
    "update: a field required": (lambda d: schema(d, "UpdateOrderRequest").update(required=["note"]),
                                 ["PATCH", "'note'", "must not be required"]),
    "body itself optional": (lambda d: op(d, "post", "/orders")["requestBody"].pop("required"),
                             ["POST /orders", "request body must be required"]),
    "required names no field": (lambda d: schema(d, "CreateOrderRequest")["required"].append("coupon"),
                                ["POST /orders", "coupon"]),
    # the server URL is /v1
    "absolute server URL": (lambda d: d.update(servers=[{"url": "https://api.example.internal/v1"}]), ["servers", "/v1"]),
    "no servers": (lambda d: d.pop("servers"), ["servers", "/v1"]),
    "a second server": (lambda d: d["servers"].append({"url": "/v2"}), ["servers", "/v2"]),
    "servers on an operation": (lambda d: op(d, "get", ITEM).update(servers=[{"url": "https://elsewhere.test"}]),
                                ["GET /orders/{order_id}", "servers"]),
    "servers on a path": (lambda d: d["paths"][ITEM].update(servers=[{"url": "https://elsewhere.test"}]),
                          ["/orders/{order_id}", "servers"]),
    # failure statuses
    "403 missing on a write": (drop_status("patch", ITEM, "403"), ["PATCH", "403", "not declared"]),
    "403 missing on a list": (drop_status("get", "/orders", "403"), ["GET /orders", "403"]),
    "403 on a get": (add_status("get", ITEM, "403"), ["GET /orders/{order_id}", "403", "does not give"]),
    "404 missing": (drop_status("delete", ITEM, "404"), ["DELETE", "404"]),
    "404 on a create": (add_status("post", "/orders", "404"), ["POST /orders", "404", "does not give"]),
    "400 missing with two schemes": (drop_status("get", ITEM, "400"), ["GET /orders/{order_id}", "400"]),
    "413 missing": (drop_status("put", ITEM, "413"), ["PUT", "413"]),
    "413 without a body": (add_status("delete", ITEM, "413"), ["DELETE", "413"]),
    "422 without a body": (add_status("post", CANCEL, "422"), ["cancel", "422"]),
    "409 missing on a critical write": (drop_status("post", "/orders", "409"), ["POST /orders", "409"]),
    "409 on a write that is not critical": (add_status("patch", ITEM, "409"), ["PATCH", "409"]),
    "412 missing": (drop_status("delete", ITEM, "412"), ["DELETE", "412"]),
    "429 missing": (drop_status("get", "/orders", "429"), ["GET /orders", "429"]),
    "429 without a rate limit": (add_status("patch", ITEM, "429"), ["PATCH", "429"]),
    "500 declared": (add_status("get", "/orders", "500"), ["GET /orders", "500"]),
    "a default response": (add_status("get", "/orders", "default"), ["GET /orders", "default"]),
    # jobs
    "job action missing": (lambda d: d["paths"].pop(EXPORT), ["POST /reports/sales-export", "missing"]),
    "job answers 200": (lambda d: op(d, "post", EXPORT)["responses"].update(
        {"200": op(d, "post", EXPORT)["responses"].pop("202")}), ["sales-export", "202"]),
    "job returns something else": (lambda d: op(d, "post", EXPORT)["responses"].update(
        {"202": copy.deepcopy(op(d, "get", ITEM)["responses"]["200"])}), ["sales-export", "JobResponse"]),
    "job input missing": (lambda d: export_schema(d)["properties"].pop("period_end_date"),
                          ["sales-export", "period_end_date", "missing"]),
    "job input optional": (lambda d: export_schema(d).update(required=["period_start_date"]),
                           ["sales-export", "period_end_date", "must be required"]),
    "date is a plain string": (lambda d: export_schema(d)["properties"].update(period_end_date={"type": "string"}),
                               ["period_end_date", "Date"]),
    "job poll missing": (lambda d: d["paths"].pop(JOB), ["GET /jobs/{job_id}", "missing"]),
    "job poll renamed": (lambda d: op(d, "get", JOB).update(operationId="job_status"), ["GET /jobs/{job_id}", "get_job"]),
    "job poll public": (lambda d: op(d, "get", JOB).update(security=[]), ["GET /jobs/{job_id}", "security"]),
    "job poll returns something else": (lambda d: op(d, "get", JOB)["responses"].update(
        {"200": copy.deepcopy(op(d, "get", ITEM)["responses"]["200"])}), ["GET /jobs/{job_id}", "JobResponse"]),
    "job poll without 404": (drop_status("get", JOB, "404"), ["GET /jobs/{job_id}", "404"]),
    "job poll with a query": (lambda d: op(d, "get", JOB)["parameters"].append(
        {"name": "verbose", "in": "query", "schema": {"type": "string"}}), ["GET /jobs/{job_id}", "verbose"]),
})


def test_no_job_action_means_no_poll_endpoint(tmp_path):
    o = yaml.safe_load(ORDERS.read_text(encoding="utf-8"))
    del o["actions"]["ORD-ACT-010"], o["entities"]["Report"], o["permissions"]["orders.export"]
    d = matching()
    del d["paths"][EXPORT]
    problems, code = compare(tmp_path, d, ontology=o)
    assert code == 1 and problems == ["GET /jobs/{job_id}: no REST action of the ontology gives this operation"]


def test_with_one_auth_scheme_a_get_has_no_400(tmp_path):
    """400 on a get exists only because an API with both schemes refuses a request that carries both (HDR-003)."""
    o = yaml.safe_load(ORDERS.read_text(encoding="utf-8"))
    for a in o["actions"].values():
        a["auth"], a["exposure"] = ["cookie"], ["rest"]
        a.pop("mcp_confirmation", None)
    d = matching()
    d["security"] = [{"SessionCookie": []}]
    problems, code = compare(tmp_path, d, ontology=o)
    assert code == 1
    assert sorted(problems) == sorted(
        f"{where}: status 400 is declared, the table does not give it to this operation"
        for where in ("GET /orders/{order_id}", "GET /jobs/{job_id}"))


def test_the_status_of_a_module_error_is_added(tmp_path):
    o = yaml.safe_load(ORDERS.read_text(encoding="utf-8"))
    o["errors"]["ORDER_TOO_OLD"] = {"http": 422, "meaning": "The order is older than a year"}
    o["actions"]["ORD-ACT-007"]["errors"].append("ORDER_TOO_OLD")
    d = matching()
    op(d, "post", CANCEL)["responses"]["422"] = {"$ref": f"{COMMON}/responses/Error", "x-error-codes": ["ORDER_TOO_OLD"]}
    assert compare(tmp_path, d, ontology=o) == ([], 0)


def servers_beside_a_ref(d):
    d["components"]["pathItems"] = {"Item": d["paths"][ITEM]}
    d["paths"][ITEM] = {"$ref": "#/components/pathItems/Item", "servers": [{"url": "https://elsewhere.test/v2"}]}


# Found by the independent review of the version with jobs and statuses: each of these was reported as a match.
WRONG.update({
    "servers on the job poll": (lambda d: op(d, "get", JOB).update(servers=[{"url": "https://elsewhere.test"}]),
                                ["GET /jobs/{job_id}", "servers"]),
    "job poll marked critical": (lambda d: op(d, "get", JOB).update({"x-critical-write": True}),
                                 ["GET /jobs/{job_id}", "x-critical-write"]),
    "job poll with a module error": (lambda d: op(d, "get", JOB)["responses"].update({"404": {
        "$ref": f"{COMMON}/responses/Error", "x-error-codes": ["ORDER_ALREADY_SHIPPED"]}}),
        ["GET /jobs/{job_id}", "ORDER_ALREADY_SHIPPED"]),
    "servers beside a path item $ref": (servers_beside_a_ref, ["/orders/{order_id}", "servers"]),
    "429 without Retry-After": (lambda d: op(d, "get", "/orders")["responses"].update(
        {"429": {"$ref": f"{COMMON}/responses/Error"}}), ["GET /orders", "429", "TooManyRequests"]),
})


def test_a_resource_named_jobs_beside_a_job_action_is_not_supported(tmp_path):
    """Its GET /jobs/{job_id} and the shared one would be the same operation."""
    o = yaml.safe_load(ORDERS.read_text(encoding="utf-8"))
    o["entities"]["Job"] = {"description": "A job posting", "resource": "jobs", "deletion": "never",
                            "fields": {"title": {"type": "string", "class": "INTERNAL", "read_only": True}}}
    o["permissions"]["postings.read"] = {"description": "See postings"}
    o["actions"]["ORD-ACT-011"] = {"name": "get_posting", "kind": "get", "entity": "Job",
                                   "access": [{"permission": "postings.read", "scope": "all"}], "output": ["id", "title"],
                                   "exposure": ["rest"], "auth": ["cookie", "bearer"], "nfr": {"critical": False},
                                   "description": "Get a posting"}
    problems, code = compare(tmp_path, matching(), ontology=o)
    assert code == 2 and "not supported yet" in "\n".join(problems), problems


@pytest.mark.parametrize("name", sorted(WRONG))
def test_one_wrong_thing_is_reported(tmp_path, name):
    change, words = WRONG[name]
    d = matching()
    change(d)
    problems, code = compare(tmp_path, d)
    text = "\n".join(problems)
    assert code == 1, f"{name}: exit {code}\n{text}"
    for w in words:
        assert w in text, f"{name}: {w!r} not in the report:\n{text}"


def test_the_ontology_side_is_read_not_hard_coded(tmp_path):
    """The same spec stops matching when the ontology changes."""
    o = yaml.safe_load(ORDERS.read_text(encoding="utf-8"))
    o["entities"]["Order"]["fields"]["note"]["max_length"] = 900
    problems, code = compare(tmp_path, matching(), ontology=o)
    assert code == 1 and any("note" in p and "900" in p for p in problems)


def test_an_action_that_is_not_on_rest_has_no_operation(tmp_path):
    o = yaml.safe_load(ORDERS.read_text(encoding="utf-8"))
    a = o["actions"]["ORD-ACT-007"]
    a["exposure"], a["auth"] = ["mcp"], ["bearer"]
    problems, code = compare(tmp_path, matching(), ontology=o)
    assert code == 1 and any("/cancel" in p and "no REST action" in p for p in problems)


def test_an_invalid_ontology_is_incomplete(tmp_path):
    o = yaml.safe_load(ORDERS.read_text(encoding="utf-8"))
    del o["actions"]["ORD-ACT-001"]["auth"]
    problems, code = compare(tmp_path, matching(), ontology=o)
    assert code == 2 and "ONT-008" in "\n".join(problems)


def test_a_missing_spec_is_incomplete(tmp_path):
    problems, code = cc.run(ORDERS, tmp_path / "nope.yaml")
    assert code == 2


UNSUPPORTED = {
    "a public action": lambda o: (o["actions"]["ORD-ACT-002"].pop("auth"),
                                  o["actions"]["ORD-ACT-002"].update(access="public", exposure=["rest"],
                                                                     nfr={"critical": False, "rate_per_minute": 10})),
    "a search filter": lambda o: o["actions"]["ORD-ACT-001"]["filters"].append({"search": ["order_number"]}),
    "a decimal field": lambda o: (o["entities"]["Order"]["fields"].update(rate={"type": "decimal", "class": "INTERNAL", "read_only": True}),
                                  o["actions"]["ORD-ACT-002"]["output"].append("rate")),
}


@pytest.mark.parametrize("name", sorted(UNSUPPORTED))
def test_what_it_cannot_compare_yet_is_incomplete_not_a_pass(tmp_path, name):
    o = yaml.safe_load(ORDERS.read_text(encoding="utf-8"))
    UNSUPPORTED[name](o)
    problems, code = compare(tmp_path, matching(), ontology=o)
    assert code == 2, problems
    assert "not supported yet" in "\n".join(problems), problems
