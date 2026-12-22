"""The parts of an ontology beyond the sample module: public actions, summaries, search and derived filters, date
filters, decimal, time, money that may be null, input entries. Judged by check_conformance.py and tier 1, as
test_generate.py does.
"""
import pytest
import yaml

from test_generate import ORDERS, api, cc, change, generate, onto, tier1  # noqa: F401  (fixtures)

STATS = {"description": "Figures of the orders.", "embedded": True, "role": "output", "fields": {
    "order_count": {"type": "integer", "class": "INTERNAL"},
    "revenue_amount": {"type": "money", "class": "INTERNAL", "nullable": True}}}
LINE_IN = {"description": "A line as a client sends it.", "embedded": True, "role": "input", "fields": {
    "product_id": {"type": "id", "class": "INTERNAL", "required": True}}}


def extend(d):
    order = d["entities"]["Order"]["fields"]
    order["total_amount"]["nullable"] = True
    order["discount_percent"] = {"type": "decimal", "class": "INTERNAL", "minimum": 0, "maximum": 100, "scale": 2}
    order["delivery_time"] = {"type": "time", "class": "INTERNAL", "nullable": True}
    order["feedback_token"] = {"type": "string", "class": "SECRET", "read_only": True, "max_length": 64}
    d["entities"]["OrderStats"] = STATS
    d["entities"]["OrderLineInput"] = LINE_IN
    a = d["actions"]
    a["ORD-ACT-001"]["output"] += ["discount_percent", "delivery_time"]
    a["ORD-ACT-001"]["filters"] = ["status", {"field": "created_at", "as": "date"},
                                   {"search": ["order_number"]}, {"name": "payment_state", "derived": ["DUE", "SETTLED"]}]
    a["ORD-ACT-003"]["input"] = [{"name": "lines", "field": "items", "of": "OrderLineInput"}, "shipping_address_id",
                                 "note", "discount_percent", "delivery_time"]
    a["ORD-ACT-005"]["input"] += ["discount_percent", "delivery_time"]
    a["ORD-ACT-011"] = {"name": "get_order_stats", "kind": "summary", "verb": "stats", "entity": "Order",
                        "returns": "OrderStats", "access": [{"permission": "orders.read", "scope": "all"}],
                        "filters": ["status"], "exposure": ["rest"], "auth": ["cookie", "bearer"],
                        "nfr": {"critical": False}, "description": "Figures."}
    a["ORD-ACT-012"] = {"name": "send_order_feedback", "kind": "command", "verb": "feedback", "entity": "Order",
                        "access": "public", "addressed_by": "feedback_token", "input": [], "output": ["status"],
                        "exposure": ["rest"], "nfr": {"critical": False, "rate_per_minute": 5},
                        "description": "Public link."}


@pytest.fixture
def spec(onto, api):
    change(onto, extend)
    code, out = generate(onto, api)
    assert code == 0, out
    return api / "orders.openapi.yaml"


def test_the_extended_module_matches_the_ontology(onto, spec):
    assert cc.run(onto / ORDERS.name, spec) == ([], 0)


def test_the_extended_module_passes_tier_1(spec):
    res = tier1(spec)
    # RES-005 is Group 3 (advice): the public link answers with the status only, on purpose
    assert res["exit_code"] == 0 and {f["rule"] for f in res["findings"]} <= {"RES-005"}, res["findings"]


def test_shapes(spec):
    doc = yaml.safe_load(spec.read_text())
    public = doc["paths"]["/orders/{order_feedback_token}/feedback"]["post"]
    assert public["security"] == [] and public["x-public"] is True
    assert sorted(public["responses"]) == ["200", "403", "404", "429"]
    params = {p.get("name") for p in doc["paths"]["/orders"]["get"]["parameters"]}
    assert {"q", "payment_state", "created_at_from", "created_at_to"} <= params
    assert "lines" in doc["components"]["schemas"]["CreateOrderRequest"]["properties"]
    assert "get" in doc["paths"]["/orders/stats"]


def _op(doc, path):
    return next(v for k, v in doc["paths"][path].items() if k != "parameters")


def _list_params(doc):
    return doc["paths"]["/orders"]["get"]["parameters"]


@pytest.mark.parametrize("damage", [
    lambda d: _op(d, "/orders/{order_feedback_token}/feedback").pop("x-public"),
    lambda d: _list_params(d).pop(),
    lambda d: next(p for p in _list_params(d) if p.get("name") == "q")["schema"].pop("maxLength"),
    lambda d: d["components"]["schemas"]["CreateOrderRequest"]["properties"]["discount_percent"].pop("multipleOf"),
    lambda d: d["components"]["schemas"]["CreateOrderRequest"]["properties"]["delivery_time"].pop("pattern"),
    lambda d: d["components"]["schemas"]["OrderStats"]["properties"].pop("order_count"),
], ids=["x-public", "filter", "q", "scale", "time", "summary-field"])
def test_damage_is_noticed(onto, spec, damage):
    doc = yaml.safe_load(spec.read_text())
    damage(doc)
    spec.write_text(yaml.safe_dump(doc, sort_keys=False))
    assert cc.run(onto / ORDERS.name, spec)[1] == 1


def test_two_addresses_for_one_path_are_refused(onto, api):
    def clash(d):
        extend(d)
        a = d["actions"]["ORD-ACT-012"]
        a.pop("verb")
        a.pop("input")
        a.update(kind="get", output=["status"])
    change(onto, clash)
    code, out = generate(onto, api)
    assert code == 2 and "same path" in out, out


@pytest.mark.parametrize("schema", [{"type": "integer"}, {"type": "string"}], ids=["type", "limit-lost"])
def test_a_damaged_secret_path_parameter_is_noticed(onto, spec, schema):
    doc = yaml.safe_load(spec.read_text())
    doc["paths"]["/orders/{order_feedback_token}/feedback"]["parameters"][0]["schema"] = schema
    spec.write_text(yaml.safe_dump(doc, sort_keys=False))
    assert cc.run(onto / ORDERS.name, spec)[1] == 1


@pytest.mark.parametrize("damage, rule", [
    (lambda d: d["entities"]["OrderStats"]["fields"].update(link={"type": "string", "class": "SECRET"}), "ONT-005"),
    (lambda d: d["entities"]["Order"]["fields"]["feedback_token"].update(type="list", of="string"), "ONT-003"),
], ids=["secret-in-summary", "secret-address-not-a-string"])
def test_unsafe_ontology_is_refused(onto, api, damage, rule):
    def broken(d):
        extend(d)
        damage(d)
        d["entities"]["Order"]["fields"]["feedback_token"].pop("max_length", None)
    change(onto, broken)
    code, out = generate(onto, api)
    assert code == 2 and rule in out, out
