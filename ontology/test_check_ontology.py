"""Tests for ontology/check_ontology.py and the ontology files (draft, phase 1).

Run: python3 -m pytest ontology/ -q
"""
import os
import copy
import datetime as dt
import json
import re
import sys
from pathlib import Path

import pytest
import yaml

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "scripts"))
import check_ontology as co  # noqa: E402
import engine  # noqa: E402
import gate  # noqa: E402

ORDERS = HERE / "examples" / "orders.ontology.yaml"
BAD = HERE / "examples" / "bad"
EXPECTED = HERE / "examples" / "bad.expected-rules.txt"


def rules_of(findings):
    return {f["rule"] for f in findings}


def run_data(tmp_path, data, name="m.ontology.yaml"):
    p = tmp_path / name
    p.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    return co.run([p])


def orders():
    return yaml.safe_load(ORDERS.read_text(encoding="utf-8"))


def test_the_orders_sample_passes():
    findings, code = co.run([ORDERS])
    assert (findings, code) == ([], 0)


def test_the_wrong_fixture_raises_every_rule():
    """Self-test canary: a checker that stops finding one of the rules fails here."""
    expected = {l.strip() for l in EXPECTED.read_text().splitlines() if l.strip() and not l.startswith("#")}
    findings, code = co.run([BAD])
    assert code == 1
    assert rules_of(findings) == expected


def test_every_ont_code_has_rule_text_and_a_registry_entry():
    text = (HERE / "rules.md").read_text(encoding="utf-8")
    headings = set(re.findall(r"^### (ONT-\d{3}) ", text, re.M))
    anchors = set(re.findall(r'<a id="(ont-\d{3})"></a>', text))
    reg = engine.load_registry()
    in_registry = {c for c, r in reg.rules.items() if r.policy == "ontology"}
    assert headings == in_registry == {f"ONT-00{n}" for n in range(1, 9)}
    assert anchors == {h.lower() for h in headings}
    assert all(reg.rules[c].group == 1 for c in in_registry)
    assert "ontology" not in gate.EXEMPT_POLICIES   # never waived


def test_findings_go_through_the_gate_and_fail(tmp_path):
    out = tmp_path / "framework.ontology.jsonl"
    assert co.main([str(BAD), "--emit", str(out), "--format", "json"]) == 1
    findings, problems = engine.read_findings(out)
    assert problems == [] and findings
    verdict = gate.judge(findings, engine.load_registry(), [], dt.date(2026, 12, 13))
    assert {v["status"] for v in verdict} == {"fail"}
    assert not any(v.get("engine_error") for v in verdict)


def test_an_empty_path_is_incomplete_not_a_pass(tmp_path):
    findings, code = co.run([tmp_path])
    assert code == 2 and rules_of(findings) == {"ENG-001"}


def test_the_base_holds_nothing_of_one_organisation():
    base = yaml.safe_load(co.BASE.read_text(encoding="utf-8"))
    assert not {"purposes", "permissions", "errors", "entities", "actions"} & set(base)
    meta = yaml.safe_load(co.META_SCHEMA.read_text(encoding="utf-8"))
    assert co.validate(base, meta["$defs"]["base"], meta) == []
    base["entities"] = {"Order": {}}
    assert co.validate(base, meta["$defs"]["base"], meta)


def test_an_unsupported_meta_schema_keyword_fails_closed():
    with pytest.raises(ValueError):
        co.validate({}, {"oneOf": []}, {})


def test_a_file_breaking_the_meta_schema_is_not_checked_further(tmp_path):
    data = orders()
    data["actions"]["ORD-ACT-001"]["access"] = [{"permission": "nobody.declared", "scope": "all"}]   # ONT-004 if checked
    del data["actions"]["ORD-ACT-002"]["nfr"]                          # ONT-001
    findings, code = run_data(tmp_path, data)
    assert code == 1 and rules_of(findings) == {"ONT-001"}


