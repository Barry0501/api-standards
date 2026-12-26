"""Phase 3 of docs/roadmap.md, done when: "Add a field to Order" returns the right rules, terms and actions; a stale
graph is refused.

Run: python3 -m pytest graph/
"""
import json
import shutil
from pathlib import Path

import pytest
import yaml

import graph

ROOT = Path(__file__).resolve().parent.parent
SAMPLE = ROOT / "ontology" / "examples" / "orders.ontology.yaml"


@pytest.fixture
def project(tmp_path):
    (tmp_path / "ontology").mkdir()
    shutil.copy(SAMPLE, tmp_path / "ontology" / "orders.ontology.yaml")
    return tmp_path


def second_module(name, permission="things.read", meaning="Read things"):
    return yaml.safe_dump({
        "ontology": 1, "layer": "module", "extends": "base",
        "module": {"code": "ABC", "name": name, "tenancy": "multi", "description": "Things."},
        "purposes": {}, "permissions": {permission: {"description": meaning}},
        "entities": {"Thing": {"description": "A thing.", "resource": "things", "deletion": "never",
                               "fields": {"label": {"type": "string", "class": "INTERNAL", "read_only": True}}}},
        "actions": {"ABC-ACT-001": {
            "name": "get_thing", "kind": "get", "entity": "Thing", "access": [{"permission": permission, "scope": "all"}],
            "output": ["id", "label"], "exposure": ["rest"], "auth": ["cookie"], "nfr": {"critical": False},
            "description": "Get a thing."}}})


def run(project, *args, capsys):
    code = graph.main([*args, "--ontology", str(project / "ontology"), "--graph", str(project / "graph.json")])
    out = capsys.readouterr()
    return code, out.out + out.err


def built(project, capsys):
    code, out = run(project, "build", capsys=capsys)
    assert code == 0, out
    return project


def ask(project, capsys, *args):
    code, out = run(project, "query", *args, "--format", "json", capsys=capsys)
    assert code == 0, out
    return json.loads(out)


def test_add_a_field_to_order_returns_the_actions_rules_and_terms(project, capsys):
    a = ask(built(project, capsys), capsys, "add-field", "Order", "--type", "money")
    # every action of Order, and no action of another entity
    assert [x["name"] for x in a["actions"]] == [
        "list_orders", "get_order", "create_order", "update_order", "replace_order", "delete_order", "cancel_order"]
    rules = {r["code"] for r in a["rules"]}
    assert {"DAT-001", "DAT-005", "DAT-008", "GEN-001", "GEN-002", "RES-006"} <= rules
    assert {"ONT-001", "ONT-005"} <= rules
    assert {"MTH-005", "COL-002"} <= {r["code"] for r in a["operation_rules"]}
    assert not rules & {"DAT-002", "DAT-006", "URL-001", "COL-002"}
    terms = {t["name"]: t for t in a["terms"]}
    assert {"Ontology", "Action", "Spec", "Generator", "Breaking change"} <= set(terms)
    assert terms["Spec"]["avoid"]


def test_the_actions_say_where_the_field_could_go(project, capsys):
    a = ask(built(project, capsys), capsys, "add-field", "Order")
    places = {x["name"]: x["places"] for x in a["actions"]}
    assert places["create_order"] == ["input", "output"]
    assert places["cancel_order"] == ["input", "output"]
    assert places["delete_order"] == []
    assert places["list_orders"] == ["output", "filters", "sort"]


def test_a_field_of_an_embedded_entity_reaches_the_actions_of_its_parent(project, capsys):
    a = ask(built(project, capsys), capsys, "add-field", "OrderItem")
    assert "create_order" in {x["name"] for x in a["actions"]}


def test_what_is_not_linked_is_said(project, capsys):
    a = ask(built(project, capsys), capsys, "add-field", "Order")
    assert "API-08" in {r["code"] for r in a["rules"]} and a["rules_not_linked"] == []
    assert any("type" in n for n in a["notes"])


@pytest.mark.parametrize("name", ["order", "Orders", "Ordr"])
def test_a_similar_name_is_not_a_match(project, capsys, name):
    code, out = run(built(project, capsys), "query", "add-field", name, capsys=capsys)
    assert code == 2 and "Order" in out


