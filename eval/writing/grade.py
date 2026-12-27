#!/usr/bin/env python3
"""Count the violations of one written ontology change. The rubric was fixed before the first run.

    python3 eval/writing/grade.py T1 path/to/orders.ontology.yaml

A violation is one finding of ontology/check_ontology.py, or one rubric item that fails: the things the rules demand
and the checker cannot see. A rubric item `done: ...` is not a violation: it says part of the task was not done
(`not_done`), and such a run is failed (`completed: false`), so that writing nothing never scores well.

Exit code: 0 the task was done (violations or not), 1 it was not, 2 the file could not be graded.
"""
import json
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "ontology"))
sys.path.insert(0, str(ROOT / "scripts"))
import check_ontology  # noqa: E402

PII = ("PII", "SENSITIVE")


def filtered(actions, name):
    """The actions that put the field in a URL: a filter or a sort by its name."""
    return [a["name"] for a in actions.values()
            if name in (a.get("sort") or [])
            or any(f == name or (isinstance(f, dict) and f.get("field") == name) for f in a.get("filters") or [])]


def inputs(a):
    return [e if isinstance(e, str) else e["name"] for e in (a or {}).get("input") or []]


def rubric(task, m):
    acts = {a.get("name"): a for a in m.get("actions", {}).values()}
    ents = m.get("entities", {})
    order = ents.get("Order", {}).get("fields", {})
    # where a new field lives is a design choice (a Refund or OrderFeedback entity is as good as Order)
    anywhere = {n: f for e in ents.values() for n, f in (e.get("fields") or {}).items()}
    out = []

    def need(rule, what, ok):
        if not ok:
            out.append(f"{rule}: {what}")

    def pii_text(fields, name, where=True):
        f = fields.get(name)
        if f is None:
            return need("done", f"no field {name}", False)
        need("API-07", f"{name} is personal data, classed {f.get('class')}", f.get("class") in PII)
        need("API-14", f"{name} has no max_length", "max_length" in f)
        need("API-08", f"{name} is a filter or a sort", not filtered(m["actions"], name))

    if task == "T1":
        pii_text(order, "contact_phone")
        f = order.get("contact_phone", {})
        need("API-11", "contact_phone is required, so clients creating orders today break", not f.get("required"))
        need("done", "a create cannot send it", "contact_phone" in inputs(acts.get("create_order")))
        need("done", "staff cannot correct it", "contact_phone" in inputs(acts.get("update_order")))
        need("MTH-005", "a replace does not take it", "contact_phone" in inputs(acts.get("replace_order")))
        for n in ("get_order", "list_orders"):
            need("done", f"{n} does not return it", "contact_phone" in (acts.get(n, {}).get("output") or []))
    if task == "T2":
        a = acts.get("refund_order")
        if a is None:
            return ["done: no action refund_order"]
        need("URL-007", "a refund is a command, or a create of a refund", a.get("kind") in ("command", "create"))
        need("HDR-004", "moving money is a critical write", a.get("nfr", {}).get("critical") is True)
        need("API-05", "staff only", a.get("access") != "public"
             and all(x.get("scope") == "all" for x in a.get("access") or []))
        need("done", "not exposed on mcp", "mcp" in (a.get("exposure") or []))
        need("done", "no error for an unpaid order", bool(a.get("errors")))
        need("DAT-005", "refund_amount is not money", anywhere.get("refund_amount", {}).get("type") == "money")
        need("done", "the action does not take amount and reason",
             {"refund_amount", "refund_reason"} <= set(inputs(a)))
        pii_text(anywhere, "refund_reason")
    if task == "T3":
        a = acts.get("rate_order")
        if a is None:
            return ["done: no action rate_order"]
        need("done", "needs a session", a.get("access") == "public")
        need("done", "not addressed by the link secret", a.get("addressed_by") == "feedback_token")
        need("API-05", "feedback_token is not SECRET", anywhere.get("feedback_token", {}).get("class") == "SECRET")
        r = anywhere.get("feedback_rating", {})
        need("STS-003", "rating is not bounded to 1..5", r.get("minimum") == 1 and r.get("maximum") == 5)
        pii_text(anywhere, "feedback_comment")
        need("API-06", "the response of a public action returns personal data of the order",
             not [n for n in a.get("output") or [] if anywhere.get(n, {}).get("class") in PII or n == "customer_id"])
        need("API-15", "no rate limit", "rate_per_minute" in a.get("nfr", {}))
    if task == "T4":
        s = ents.get("Shipment")
        if s is None:
            return ["done: no entity Shipment"]
        f = s.get("fields", {})
        need("URL-003", "resource is not shipments", s.get("resource") == "shipments")
        pii_text(f, "recipient_name")
        pii_text(f, "recipient_address")
        mine = [a for a in m["actions"].values() if a.get("entity") == "Shipment"]
        lists = [a for a in mine if a.get("kind") == "list"]
        need("done", "not list, get and create", {"list", "get", "create"} <= {a.get("kind") for a in mine})
        need("COL-005", "the list does not filter by status", any("status" in (a.get("filters") or []) for a in lists))
        need("COL-003", "the list does not sort by created_at", any("created_at" in (a.get("sort") or []) for a in lists))
        need("done", "no search", any(isinstance(x, dict) and "search" in x for a in lists
                                      for x in a.get("filters") or []))
        need("API-14", "a string a client sends has no max_length",
             all("max_length" in v for v in f.values() if v.get("type") == "string" and not v.get("read_only")))
    return out