@pytest.mark.parametrize("change, rule, words", [
    (lambda d: d["actions"]["ORD-ACT-005"]["input"].remove("note"), "ONT-007", "every writable field"),
    (lambda d: d["entities"]["Order"]["fields"]["note"].pop("max_length"), "ONT-007", "max_length"),
    (lambda d: d["actions"]["ORD-ACT-002"].pop("purposes"), "ONT-005", "declares purposes"),
    (lambda d: d["entities"]["OrderItem"]["fields"].update(
        {"gift_message": {"type": "string", "class": "PII", "purposes": ["CUSTOMER_SUPPORT"], "max_length": 200}}),
     "ONT-005", "'items.gift_message'"),
    (lambda d: d["actions"]["ORD-ACT-007"].pop("mcp_confirmation"), "ONT-004", "mcp_confirmation"),
    (lambda d: d["actions"]["ORD-ACT-003"].pop("auth"), "ONT-008", "declares auth"),
    (lambda d: d["actions"]["ORD-ACT-003"].update({"auth": ["basic"]}), "ONT-008", "not a base auth scheme"),
    (lambda d: d["actions"]["ORD-ACT-003"].update({"auth": ["cookie", "cookie"]}), "ONT-008", "listed twice"),
    (lambda d: d["actions"]["ORD-ACT-001"].update({"auth": ["cookie"]}), "ONT-008", "exposed on mcp"),
    (lambda d: d["actions"]["ORD-ACT-002"].update({"exposure": ["mcp"]}), "ONT-008", "can send auth scheme 'cookie'"),
    (lambda d: d["actions"]["ORD-ACT-002"].update({"exposure": ["mcp"], "auth": ["cookie"]}), "ONT-008", "must accept one of: bearer"),
    (lambda d: d["actions"]["ORD-ACT-003"].update({"auth": []}), "ONT-001", "at least 1"),
    (lambda d: d["actions"]["ORD-ACT-007"].pop("verb"), "ONT-007", "verb"),
    (lambda d: d["actions"]["ORD-ACT-002"].update({"output": ["id", "note", "created_by"]}), "ONT-007", "internal"),
    (lambda d: d["entities"]["Order"]["fields"]["items"].update({"of": "Order"}), "ONT-003", "resource entity"),
    (lambda d: d["actions"]["ORD-ACT-003"].update({"entity": "OrderItem"}), "ONT-003", "embedded"),
    (lambda d: d["errors"].update({"ORDER_LOST": {"http": 409, "meaning": "x"}}), "ONT-006", "not used"),
])
def test_one_change_raises_one_rule(tmp_path, change, rule, words):
    data = orders()
    change(data)
    findings, code = run_data(tmp_path, data)
    assert code == 1
    assert rules_of(findings) == {rule}, findings
    assert any(words in f["message"] for f in findings), [f["message"] for f in findings]


# ---------- the v1 extensions found on the duantet trial (A to H) ----------

def _add(d, **entities_and_actions):
    d["entities"].update(entities_and_actions.get("entities", {}))
    d["actions"].update(entities_and_actions.get("actions", {}))


TOTALS = {"description": "Figures", "embedded": True, "role": "output",
          "fields": {"active": {"type": "integer", "class": "INTERNAL"}, "money": {"type": "money", "class": "INTERNAL"}}}
ITEM_IN = {"description": "A line as sent", "embedded": True, "role": "input",
           "fields": {"product_id": {"type": "id", "class": "INTERNAL"},
                      "quantity": {"type": "integer", "class": "INTERNAL", "minimum": 1},
                      "discount_percent": {"type": "decimal", "class": "INTERNAL", "scale": 1, "minimum": 0.1, "maximum": 100}}}
SUMMARY = {"name": "order_summary", "kind": "summary", "verb": "summary", "entity": "Order", "returns": "OrderTotals",
           "access": [{"permission": "orders.read", "scope": "all"}], "exposure": ["rest"], "auth": ["cookie"],
           "nfr": {"critical": False},
           "filters": ["status", {"field": "created_at", "as": "date"},
                       {"name": "payment", "derived": ["PAID", "UNPAID"], "description": "Paid mark"}],
           "description": "Figures over the filtered orders."}
FEEDBACK = {"description": "A customer's feedback", "resource": "feedbacks", "deletion": "never",
            "fields": {"token": {"type": "string", "class": "SECRET", "read_only": True, "max_length": 64},
                       "rating": {"type": "integer", "class": "INTERNAL", "minimum": 1, "maximum": 5}}}
