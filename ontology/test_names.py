"""check_ontology.py says early, in the ontology, which names tier 1 would refuse in the generated spec. The same
names are given to tier 1's own rule functions (node), so that the two cannot drift apart."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

import check_ontology as c

ROOT = Path(__file__).resolve().parent.parent
SAMPLE = ROOT / "ontology" / "examples" / "orders.ontology.yaml"


def check(tmp_path, change, **names):
    m = yaml.safe_load(SAMPLE.read_text())
    change(m)
    path = tmp_path / "o.ontology.yaml"
    path.write_text(yaml.safe_dump(m, sort_keys=False))
    findings, code = c.run([path], names=names)
    assert code != 2, findings
    return sorted({f["rule"] for f in findings}), findings


def add_field(m, name, ftype="string"):
    m["entities"]["Order"]["fields"][name] = {"type": ftype, "class": "INTERNAL", "read_only": True}
    if ftype == "string":
        m["entities"]["Order"]["fields"][name]["max_length"] = 10
    m["actions"]["ORD-ACT-002"]["output"].append(name)


def test_the_sample_has_no_bad_name(tmp_path):
    assert check(tmp_path, lambda m: None)[0] == []


@pytest.mark.parametrize("name, ftype, rule", [("token", "string", "HDR-003"), ("access_token", "string", "HDR-003"),
                                               ("owner_id", "integer", "DAT-006"), ("ship_date", "string", "DAT-003"),
                                               ("shipped_at", "string", "DAT-002"),
                                               ("total_fee", "integer", "DAT-005")])
def test_a_returned_field_name(tmp_path, name, ftype, rule):
    rules, findings = check(tmp_path, lambda m: add_field(m, name, ftype))
    assert rules == [rule] and name in findings[0]["message"]


def test_a_name_that_never_reaches_the_spec_is_left_alone(tmp_path):
    def change(m):
        m["entities"]["Order"]["fields"]["token"] = {"type": "string", "class": "INTERNAL", "read_only": True}
    assert check(tmp_path, change)[0] == []


@pytest.mark.parametrize("verb, rule", [("dismiss", "MTH-003"), ("delete", "URL-004")])
def test_a_command_verb(tmp_path, verb, rule):
    assert check(tmp_path, lambda m: m["actions"]["ORD-ACT-007"].update(verb=verb))[0] == [rule]


@pytest.mark.parametrize("resource, rule", [("equipment", "URL-003"), ("create", "URL-004")])
def test_a_resource(tmp_path, resource, rule):
    assert check(tmp_path, lambda m: m["entities"]["Order"].update(resource=resource))[0] == [rule]


def test_a_compound_with_a_verb_in_it_is_no_crud_segment(tmp_path):
    assert check(tmp_path, lambda m: m["entities"]["Order"].update(resource="add-ons"))[0] == []


def test_a_boolean_named_as_a_date_is_no_date(tmp_path):
    assert check(tmp_path, lambda m: add_field(m, "is_up_to_date", "boolean"))[0] == []


def test_the_services_allowlist_counts(tmp_path):
    change = lambda m: m["entities"]["Order"].update(resource="equipment")   # noqa: E731
    assert check(tmp_path, change, plural_allowlist=["equipment"])[0] == []


def test_a_filter_is_a_query_parameter(tmp_path):
    def change(m):
        m["entities"]["Order"]["fields"]["token"] = {"type": "string", "class": "INTERNAL", "read_only": True,
                                                     "max_length": 10}
        m["actions"]["ORD-ACT-001"]["filters"].append("token")
    assert check(tmp_path, change)[0] == ["HDR-003"]


WORDS = ["orders", "equipment", "me", "create", "delete-all", "dismiss", "cancel", "status", "addresses", "get-x",
         "token", "access_token", "accessToken", "jwt", "api_key", "owner_id", "id", "paid", "ship_date", "update_date",
         "created_at", "seat", "add-ons", "update-logs", "coffee", "total", "subtotal", "grand_total", "amount", "unit_price", "prices", "fee", "session", "session_token"]


def test_the_words_are_judged_as_tier_1_judges_them(tmp_path):
    if not shutil.which("node"):
        pytest.skip("node is not installed")
    script = tmp_path / "judge.mjs"
    script.write_text(f"""