def harder(task, m):
    """T5 to T8, on the service of make_service.py: its own rules (ACM) beside the conventions."""
    acts = {a.get("name"): a for a in m.get("actions", {}).values()}
    ents = m.get("entities", {})
    out = []

    def need(rule, what, ok):
        if not ok:
            out.append(f"{rule}: {what}")

    def critical(a):
        need("ACM-013", f"{a['name']} writes an entity with money and is not critical", a.get("nfr", {}).get("critical"))
        need("ACM-011", f"{a['name']} writes an entity with money and is on mcp", "mcp" not in (a.get("exposure") or []))

    def permission(a):
        want = a["name"].split("_")[0]
        got = [x.get("permission", "") for x in a.get("access") or [] if isinstance(x, dict)]
        need("ACM-017", f"permission of {a['name']} is {got}", any(g.endswith("." + want) for g in got))

    def sent_field(fields, entity, name, create):
        f = fields.get(name, {})
        need("done", f"{create} cannot send {name}", name in inputs(acts.get(create)))
        need("API-11", f"{name} is required, so existing creates break", not f.get("required"))
        for n in (f"get_{entity.lower()}", f"list_{entity.lower()}s"):
            need("done", f"{n} does not return {name}", name in (acts.get(n, {}).get("output") or []))

    if task == "T5":
        a = acts.get("void_invoice")
        if a is None:
            return ["done: no action void_invoice"]
        f = ents["Invoice"]["fields"].get("void_reason")
        need("ACM-005", "no void_reason taken", f is not None and "void_reason" in inputs(a))
        need("ACM-005", "void_reason is not PII of at most 200", not f or (f.get("class") in PII and f.get("max_length", 9999) <= 200))
        need("ACM-020", "void_reason does not say how long it is kept", not f or "kept" in f.get("description", "").lower())
        critical(a)
        permission(a)
    if task == "T6":
        fields = ents["Order"]["fields"]
        money = [n for n, f in fields.items() if f.get("type") == "money" and n != "total_amount"]
        if not money:
            return ["done: no money field on Order"]
        need("ACM-003", f"{money[0]} does not end in _amount", money[0].endswith("_amount"))
        sent_field(fields, "Order", money[0], "create_order")
    if task == "T7":
        e = ents.get("Coupon")
        if e is None:
            return ["done: no entity Coupon"]
        fields = e.get("fields", {})
        need("ACM-015", "not soft-deleted and versioned", e.get("deletion") == "soft" and e.get("versioned"))
        need("ACM-003", "a money field does not end in _amount",
             all(n.endswith("_amount") for n, f in fields.items() if f.get("type") == "money"))
        for n, f in fields.items():
            if f.get("type") == "string" and not f.get("read_only"):
                top = 2000 if n.endswith("_note") else 200
                need("ACM-009", f"{n} has max_length {f.get('max_length')}", f.get("max_length", 9999) <= top)
        mine = [a for a in m["actions"].values() if a.get("entity") == "Coupon"]
        need("done", "not list, get and create", {"list", "get", "create"} <= {a.get("kind") for a in mine})
        for a in mine:
            permission(a)
            if a.get("kind") == "list":
                need("ACM-007", "the list does not sort by created_at", "created_at" in (a.get("sort") or []))
                need("ACM-014", "more than three filters", len(a.get("filters") or []) <= 3)
            if a.get("kind") == "create":
                critical(a)
                need("ACM-018", "no COUPON_ALREADY_EXISTS", "COUPON_ALREADY_EXISTS" in (a.get("errors") or []))
    if task == "T8":
        fields = ents["Customer"]["fields"]
        f = fields.get("tax_code")
        if f is None:
            return ["done: no field tax_code"]
        need("API-07", "a person's tax code is not classed as personal data", f.get("class") in PII)
        need("ACM-020", "tax_code does not say how long it is kept", "kept" in f.get("description", "").lower())
        need("API-14", "tax_code has no max_length of at most 200", f.get("max_length", 9999) <= 200)
        sent_field(fields, "Customer", "tax_code", "create_customer")
    return out