PUBLIC_GET = {"name": "get_feedback", "kind": "get", "entity": "Feedback", "access": "public", "addressed_by": "token",
              "output": ["id", "rating"], "exposure": ["rest"], "nfr": {"critical": False, "rate_per_minute": 20},
              "description": "What a feedback link shows."}


@pytest.mark.parametrize("change", [
    lambda d: _add(d, entities={"OrderTotals": TOTALS}, actions={"ORD-ACT-008": SUMMARY}),                     # F, G
    lambda d: _add(d, entities={"OrderItemInput": ITEM_IN}) or d["actions"]["ORD-ACT-003"].update(
        {"input": [{"name": "items", "of": "OrderItemInput"}, "shipping_address_id", "note"]}),               # D, H
    lambda d: _add(d, entities={"Feedback": FEEDBACK}, actions={"ORD-ACT-008": PUBLIC_GET}),                  # E
    lambda d: d["module"].update({"tenancy": "single"}),                                                     # C
    lambda d: d["actions"]["ORD-ACT-003"].update({"auth": ["bearer"]}),                  # a rest action for non-browser clients only
    lambda d: d["actions"]["ORD-ACT-002"].update({"exposure": ["mcp"], "auth": ["bearer"]}),                 # mcp only
    lambda d: [d["entities"]["Order"].update({"deletion": "never"}), d["actions"].pop("ORD-ACT-006"),
               d["permissions"].pop("orders.delete")],                                                         # C
    lambda d: d["actions"]["ORD-ACT-002"].update({"purposes": ["ORDER_FULFILMENT", "CUSTOMER_SUPPORT"]}),    # B
    lambda d: d["entities"]["Order"]["fields"]["note"].update({"pattern": "^[^<>]*$"}),                      # H
])
def test_each_extension_has_a_passing_form(tmp_path, change):
    data = orders()
    change(data)
    assert run_data(tmp_path, data) == ([], 0)