def test_without_a_graph_there_is_no_answer(project, capsys):
    code, out = run(project, "query", "add-field", "Order", capsys=capsys)
    assert code == 2 and "build" in out


@pytest.mark.parametrize("change", ["edit", "add", "remove", "hand-edit"])
def test_a_stale_graph_is_refused(project, capsys, change):
    built(project, capsys)
    module = project / "ontology" / "orders.ontology.yaml"
    if change == "edit":
        module.write_text(module.read_text().replace("Get one order.", "Get an order."))
    elif change == "add":
        (project / "ontology" / "abc.ontology.yaml").write_text(second_module("abc"))
    elif change == "remove":
        module.rename(project / "ontology" / "o2.ontology.yaml")
    else:
        g = project / "graph.json"
        g.write_text(g.read_text().replace("list_orders", "list_order"))
    code, out = run(project, "query", "add-field", "Order", capsys=capsys)
    assert code == 2 and "stale or was edited" in out, out


def test_a_broken_ontology_builds_nothing(project, capsys):
    module = project / "ontology" / "orders.ontology.yaml"
    module.write_text(module.read_text().replace("entity: Order", "entity: Nothing", 1))
    code, out = run(project, "build", capsys=capsys)
    assert code == 1 and "ONT-" in out and not (project / "graph.json").exists()


def test_two_builds_give_the_same_bytes_and_hold_no_machine_path(project, capsys):
    built(project, capsys)
    first = (project / "graph.json").read_bytes()
    built(project, capsys)
    assert (project / "graph.json").read_bytes() == first
    assert str(project).encode() not in first and str(ROOT).encode() not in first


def test_every_edge_ends_at_a_node_and_the_repo_has_no_broken_link(project, capsys):
    g = json.loads((built(project, capsys) / "graph.json").read_text())
    assert not [e for e in g["edges"] if e[0] not in g["nodes"] or e[2] not in g["nodes"]]
    code, out = run(project, "lint", capsys=capsys)
    assert code == 0, out
    assert "not linked" in out  # the framework criteria have no applies_to: reported, not hidden


def test_lint_fails_on_a_term_the_query_relies_on_that_is_gone(project, capsys, monkeypatch):
    monkeypatch.setattr(graph, "TERMS", [*graph.TERMS, "No such term"])
    built(project, capsys)
    code, out = run(project, "lint", capsys=capsys)
    assert code == 1 and "No such term" in out


def places(project, capsys, *args):
    return {x["name"]: x["places"] for x in ask(project, capsys, "add-field", *args)["actions"]}


def test_an_embedded_field_goes_only_where_the_entity_that_holds_it_is_sent_or_returned(project, capsys):
    p = places(built(project, capsys), capsys, "OrderItem")
    assert p["list_orders"] == ["output"]              # filters and sort name only the action entity's own fields
    assert p["update_order"] == ["output"]             # its input is [note]: no items
    assert p["create_order"] == ["input", "output"]


@pytest.mark.parametrize("fclass, gone", [("SECRET", {"output", "filters", "sort"}), ("PII", {"filters", "sort"})])
def test_a_class_takes_away_the_places_the_checker_refuses(project, capsys, fclass, gone):
    p = places(built(project, capsys), capsys, "Order", "--class", fclass)
    assert not gone & {x for v in p.values() for x in v}
    assert "input" in p["create_order"]


def test_a_list_of_money_keeps_the_money_rules(project, capsys):
    built(project, capsys)
    for args in (["--type", "list", "--of", "money"], ["--type", "list"]):
        a = ask(project, capsys, "add-field", "Order", *args)
        assert "DAT-005" in {r["code"] for r in a["rules"]}, args


def test_a_summary_takes_filters_and_returns_its_own_entity(project, capsys):
    module = project / "ontology" / "orders.ontology.yaml"
    m = yaml.safe_load(module.read_text())
    m["entities"]["OrderStats"] = {"description": "Counts.", "embedded": True, "role": "output",
                                   "fields": {"order_count": {"type": "integer", "class": "INTERNAL"}}}
    m["actions"]["ORD-ACT-011"] = {
        "name": "order_stats", "kind": "summary", "verb": "stats", "entity": "Order", "returns": "OrderStats",
        "access": [{"permission": "orders.read", "scope": "all"}], "filters": ["status"], "exposure": ["rest"],
        "auth": ["cookie"], "nfr": {"critical": False}, "description": "Count orders."}
    module.write_text(yaml.safe_dump(m, sort_keys=False))
    built(project, capsys)
    assert places(project, capsys, "Order")["order_stats"] == ["filters"]
    assert places(project, capsys, "OrderStats") == {"order_stats": ["output"]}


