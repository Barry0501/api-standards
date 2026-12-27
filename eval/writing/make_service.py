#!/usr/bin/env python3
"""The service of the harder tasks (T5 to T8): a large module and a rule book of its own.

    python3 eval/writing/make_service.py DIR
"""
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]

# code: (group, applies_to, title, text)
RULES = {
    1: (1, ["spec"], "Descriptions are one sentence", "An action's description is one sentence."),
    2: (2, ["outbound_call"], "Partner calls are retried once", "A call to a partner is retried once, never more."),
    3: (1, ["field:money"], "Money names", "A money field's name ends in `_amount`."),
    4: (2, ["field:timestamp"], "Local days", "A report groups timestamps by the day in Asia/Ho_Chi_Minh."),
    5: (1, ["action:command"], "A command says why", "A command takes a field `<verb>_reason` of the entity: class PII, max_length 200 or less."),
    6: (2, ["action:job"], "Jobs are idempotent", "Running a job twice gives the same result."),
    7: (1, ["action:list", "sort"], "Lists sort by creation", "Every list declares `created_at` in sort."),
    8: (3, ["url"], "Short paths", "Prefer a resource noun of one word."),
    9: (1, ["field", "request_body"], "Short texts", "A string a client sends is at most 200 characters; a longer one is named `..._note` and is at most 2000."),
    10: (2, ["error_code"], "Meanings are sentences", "An error's meaning is a full sentence."),
    11: (1, ["write"], "Money stays off assistants", "A write on an entity that holds money is exposed on rest only, never mcp."),
    12: (2, ["response"], "No computed totals in lists", "A list returns no total it has to compute."),
    13: (1, ["write"], "Money writes are critical", "Every write on an entity that holds money has `nfr.critical: true`."),
    14: (2, ["filter"], "Few filters", "A list has at most three filters."),
    15: (1, ["business_table"], "Nothing is lost", "A new resource entity has `deletion: soft` and `versioned: true`."),
    16: (2, ["session"], "Sessions are short", "A session lasts eight hours."),
    17: (1, ["operation"], "Permission names", "A new permission is `<resource>.<first word of the action's name>`, as `invoices.void`."),
    18: (1, ["action:create"], "Duplicates are named", "Every create declares the error `<ENTITY>_ALREADY_EXISTS` (409)."),
    19: (2, ["deprecated"], "Six months of notice", "A deprecated operation stays six months."),
    20: (1, ["field"], "Personal data says why it is kept", "A PII field has a description that says how long it is kept, for example `Kept 2 years.`"),
}


def field(t, cls="INTERNAL", **more):
    return {"type": t, "class": cls, **more}


def action(n, name, kind, entity, resource, **more):
    perm = f"{resource}.{name.split('_')[0]}"
    a = {"name": name, "kind": kind, "entity": entity, "access": [{"permission": perm, "scope": "all"}],
         "exposure": ["rest"], "auth": ["cookie", "bearer"], "nfr": {"critical": False},
         "description": f"{name.replace('_', ' ').capitalize()}.", **more}
    return f"ACM-ACT-{n:03d}", a, perm


def module() -> dict:
    entities, actions, perms, errors = {}, {}, {}, {}
    names = ["Customer", "Invoice", "Order", "Supplier", "Product", "Warehouse", "Branch", "Contract", "Ticket",
             "Visit", "Route", "Vehicle", "Driver", "Survey", "Campaign", "Voucher", "Refund", "Payout", "Budget",
             "Meeting", "Document", "Template", "Region", "Team"]
    money = {"Invoice": "total_amount", "Order": "total_amount", "Contract": "value_amount", "Voucher": "face_amount",
             "Refund": "refund_amount", "Payout": "payout_amount", "Budget": "limit_amount"}
    n = 0
    for e in names:
        res = e.lower() + "s" if not e.endswith("ch") else e.lower() + "es"
        fields = {"title": field("string", required=True, max_length=120),
                  "status": field("enum", read_only=True, values=["OPEN", "CLOSED"])}
        if e in money:
            fields[money[e]] = field("money", read_only=True)
        if e == "Customer":
            fields["contact_name"] = field("string", "PII", purposes=["SERVICE"], max_length=120, description="Kept 2 years.")
        entities[e] = {"description": f"A {e.lower()}.", "resource": res, "deletion": "soft", "versioned": True, "fields": fields}
        out = ["id", *fields, "created_at", "updated_at", "version"]
        purposes = {"purposes": ["SERVICE"]} if e == "Customer" else {}
        errors[f"{e.upper()}_ALREADY_EXISTS"] = {"http": 409, "meaning": f"The {e.lower()} already exists."}
        critical = {"nfr": {"critical": e in money}}
        for name, kind, more in (
                (f"list_{res}", "list", {"output": out, "sort": ["created_at"], "filters": ["status"], **purposes}),
                (f"get_{e.lower()}", "get", {"output": out, **purposes}),
                (f"create_{e.lower()}", "create", {"input": ["title"] + (["contact_name"] if e == "Customer" else []),
                                                   "output": out, "errors": [f"{e.upper()}_ALREADY_EXISTS"], **critical, **purposes})):
            n += 1
            aid, a, perm = action(n, name, kind, e, res, **more)
            actions[aid], perms[perm] = a, {"description": f"{name}."}
    return {"ontology": 1, "layer": "module", "extends": "base",
            "module": {"code": "ACM", "name": "operations", "tenancy": "multi", "description": "The operations of the company."},
            "purposes": {"SERVICE": {"description": "Serve the customer"}},
            "permissions": perms, "errors": errors, "entities": entities, "actions": actions}


def write(root: Path):
    std = root / "standards" / "project"
    for d in (std, root / "ontology", root / "api-standards"):
        d.mkdir(parents=True, exist_ok=True)
    (std / "rules.md").write_text("# Rules of this service\n\n" + "".join(
        f"## ACM-{n:03d}\n{t}\n{text}\n\n" for n, (_, _, t, text) in RULES.items()))
    (std / "registry.yaml").write_text(yaml.safe_dump({"version": 1, "rules": {
        f"ACM-{n:03d}": {"group": 2 if g == 1 else g, "scan": "AI", "title": t, "applies_to": at}
        for n, (g, at, t, _) in RULES.items()}}, sort_keys=False))
    (root / "api-standards" / "config.yaml").write_text(
        "version: 2\nstandards_version: v1.10.0\nontology: { dir: ontology }\nproject_rules:\n  prefix: ACM\n"
        "  dir: standards/project\n  doc: standards/project/rules.md\n  registry: standards/project/registry.yaml\n")
    (root / "ontology" / "operations.ontology.yaml").write_text(yaml.safe_dump(module(), sort_keys=False, width=120))
    (root / "CLAUDE.md").write_text("The APIs follow AGENTS.md and this service's own rules, standards/project/rules.md "
                                    "(project_rules in api-standards/config.yaml). Both are mandatory.\n")


if __name__ == "__main__":
    write(Path(sys.argv[1]))