@pytest.mark.parametrize("change, rule, words", [
    # A: access and ownership
    (lambda d: d["entities"]["Order"].pop("owner"), "ONT-004", "scope own needs an owner"),
    (lambda d: d["entities"]["Order"].update({"owner": "shipping_address_id"}), "ONT-003", "read-only id field"),
    (lambda d: d["actions"]["ORD-ACT-001"]["access"].append({"permission": "orders.read", "scope": "all"}),
     "ONT-004", "listed twice"),
    (lambda d: d["actions"]["ORD-ACT-002"]["access"][0].update({"scope": "team"}), "ONT-004", "not a base scope"),
    # B: purposes
    (lambda d: d["actions"]["ORD-ACT-002"].update({"purposes": ["ORDER_FULFILMENT", "MARKETING"]})
     or d["purposes"].update({"MARKETING": {"description": "x"}}), "ONT-005", "covers no personal data"),
    (lambda d: d["actions"]["ORD-ACT-002"].update({"output": ["id"]}), "ONT-005", "touches no personal data"),
    # C: tenancy and deletion
    (lambda d: d["module"].update({"tenancy": "single"}) or d["actions"]["ORD-ACT-002"]["output"].append("tenant_id"),
     "ONT-003", "'tenant_id' is not a field"),
    (lambda d: d["entities"]["Order"].update({"deletion": "never"}), "ONT-007", "takes no delete action"),
    (lambda d: d["entities"]["Order"].pop("deletion"), "ONT-003", "soft, hard or never"),
    # D: input shape
    (lambda d: _add(d, entities={"OrderTotals": TOTALS}) or d["actions"]["ORD-ACT-003"].update(
        {"input": [{"name": "items", "of": "OrderTotals"}, "shipping_address_id", "note"]}), "ONT-003", "may send"),
    (lambda d: _add(d, entities={"OrderItemInput": ITEM_IN}) or d["entities"]["Order"]["fields"]["items"].update(
        {"of": "OrderItemInput"}), "ONT-003", "role input"),
    (lambda d: d["actions"]["ORD-ACT-007"].update({"input": [{"name": "reason", "field": "note"}, "note"]}),
     "ONT-007", "set twice"),
    # E: public actions and secrets
    (lambda d: _add(d, entities={"Feedback": FEEDBACK}, actions={"ORD-ACT-008": {**PUBLIC_GET, "nfr": {"critical": False}}}),
     "ONT-004", "rate_per_minute"),
    (lambda d: _add(d, entities={"Feedback": FEEDBACK}, actions={"ORD-ACT-008": {**PUBLIC_GET, "output": ["id", "token"]}}),
     "ONT-005", "secret"),
    (lambda d: _add(d, entities={"Feedback": FEEDBACK}, actions={"ORD-ACT-008": {**PUBLIC_GET, "addressed_by": "rating"}}),
     "ONT-003", "SECRET field"),
    (lambda d: _add(d, entities={"Feedback": FEEDBACK}, actions={"ORD-ACT-008": {**PUBLIC_GET, "auth": ["cookie"]}}),
     "ONT-008", "declares no auth"),
    # F: summary
    (lambda d: _add(d, entities={"OrderTotals": TOTALS},
                    actions={"ORD-ACT-008": {k: v for k, v in SUMMARY.items() if k != "returns"}}), "ONT-007", "summary"),
    # G: filters
    (lambda d: _add(d, entities={"OrderTotals": TOTALS}, actions={"ORD-ACT-008": {**SUMMARY, "filters": [{"search": ["note"]}]}}),
     "ONT-005", "search (q)"),
    (lambda d: _add(d, entities={"OrderTotals": TOTALS},
                    actions={"ORD-ACT-008": {**SUMMARY, "filters": [{"name": "status", "derived": ["X"]}]}}),
     "ONT-003", "name of a field"),
    (lambda d: _add(d, entities={"OrderTotals": TOTALS},
                    actions={"ORD-ACT-008": {**SUMMARY, "filters": [{"field": "status", "as": "date"}]}}),
     "ONT-003", "timestamp"),
    # H: types
    (lambda d: d["entities"]["OrderItem"]["fields"]["quantity"].update({"scale": 1}), "ONT-003", "scale does not apply"),
    (lambda d: d["entities"]["Order"]["fields"]["note"].update({"pattern": "("}), "ONT-003", "regular expression"),
])
def test_each_extension_is_checked(tmp_path, change, rule, words):
    data = orders()
    change(data)
    findings, code = run_data(tmp_path, data)
    assert code == 1
    assert rules_of(findings) == {rule}, findings
    assert any(words in f["message"] for f in findings), [f["message"] for f in findings]


SEARCH_OK = {"search": ["order_number", "note"], "personal_data": {"reason": "Staff find an order by the customer's words"}}


def test_a_declared_search_over_pii_passes(tmp_path):
    data = orders()
    data["actions"]["ORD-ACT-001"]["filters"].append(SEARCH_OK)
    assert run_data(tmp_path, data) == ([], 0)


@pytest.mark.parametrize("change, words", [
    (lambda d: d["actions"]["ORD-ACT-001"]["filters"].append({"search": ["note"]}), "personal_data: { reason }"),
    (lambda d: [d["entities"]["Order"]["fields"]["note"].update({"class": "SENSITIVE"}),
                d["actions"]["ORD-ACT-001"]["filters"].append(SEARCH_OK)], "covers PII only"),
    (lambda d: [d["entities"]["Order"]["fields"].update(
        {"token": {"type": "string", "class": "SECRET", "read_only": True, "max_length": 64}}),
        d["actions"]["ORD-ACT-001"]["filters"].append({**SEARCH_OK, "search": ["token"]})], "covers PII only"),
    (lambda d: [d["actions"]["ORD-ACT-001"]["filters"].append(SEARCH_OK),
                d["purposes"].update({"MARKETING": {"description": "x"}}),
                d["actions"]["ORD-ACT-001"].update({"output": ["id", "status"], "purposes": ["MARKETING"]})],
     "none of the action's purposes"),
])
def test_the_personal_data_exception_is_narrow(tmp_path, change, words):
    data = orders()
    change(data)
    findings, code = run_data(tmp_path, data)
    assert code == 1 and rules_of(findings) == {"ONT-005"}, findings
    assert any(words in f["message"] for f in findings), [f["message"] for f in findings]