def test_two_modules_keep_their_own_permissions(project, capsys):
    (project / "ontology" / "abc.ontology.yaml").write_text(second_module("abc", "orders.read", "OTHER MEANING"))
    g = json.loads((built(project, capsys) / "graph.json").read_text())
    assert g["nodes"]["permission:abc/orders.read"]["description"] == "OTHER MEANING"
    assert "tenant" in g["nodes"]["permission:orders/orders.read"]["description"]


def test_two_modules_with_one_name_build_nothing(project, capsys):
    (project / "ontology" / "abc.ontology.yaml").write_text(second_module("orders"))
    code, out = run(project, "build", capsys=capsys)
    assert code != 0 and "module:orders" in out and not (project / "graph.json").exists()


def codes(answer, key="rules"):
    return {r["code"] for r in answer[key]}


def test_add_an_action_selects_the_rules_of_its_kind(project, capsys):
    built(project, capsys)
    a = ask(project, capsys, "add-action", "Order", "--kind", "command", "--critical")
    assert {"URL-007", "HDR-004", "HDR-005", "HDR-003", "API-02", "REL-002", "ONT-008"} <= codes(a)
    assert not codes(a) & {"COL-001", "MTH-003", "MTH-006"}
    assert "cancel_order" in {x["name"] for x in a["existing_actions"]}
    a = ask(project, capsys, "add-action", "Order", "--kind", "list", "--public")
    assert {"COL-001", "COL-002", "COL-003"} <= codes(a)
    assert not codes(a) & {"HDR-004", "REL-002", "HDR-006"}


def test_add_an_entity_shows_the_names_already_taken(project, capsys):
    a = ask(built(project, capsys), capsys, "add-entity", "Invoice", "--module", "orders")
    assert {"Order", "OrderItem", "Report"} <= set(a["existing_entities"])
    assert {"URL-002", "URL-003", "ONT-002", "DAT-001", "REL-002"} <= codes(a)


@pytest.mark.parametrize("args", [["add-action", "Order", "--kind", "lists"], ["add-entity", "Order", "--module", "orders"],
                                  ["add-entity", "Invoice", "--module", "order"]])
def test_a_wrong_name_gets_no_answer(project, capsys, args):
    code, out = run(built(project, capsys), "query", *args, capsys=capsys)
    assert code == 2, out


def test_the_framework_criteria_are_linked_and_engine_rules_are_not_about_an_api(project, capsys):
    code, out = run(built(project, capsys), "lint", capsys=capsys)
    assert code == 0 and "rule:API-" not in out and "rule:ENG-" not in out, out


def service_with_rules(project):
    d = project / "standards" / "project"
    d.mkdir(parents=True)
    (d / "rules.md").write_text("## ACM-001\nMoney.\n\n## ACM-002\nSorting.\n")
    (d / "registry.yaml").write_text(
        "version: 1\nrules:\n"
        '  ACM-001: { group: 2, scan: AI, title: "Money is in VND", applies_to: ["field:money"] }\n'
        '  ACM-002: { group: 2, scan: AI, title: "A list states its sort" }\n')
    (project / "api-standards").mkdir()
    (project / "api-standards" / "config.yaml").write_text(
        "version: 2\nstandards_version: v1.10.0\nontology: { dir: ontology }\nproject_rules:\n  prefix: ACM\n  dir: standards/project\n"
        "  doc: standards/project/rules.md\n  registry: standards/project/registry.yaml\n")
    return d


def in_service(project, capsys, *args):
    code = graph.main([*args, "--service", str(project), "--graph", str(project / "graph.json")])
    out = capsys.readouterr()
    return code, out.out + out.err