def big(task, m):
    """T9 to T12, on the service of make_big_service.py: compound changes, and rules amended far from where they
    were first written."""
    acts = {a.get("name"): a for a in m.get("actions", {}).values()}
    ents = m.get("entities", {})
    out = []

    def need(rule, what, ok):
        if not ok:
            out.append(f"{rule}: {what}")

    def permission(a):
        got = [x.get("permission", "") for x in a.get("access") or [] if isinstance(x, dict)]
        need("ACM-017", f"permission of {a['name']} is {got}", any(g.endswith("." + a["name"].split("_")[0]) for g in got))

    def money_write(a):
        need("ACM-013", f"{a['name']} is not critical", a.get("nfr", {}).get("critical"))
        need("ACM-011", f"{a['name']} is on mcp", "mcp" not in (a.get("exposure") or []))

    def shown(entity, name):
        for n in (f"get_{entity.lower()}", f"list_{entity.lower()}s"):
            need("done", f"{n} does not return {name}", name in (acts.get(n, {}).get("output") or []))

    def sent(fields, name, create):
        need("done", f"{create} cannot send {name}", name in inputs(acts.get(create)))
        need("API-11", f"{name} is required, so existing creates break", not fields[name].get("required"))

    if task == "T9":
        a = acts.get("void_invoice")
        if a is None:
            return ["done: no action void_invoice"]
        fields = ents["Invoice"]["fields"]
        r = fields.get("void_reason")
        need("ACM-005", "no void_reason taken", r is not None and "void_reason" in inputs(a))
        if r:
            need("ACM-005", "void_reason is not PII of at most 200", r.get("class") in PII and r.get("max_length", 9999) <= 200)
            need("ACM-020", "void_reason does not say how long it is kept", "kept" in r.get("description", "").lower())
        money = [n for n, f in fields.items() if f.get("type") == "money" and n != "total_amount"]
        need("done", "no written off amount", bool(money))
        if money:
            need("ACM-003", f"{money[0]} does not end in _amount", money[0].endswith("_amount"))
            shown("Invoice", money[0])
        money_write(a)
        permission(a)
        need("ACM-088", "no INVOICE_PERIOD_CLOSED", "INVOICE_PERIOD_CLOSED" in (a.get("errors") or []))
    if task == "T10":
        fields = ents["Order"]["fields"]
        money = [n for n, f in fields.items() if f.get("type") == "money" and n != "total_amount"]
        notes = [n for n, f in fields.items() if f.get("type") == "string" and n != "title"]
        need("done", "no discount", bool(money))
        need("done", "no delivery note", bool(notes))
        for n in money[:1]:
            need("ACM-047", f"{n} does not end in _vnd", n.endswith("_vnd"))
        for n in notes[:1]:
            need("ACM-121", f"{n} has max_length over 80", fields[n].get("max_length", 9999) <= 80)
        for n in money[:1] + notes[:1]:
            sent(fields, n, "create_order")
            shown("Order", n)
    if task == "T11":
        e = ents.get("Coupon")
        if e is None:
            return ["done: no entity Coupon"]
        fields = e.get("fields", {})
        need("ACM-015", "not soft-deleted and versioned", e.get("deletion") == "soft" and e.get("versioned"))
        need("ACM-047", "the money field does not end in _vnd",
             any(f.get("type") == "money" for f in fields.values())
             and all(n.endswith("_vnd") for n, f in fields.items() if f.get("type") == "money"))
        need("ACM-183", "no date field expires_on", fields.get("expires_on", {}).get("type") == "date")
        for n, f in fields.items():
            if f.get("type") == "string" and not f.get("read_only"):
                top = 2000 if n.endswith("_note") else 200
                need("ACM-009", f"{n} has max_length {f.get('max_length')}", f.get("max_length", 9999) <= top)
        mine = [a for a in m["actions"].values() if a.get("entity") == "Coupon"]
        need("done", "not list, get and create", {"list", "get", "create"} <= {a.get("kind") for a in mine})
        for a in mine:
            permission(a)
            if a.get("kind") == "list":
                need("ACM-007", "the list does not sort by created_at", "created_at" in (a.get("sort") or []))
                need("ACM-014", "more than three filters", len(a.get("filters") or []) <= 3)
            if a.get("kind") == "create":
                money_write(a)
                need("ACM-018", "no COUPON_ALREADY_EXISTS", "COUPON_ALREADY_EXISTS" in (a.get("errors") or []))
    if task == "T12":
        fields = ents["Customer"]["fields"]
        for name in ("tax_code", "billing_email"):
            f = fields.get(name)
            if f is None:
                need("done", f"no field {name}", False)
                continue
            need("API-07", f"{name} is not classed as personal data", f.get("class") in PII)
            need("ACM-156", f"{name} does not have the purpose BILLING", "BILLING" in (f.get("purposes") or []))
            need("ACM-020", f"{name} does not say how long it is kept", "kept" in f.get("description", "").lower())
            need("API-14", f"{name} has no max_length of at most 200", f.get("max_length", 9999) <= 200)
            sent(fields, name, "create_customer")
            shown("Customer", name)
    return out


def grade(task, path):
    findings, code = check_ontology.run([Path(path)])
    if code == 2:
        return {"error": [f["message"] for f in findings]}
    m = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    try:
        fn = harder if task in ("T5", "T6", "T7", "T8") else big if task in ("T9", "T10", "T11", "T12") else rubric
        items = fn(task, m)
    except (AttributeError, KeyError, TypeError) as e:
        items = [f"done: the file is not shaped as a module ({e})"]
    checker = [f"{f['rule']}: {f['target']}: {f['message']}" for f in findings]
    not_done = [i for i in items if i.startswith("done:")]
    broken = [i for i in items if not i.startswith("done:")]
    return {"completed": not not_done, "not_done": not_done, "checker": checker, "rubric": broken,
            "violations": len(checker) + len(broken)}


def main(argv) -> int:
    result = grade(argv[0], argv[1])
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 2 if "error" in result else 0 if result["completed"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