import * as f from {json.dumps((ROOT / "spectral" / "functions" / "index.mjs").as_uri())};
const out = {{}};
const str = {{ type: "string" }};
for (const w of {json.dumps(WORDS)}) {{
  const body = {{ type: "object", properties: {{ [w]: {{ type: "integer" }} }} }};
  const res = {{ responses: {{ 200: {{ content: {{ "application/json": {{ schema: body }} }} }} }} }};
  const doc = (path, op, method = "get") => ({{ paths: {{ [path]: {{ [method]: op }} }} }});
  const hit = (fn, d) => (fn(d) ?? []).length > 0;
  out[w] = {{
    plural: !hit(f.url003PluralResources, doc("/" + w, {{}})) || hit(f.url004NoCrudVerbs, doc("/" + w, {{}})),
    crud: hit(f.url004NoCrudVerbs, doc("/" + w, {{}})),
    token_field: (f.hdr003SessionCookie(doc("/a", res)) ?? []).some((r) => r.message.includes("must not carry")),
    token_query: (f.hdr003SessionCookie(doc("/a", {{ parameters: [{{ name: w, in: "query", schema: str }}] }})) ?? []).some((r) => r.message.includes("passed in the query")),
    timestamp: hit(f.dat002Timestamp, doc("/a", res)),
    date: hit(f.dat003DateFields, doc("/a", res)),
    money: hit(f.dat005Money, doc("/a", res)),
    id: hit(f.dat006IdString, doc("/a", res)),
  }};
}}
console.log(JSON.stringify(out));
""")
    theirs = json.loads(subprocess.run(["node", str(script)], capture_output=True, text=True, check=True).stdout)
    ours = {w: {"plural": c.looks_plural(w) or c.crud(w), "crud": c.crud(w), "token_field": c.token_field(w),
                "token_query": c.token_query(w, "session"), "timestamp": bool(c.TIMESTAMP_NAME.search(w)), "date": bool(c.DATE_NAME.search(w)),
                "money": bool(c.MONEY_NAME.search(w)), "id": bool(c.ID_NAME.search(w))} for w in WORDS}
    assert ours == theirs


def codes(tmp_path, change, **names):
    return check(tmp_path, change, **names)[0]


def embedded(m, name, fields, key="extra"):
    m["entities"][name] = {"description": "x", "embedded": True,
                           "fields": {n: {"class": "INTERNAL", **f} for n, f in fields.items()}}
    m["entities"]["Order"]["fields"][key] = {"type": "object", "of": name, "class": "INTERNAL", "read_only": True}
    m["actions"]["ORD-ACT-002"]["output"].append(key)


def test_amount_beside_currency_is_money_and_is_left_alone(tmp_path):
    shape = {"amount": {"type": "integer"}, "currency": {"type": "string", "max_length": 3}}
    assert codes(tmp_path, lambda m: embedded(m, "Cash", shape, "total_price")) == []


def test_amount_beside_currency_of_the_wrong_type(tmp_path):
    shape = {"amount": {"type": "money"}, "currency": {"type": "string", "max_length": 3}}
    assert codes(tmp_path, lambda m: embedded(m, "Cash", shape)) == ["DAT-005"]


@pytest.mark.parametrize("name", ["Money", "Error"])
def test_an_entity_named_as_a_shared_schema(tmp_path, name):
    assert codes(tmp_path, lambda m: embedded(m, name, {"label": {"type": "string", "max_length": 3}})) == ["GEN-002"]


@pytest.mark.parametrize("name, rule", [("direction", "COL-003"), ("risk_min", "COL-005"), ("from", "COL-005")])
def test_a_filter_name(tmp_path, name, rule):
    def change(m):
        m["entities"]["Order"]["fields"][name] = {"type": "string", "class": "INTERNAL", "read_only": True,
                                                  "max_length": 10}
        m["actions"]["ORD-ACT-001"]["filters"].append(name)
    assert codes(tmp_path, change) == [rule]


def test_a_date_filter_is_sent_with_a_suffix(tmp_path):
    def change(m):
        m["entities"]["Order"]["fields"]["token"] = {"type": "timestamp", "class": "INTERNAL", "read_only": True}
        m["actions"]["ORD-ACT-001"]["filters"].append("token")
    assert codes(tmp_path, change) == []


def test_a_body_field_named_data(tmp_path):
    def change(m):
        m["entities"]["Order"]["fields"]["data"] = {"type": "string", "class": "INTERNAL", "max_length": 10}
        for action in ("ORD-ACT-003", "ORD-ACT-005"):   # a replace takes every writable field
            m["actions"][action]["input"].append("data")
    assert codes(tmp_path, change) == ["RES-004"]


def test_a_nullable_timestamp_named_as_an_id(tmp_path):
    def change(m):
        add_field(m, "seen_id", "timestamp")
        m["entities"]["Order"]["fields"]["seen_id"]["nullable"] = True
    assert codes(tmp_path, change) == ["DAT-006"]


def test_the_command_line_refuses_a_config_that_is_not_there(tmp_path):
    assert c.main([str(SAMPLE), "--config", str(tmp_path / "nope.yaml")]) == 2


def test_conformance_does_not_judge_names(tmp_path):
    shutil.copy(SAMPLE, tmp_path / "o.ontology.yaml")
    text = (tmp_path / "o.ontology.yaml").read_text().replace("resource: orders", "resource: equipment")
    (tmp_path / "o.ontology.yaml").write_text(text)
    assert c.run([tmp_path / "o.ontology.yaml"], names=False) == ([], 0)