def test_project_rules_are_in_the_answer_and_a_change_to_them_makes_the_graph_stale(project, capsys):
    d = service_with_rules(project)
    code, out = in_service(project, capsys, "build")
    assert code == 0, out
    code, out = in_service(project, capsys, "query", "add-field", "Order", "--type", "money", "--format", "json")
    assert code == 0, out
    a = json.loads(out)
    assert "ACM-001" in codes(a) and "ACM-002" in codes(a, "rules_not_linked")
    (d / "registry.yaml").write_text((d / "registry.yaml").read_text().replace("in VND", "in USD"))
    code, out = in_service(project, capsys, "query", "add-field", "Order")
    assert code == 2 and "stale" in out, out


def test_a_project_rule_with_an_unknown_target_is_refused(project, capsys):
    d = service_with_rules(project)
    (d / "registry.yaml").write_text((d / "registry.yaml").read_text().replace("field:money", "money"))
    code, out = in_service(project, capsys, "build")
    assert code == 2 and "money" in out, out


def scoped(project, capsys, scope, *args):
    d = service_with_rules(project)
    (d / "registry.yaml").write_text((d / "registry.yaml").read_text().replace(
        'applies_to: ["field:money"] }', f'applies_to: ["field:money"], entities: {scope} }}').replace(
        '"A list states its sort" }', f'"A list states its sort", entities: {scope} }}'))
    code, out = in_service(project, capsys, "build")
    assert code == 0, out
    code, out = in_service(project, capsys, "query", *args, "--format", "json")
    assert code == 0, out
    return json.loads(out)


MONEY = ["add-field", "Order", "--type", "money"]


@pytest.mark.parametrize("args", [MONEY, ["add-action", "Order", "--kind", "get"]])
def test_a_rule_about_another_entity_is_left_out_and_named(project, capsys, args):
    a = scoped(project, capsys, "[Report]", *args)
    assert a["left_out"] == ["ACM-001", "ACM-002"]
    assert not {"ACM-001", "ACM-002"} & (codes(a) | codes(a, "rules_not_linked"))


def test_a_new_entity_gets_no_rule_about_the_others(project, capsys):
    a = scoped(project, capsys, "[Order]", "add-entity", "Coupon", "--module", "orders")
    assert a["left_out"] == ["ACM-001", "ACM-002"]


@pytest.mark.parametrize("scope", ["[Order]", "[Report, Order]", "[Oder]", "[Report, Coupon]"])
def test_a_rule_that_names_the_entity_or_an_unknown_one_stays(project, capsys, scope):
    a = scoped(project, capsys, scope, *MONEY)
    assert a["left_out"] == [] and "ACM-001" in codes(a) and "ACM-002" in codes(a, "rules_not_linked")


def test_a_rule_about_the_parent_reaches_a_question_about_its_embedded_entity(project, capsys):
    module = yaml.safe_load((project / "ontology" / "orders.ontology.yaml").read_text())
    child = next(n for n, e in module["entities"].items() if e.get("embedded"))
    parent = next(n for n, e in module["entities"].items()
                  if any(f.get("of") == child for f in e["fields"].values()))
    a = scoped(project, capsys, f"[{parent}]", "add-field", child)
    assert "ACM-001" in codes(a)


@pytest.fixture
def with_value_objects(project):
    """OrderLine is sent through the `of` of an input entry only; SalesSummary is returned by a summary of Order."""
    path = project / "ontology" / "orders.ontology.yaml"
    m = yaml.safe_load(path.read_text())
    m["entities"]["OrderLine"] = {"description": "A line sent.", "embedded": True, "role": "input",
                                  "fields": {"label": {"type": "string", "class": "INTERNAL", "max_length": 100}}}
    m["entities"]["SalesSummary"] = {"description": "A total.", "embedded": True, "role": "output",
                                     "fields": {"order_count": {"type": "integer", "class": "INTERNAL", "read_only": True}}}
    order = m["entities"]["Order"]["fields"]
    line = next(n for n, f in order.items() if f.get("of"))
    create = next(a for a in m["actions"].values() if a["name"] == "create_order")
    create["input"] = [{"name": line, "of": "OrderLine"} if (e if isinstance(e, str) else e["name"]) == line else e
                       for e in create["input"]]
    other = next(a for a in m["actions"].values() if a["name"] == "get_order")
    m["actions"]["ORD-ACT-099"] = {"name": "sales_figures", "kind": "summary", "verb": "figures", "entity": "Order",
                                   "access": other["access"], "returns": "SalesSummary", "exposure": ["rest"],
                                   "auth": other["auth"], "nfr": {"critical": False}, "description": "Totals."}
    path.write_text(yaml.safe_dump(m, sort_keys=False))
    return project