def test_a_public_action_never_searches_personal_data(tmp_path):
    data = orders()
    _add(data, entities={"Feedback": {**FEEDBACK, "fields": {**FEEDBACK["fields"],
         "comment": {"type": "string", "class": "PII", "purposes": ["CUSTOMER_SUPPORT"], "max_length": 100}}}},
         actions={"ORD-ACT-008": {**PUBLIC_GET, "kind": "list", "addressed_by": None, "purposes": ["CUSTOMER_SUPPORT"],
                                  "output": ["id", "comment"],
                                  "filters": [{"search": ["comment"], "personal_data": {"reason": "x"}}]}})
    del data["actions"]["ORD-ACT-008"]["addressed_by"]
    findings, _ = run_data(tmp_path, data)
    assert any("public action never searches" in f["message"] for f in findings), findings


def test_a_field_sent_and_returned_is_reported_once(tmp_path):
    """Found on the duantet trial: create_order both sends and returns the same PII field."""
    data = orders()
    data["entities"]["Order"]["fields"]["note"]["purposes"] = ["CUSTOMER_SUPPORT"]
    findings, _ = run_data(tmp_path, data)
    create = [f for f in findings if f["target"].startswith("ORD-ACT-003")]
    assert len(create) == 1, create


def test_two_files_of_one_project_share_ids(tmp_path):
    a = orders()
    b = copy.deepcopy(a)
    b["module"]["code"] = "SHP"
    b["actions"] = {k.replace("ORD", "SHP"): v for k, v in b["actions"].items()}
    run_data(tmp_path, a, "a.ontology.yaml")
    run_data(tmp_path, b, "b.ontology.yaml")
    findings, code = co.run([tmp_path])
    msgs = " ".join(f["message"] for f in findings)
    assert code == 1 and rules_of(findings) == {"ONT-002"}
    assert "entity 'Order'" in msgs and "resource 'orders'" in msgs and "action name 'list_orders'" in msgs


def test_the_orders_sample_marks_what_a_create_must_send():
    fields = orders()["entities"]["Order"]["fields"]
    assert {n for n, f in fields.items() if f.get("required")} == {"items", "shipping_address_id"}


@pytest.mark.parametrize("field", ["order_number", "total_amount"])
def test_a_read_only_field_cannot_be_required(tmp_path, field):
    data = orders()
    data["entities"]["Order"]["fields"][field]["required"] = True
    findings, code = run_data(tmp_path, data)
    assert code == 1 and rules_of(findings) == {"ONT-003"}
    assert "required" in findings[0]["message"]


def test_a_create_takes_every_required_field(tmp_path):
    data = orders()
    data["actions"]["ORD-ACT-003"]["input"] = ["items", "note"]
    findings, code = run_data(tmp_path, data)
    assert code == 1 and rules_of(findings) == {"ONT-007"}
    assert "shipping_address_id" in findings[0]["message"] and "required" in findings[0]["message"]


def test_a_get_that_returns_version_is_on_a_versioned_entity(tmp_path):
    """HDR-005 asks for ETag and If-Match wherever a GET returns version; versioned is what makes them generated."""
    data = orders()
    del data["entities"]["Order"]["versioned"]
    findings, code = run_data(tmp_path, data)
    assert code == 1 and rules_of(findings) == {"ONT-007"}
    assert "versioned" in findings[0]["message"]


def _embedded(data, **parent):
    data["entities"]["Trail"] = {"description": "One step", "embedded": True,
                                 "fields": {"code": {"type": "string", "class": "INTERNAL", "max_length": 8, "required": True}}}
    data["entities"]["Order"]["fields"]["trail"] = {"type": "list", "of": "Trail", "class": "INTERNAL", "max_items": 5, **parent}


@pytest.mark.parametrize("parent", [{"read_only": True}, {"internal": True}], ids=["read_only", "internal"])
def test_required_inside_an_entity_that_is_never_sent(tmp_path, parent):
    data = orders()
    _embedded(data, **parent)
    findings, code = run_data(tmp_path, data)
    assert code == 1 and rules_of(findings) == {"ONT-003"}
    assert "Trail" in findings[0]["target"] and "required" in findings[0]["message"]


def test_required_inside_an_entity_that_is_sent(tmp_path):
    data = orders()
    _embedded(data)
    for aid in ("ORD-ACT-003", "ORD-ACT-005"):
        data["actions"][aid]["input"].append("trail")
    assert run_data(tmp_path, data) == ([], 0)


def test_required_inside_an_output_entity(tmp_path):
    data = orders()
    data["entities"]["OrderTotals"] = {"description": "Figures", "embedded": True, "role": "output",
                                       "fields": {"total": {"type": "integer", "class": "INTERNAL", "required": True}}}
    findings, code = run_data(tmp_path, data)
    assert code == 1 and rules_of(findings) == {"ONT-003"}


def test_json_output_is_machine_readable(capsys):
    assert co.main([str(ORDERS), "--format", "json"]) == 0
    assert json.loads(capsys.readouterr().out) == {"exit_code": 0, "findings": []}


def test_every_base_channel_names_declared_auth_schemes():
    base = yaml.safe_load((ROOT / "ontology/base/base.ontology.yaml").read_text(encoding="utf-8"))
    for name, ch in base["channels"].items():
        assert set(ch["auth"]) <= set(base["auth_schemes"]), name
    assert base["channels"]["mcp"]["auth"] == ["bearer"], "an MCP server is not a browser: no cookie"


# ---------- nothing in a module directory is skipped silently ----------

def module_dir(tmp_path):
    d = tmp_path / "ontology"
    d.mkdir()
    (d / "orders.ontology.yaml").write_text((HERE / "examples" / "orders.ontology.yaml").read_text(encoding="utf-8"), encoding="utf-8")
    return d


@pytest.mark.parametrize("name", [
    "payments.yaml", "payments.yml", "payments.ontology.yml", "payments.ontology.YAML", "Payments.Ontology.Yaml",
    "payments.ontology.json", "payments.ontology.yaml.bak", "payments.ontology", "nested/payments.yaml",
])
def test_a_misnamed_module_file_is_reported(tmp_path, name):
    d = module_dir(tmp_path)
    f = d / name
    f.parent.mkdir(exist_ok=True)
    f.write_text("this is: [not valid\n", encoding="utf-8")
    findings, code = co.run([d])
    assert code == 2
    assert rules_of(findings) == {"ENG-001"} and len(findings) == 1
    assert name in findings[0]["message"] and ".ontology.yaml" in findings[0]["message"]
    assert str(tmp_path) not in findings[0]["message"]


def test_every_misnamed_file_is_named(tmp_path):
    d = module_dir(tmp_path)
    (d / "payments.yaml").write_text("", encoding="utf-8")
    (d / "refunds.ontology.yml").write_text("", encoding="utf-8")
    findings, code = co.run([d])
    said = " ".join(f["message"] for f in findings)
    assert code == 2 and "payments.yaml" in said and "refunds.ontology.yml" in said


def test_the_files_that_are_read_are_still_checked_beside_a_misnamed_one(tmp_path):
    d = module_dir(tmp_path)
    data = orders()
    del data["actions"]["ORD-ACT-001"]["auth"]
    (d / "orders.ontology.yaml").write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    (d / "payments.yaml").write_text("", encoding="utf-8")
    findings, code = co.run([d])
    assert code == 2 and rules_of(findings) == {"ENG-001", "ONT-008"}


def test_only_misnamed_files_names_them(tmp_path):
    (tmp_path / "payments.yml").write_text("", encoding="utf-8")
    findings, code = co.run([tmp_path])
    assert code == 2 and any("payments.yml" in f["message"] for f in findings)


def test_a_linked_directory_is_reported(tmp_path):
    d = module_dir(tmp_path)
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    (elsewhere / "payments.ontology.yaml").write_text("this is: [not valid\n", encoding="utf-8")
    (d / "shared").symlink_to(elsewhere, target_is_directory=True)
    findings, code = co.run([d])
    assert code == 2 and rules_of(findings) == {"ENG-001"}
    assert "shared" in findings[0]["message"] and "symbolic link" in findings[0]["message"]