@pytest.mark.parametrize("scope, args", [
    ("[OrderLine]", ["add-field", "Report", "--type", "list", "--of", "OrderLine"]),
    ("[OrderItem]", ["add-field", "Report", "--type", "object"]),
    ("[OrderItem]", ["add-field", "Report"]),
    ("[OrderLine]", ["add-action", "Order", "--kind", "create"]),
    ("[OrderLine]", ["add-action", "Order", "--kind", "get"]),
    ("[SalesSummary]", ["add-action", "Order", "--kind", "summary"]),
])
def test_a_rule_about_a_value_object_the_change_may_hold_stays(with_value_objects, capsys, scope, args):
    a = scoped(with_value_objects, capsys, scope, *args)
    assert a["left_out"] == []


def test_lint_says_a_name_no_module_declares(project, capsys):
    scoped(project, capsys, "[Oder]", *MONEY)
    code, out = in_service(project, capsys, "lint")
    assert code == 0 and "rule:ACM-001: entities names Oder" in out, out


@pytest.mark.parametrize("bad", ["Order", "[]", "[order]", "[1]"])
def test_a_malformed_scope_is_refused(project, capsys, bad):
    d = service_with_rules(project)
    (d / "registry.yaml").write_text((d / "registry.yaml").read_text().replace(
        'applies_to: ["field:money"] }', f'entities: {bad} }}'))
    code, out = in_service(project, capsys, "build")
    assert code == 2 and "entities" in out, out


def test_add_action_counts_the_fields_of_embedded_entities(project, capsys):
    module = project / "ontology" / "orders.ontology.yaml"
    m = yaml.safe_load(module.read_text())
    del m["entities"]["Order"]["fields"]["total_amount"]
    for a in m["actions"].values():
        if "output" in a:
            a["output"] = [n for n in a["output"] if n != "total_amount"]
    module.write_text(yaml.safe_dump(m, sort_keys=False))
    a = ask(built(project, capsys), capsys, "add-action", "Order", "--kind", "get")
    assert "DAT-005" in codes(a)


@pytest.mark.parametrize("args", [["Report", "--kind", "delete"], ["Order", "--kind", "get", "--critical"]])
def test_an_action_the_checker_refuses_gets_no_answer(project, capsys, args):
    code, out = run(built(project, capsys), "query", "add-action", *args, capsys=capsys)
    assert code == 2, out


def test_a_rule_no_change_selects_is_still_listed(project, capsys):
    a = ask(built(project, capsys), capsys, "add-action", "Order", "--kind", "job")
    assert {"REL-007", "API-16"} <= codes(a, "code_rules")


def test_a_wrong_service_path_is_not_a_service_without_rules(project, capsys):
    code = graph.main(["build", "--service", str(project / "nowhere"), "--ontology", str(project / "ontology"),
                       "--graph", str(project / "graph.json")])
    assert code == 2 and not (project / "graph.json").exists()


def test_a_service_keeps_the_graph_with_its_other_output(project, capsys):
    service_with_rules(project)
    code = graph.main(["build", "--service", str(project)])
    assert code == 0 and (project / "api-standards" / "out" / "graph.json").is_file()


def test_a_service_s_naming_settings_apply_to_its_ontology(project, capsys):
    (project / "ontology" / "things.ontology.yaml").write_text(
        second_module("things").replace("resource: things", "resource: equipment"))
    config = project / "api-standards" / "config.yaml"
    config.parent.mkdir()
    base = "version: 2\nstandards_version: v1.10.0\nontology: { dir: ontology }\n"
    config.write_text(base)
    code, out = run(project, "build", "--service", str(project), capsys=capsys)
    assert code == 1 and "URL-003" in out, out
    config.write_text(base + "plural_allowlist: [equipment]\n")
    code, out = run(project, "build", "--service", str(project), capsys=capsys)
    assert code == 0, out