@pytest.mark.parametrize("name", ["README.md", "notes.txt", ".DS_Store", "helper.py", "diagram.svg"])
def test_a_file_that_cannot_be_a_module_is_left_alone(tmp_path, name):
    d = module_dir(tmp_path)
    (d / name).write_text("x", encoding="utf-8")
    assert co.run([d]) == ([], 0)


def test_a_file_named_on_the_command_line_is_read_whatever_its_name(tmp_path):
    f = tmp_path / "draft.yaml"
    f.write_text((HERE / "examples" / "orders.ontology.yaml").read_text(encoding="utf-8"), encoding="utf-8")
    assert co.run([f]) == ([], 0)


def test_the_base_and_the_meta_schema_are_not_misnamed_modules():
    assert co.unread([HERE]) == []


def test_a_generated_spec_inside_the_module_directory_is_not_a_misnamed_module(tmp_path):
    d = module_dir(tmp_path)
    (d / "generated").mkdir()
    (d / "generated" / "orders.openapi.yaml").write_text(
        "# Generated by api-standards (generator/generate.py) from orders.ontology.yaml.\nopenapi: 3.1.0\n", encoding="utf-8")
    assert co.run([d]) == ([], 0)


def test_a_hand_written_openapi_file_in_the_module_directory_is_reported(tmp_path):
    d = module_dir(tmp_path)
    (d / "payments.openapi.yaml").write_text("openapi: 3.1.0\n", encoding="utf-8")
    findings, code = co.run([d])
    assert code == 2 and "payments.openapi.yaml" in findings[0]["message"]


@pytest.mark.parametrize("name", [".orders.ontology.yaml.swp", "orders.ontology.yaml~", ".editor.yml"])
def test_what_an_editor_leaves_behind_is_not_a_module(tmp_path, name):
    d = module_dir(tmp_path)
    (d / name).write_text("x", encoding="utf-8")
    assert co.run([d]) == ([], 0)


def test_a_file_named_beside_its_directory_was_read(tmp_path):
    d = tmp_path / "ontology"
    d.mkdir()
    (d / "draft.yaml").write_text((HERE / "examples" / "orders.ontology.yaml").read_text(encoding="utf-8"), encoding="utf-8")
    findings, code = co.run([d, d / "draft.yaml"])
    assert (findings, code) == ([], 0)


def test_a_link_to_itself_that_cannot_be_a_module_is_left_alone(tmp_path):
    d = module_dir(tmp_path)
    (d / "notes.md").symlink_to("notes.md")
    assert co.run([d]) == ([], 0)


def test_a_link_to_itself_with_a_module_like_name_is_reported(tmp_path):
    d = module_dir(tmp_path)
    (d / "payments.yaml").symlink_to("payments.yaml")
    findings, code = co.run([d])
    assert code == 2 and "payments.yaml" in findings[0]["message"]


def test_a_linked_directory_that_is_not_there_is_reported(tmp_path):
    d = module_dir(tmp_path)
    (d / "shared").symlink_to(tmp_path / "not-checked-out", target_is_directory=True)
    findings, code = co.run([d])
    assert code == 2 and "shared" in findings[0]["message"] and "symbolic link" in findings[0]["message"]


not_root = pytest.mark.skipif(hasattr(os, "geteuid") and os.geteuid() == 0, reason="root can read anything")


@not_root
def test_a_directory_that_cannot_be_listed_is_reported(tmp_path):
    d = module_dir(tmp_path)
    locked = d / "payments"
    locked.mkdir()
    (locked / "payments.ontology.yaml").write_text("broken: [\n", encoding="utf-8")
    locked.chmod(0o000)
    try:
        findings, code = co.run([d])
    finally:
        locked.chmod(0o755)
    assert code == 2 and any("payments" in f["message"] and "could not be read" in f["message"] for f in findings)


@not_root
def test_a_directory_that_can_be_listed_but_not_entered_does_not_crash(tmp_path):
    d = module_dir(tmp_path)
    docs = d / "docs"
    docs.mkdir()
    (docs / "README.md").write_text("hi", encoding="utf-8")
    docs.chmod(0o644)
    try:
        findings, code = co.run([d])
    finally:
        docs.chmod(0o755)
    assert code in (0, 2) and rules_of(findings) <= {"ENG-001"}
