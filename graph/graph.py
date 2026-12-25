#!/usr/bin/env python3
"""Build, lint and query the graph of docs/roadmap.md, phase 3.

    python3 <api-standards>/graph/graph.py build --ontology ontology/
    python3 <api-standards>/graph/graph.py lint  --ontology ontology/
    python3 <api-standards>/graph/graph.py query add-field Order --type money --ontology ontology/
    python3 <api-standards>/graph/graph.py query show entity:Order --ontology ontology/

The graph is built from the sources people write: the project's *.ontology.yaml, the base layer,
rules/registry.yaml, CONTEXT.md and rulings.json. Things are linked by exact match, never by similar names
(R-055); what cannot be linked is reported (R-056); the same sources give the same bytes (R-057). A graph that
differs from what the sources give now (stale, or edited by hand) is refused.

Exit code: 0 done, 1 findings (an invalid ontology, a broken link), 2 no answer (no graph, stale graph, unknown name).
Tier 2 code (docs/design.md, section 12).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
STANDARDS = HERE.parent
sys.path.insert(0, str(STANDARDS / "ontology"))
sys.path.insert(0, str(STANDARDS / "scripts"))
import toolchain  # noqa: E402

if __name__ == "__main__":
    toolchain.reexec_in_venv(__file__)   # PyYAML comes from tools.lock, not from the machine

import yaml  # noqa: E402

import check_ontology as ontology  # noqa: E402
import engine  # noqa: E402
import project_config  # noqa: E402

SOURCES = ("ontology/base/base.ontology.yaml", "ontology/meta-schema.yaml", "rules/registry.yaml", "CONTEXT.md",
           "rulings.json", "graph/graph.py")
# The terms of CONTEXT.md a change to an ontology uses. Chosen here, not guessed from names; lint fails if one is gone.
TERMS = ["Action", "Module", "Ontology", "Spec", "Generator", "Breaking change", "Convention", "Rule", "Target"]
BODY_KINDS = ("writable", "writable_all", "own")


class NoAnswer(Exception):
    pass


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def glossary() -> dict:
    text = (STANDARDS / "CONTEXT.md").read_text(encoding="utf-8")
    out = {}
    for block in re.split(r"\n\s*\n", text):
        m = re.match(r"\*\*([^*]+)\*\*:\n(.*?)\n_Avoid_: (.*)", block.strip(), re.S)
        if m:
            out[m[1]] = {"meaning": m[2].strip(), "avoid": m[3].strip()}
    return out


def service_rules(service: Path) -> tuple[dict, dict]:
    """(the service's own rules as {code: entry}, the digests of the files they come from)."""
    path = project_config.config_path(service)
    if not Path(path).is_file():
        raise NoAnswer(f"--service {service}: no config at {path}")
    try:
        cfg, _ = project_config.load_full(path)
        pr = cfg.get("project_rules")
        if not pr:
            return {}, {}
        engine.load_registry_for(cfg, service)   # the same validation as the gate's
    except (project_config.ConfigError, engine.ProjectRulesError) as e:
        raise NoAnswer(str(e))
    raw = yaml.safe_load((service / pr["registry"]).read_text(encoding="utf-8"))
    files = [Path(path), service / pr["registry"], service / pr["doc"]]
    return raw["rules"], {f"service:{f.relative_to(service).as_posix()}": digest(f) for f in files}


def build(ontology_path: Path, service: Path | None = None) -> dict:
    """The graph of these sources. Raises Invalid when the ontology does not pass its own check."""
    own_rules, own_sources = service_rules(service) if service else ({}, {})
    try:   # a service's own naming settings, as the gate reads them; without --service, those of the current directory
        names = ontology.service_names(Path(project_config.config_path(service))) if service else None
    except project_config.ConfigError as e:
        raise NoAnswer(str(e))
    findings, code = ontology.run([ontology_path], names)
    if code:
        raise Invalid(findings, code)
    files = ontology.find_files([ontology_path])
    root = ontology_path if ontology_path.is_dir() else ontology_path.parent
    sources = {f"standards:{s}": digest(STANDARDS / s) for s in SOURCES}
    sources.update(own_sources)
    nodes: dict[str, dict] = {}
    edges: set[tuple[str, str, str]] = set()

    def node(ident, **data):
        if ident in nodes and nodes[ident] != data:
            raise NoAnswer(f"{ident} is declared twice with different content: rename one")
        nodes[ident] = data

    def edge(a, rel, b):
        edges.add((a, rel, b))

    registry = yaml.safe_load((STANDARDS / "rules/registry.yaml").read_text(encoding="utf-8"))
    for name, meaning in registry["targets"].items():
        node(f"target:{name}", meaning=meaning)
    for code_, r in registry["rules"].items():
        node(f"rule:{code_}", title=r["title"], group=r["group"], policy=r["policy"])
        for t in r.get("applies_to", []):
            edge(f"rule:{code_}", "applies_to", f"target:{t}")
    for code_, r in own_rules.items():
        scope = {"entities": sorted(set(r["entities"]))} if r.get("entities") else {}
        node(f"rule:{code_}", title=r["title"].strip(), group=r["group"], policy="project", **scope)
        for t in r.get("applies_to", []):
            edge(f"rule:{code_}", "applies_to", f"target:{t}")
    for name, data in glossary().items():
        node(f"term:{name}", **data)
    for r in json.loads((STANDARDS / "rulings.json").read_text(encoding="utf-8"))["rulings"]:
        if r["status"] != "active":
            continue
        node(f"ruling:{r['id']}", text=r["text"])
        named = set(r.get("groups", {})) | set(re.findall(r"\b[A-Z]{3}-\d{2,3}\b", r["text"]))
        for code_ in named & set(registry["rules"]):
            edge(f"ruling:{r['id']}", "about", f"rule:{code_}")

    base = yaml.safe_load((STANDARDS / "ontology/base/base.ontology.yaml").read_text(encoding="utf-8"))
    for f in files:
        sources[f"project:{f.relative_to(root).as_posix()}"] = digest(f)
        data = yaml.safe_load(f.read_text(encoding="utf-8"))
        m = data["module"]["name"]
        node(f"module:{m}", code=data["module"]["code"], description=data["module"]["description"])
        for kind, plural in (("purpose", "purposes"), ("permission", "permissions"), ("error", "errors")):
            for name, v in (data.get(plural) or {}).items():
                node(f"{kind}:{m}/{name}", **v)   # two modules may use one name for different things
                edge(f"module:{m}", "has", f"{kind}:{m}/{name}")
        for name, e in data["entities"].items():
            fields = ontology.entity_fields(e, base, data["module"]["tenancy"])
            node(f"entity:{name}", module=m, description=e["description"], embedded=bool(e.get("embedded")),
                 versioned=bool(e.get("versioned")), deletion=e.get("deletion"))
            edge(f"module:{m}", "has", f"entity:{name}")
            for fname, fd in fields.items():
                ident = f"field:{name}.{fname}"
                node(ident, type=fd["type"], **{"class": fd["class"]})
                edge(f"entity:{name}", "has", ident)
                if fd.get("of") in data["entities"]:
                    edge(f"entity:{name}", "embeds", f"entity:{fd['of']}")
                for p in fd.get("purposes", []):
                    edge(ident, "for", f"purpose:{m}/{p}")
        for aid, a in data["actions"].items():
            ident = f"action:{a['name']}"
            entries = [ontology.entry(e) for e in a.get("input") or []]
            own = data["entities"][a["entity"]].get("fields", {})
            node(ident, id=aid, module=m, kind=a["kind"], entity=a["entity"], exposure=a["exposure"],
                 critical=a["nfr"]["critical"], input=[e["name"] for e in entries],
                 # the entities a request and a response hold, directly: an input entry's `of` replaces the field's own
                 sends=sorted({o for e in entries if (o := e["of"] or own.get(e["field"], {}).get("of")) in data["entities"]}),
                 returns_of=sorted({a["returns"]} if a.get("returns") else
                                   {o for n in a.get("output") or [] if (o := own.get(n, {}).get("of")) in data["entities"]}))
            edge(f"module:{m}", "has", ident)
            edge(ident, "on", f"entity:{a['entity']}")
            for used in [e["of"] for e in entries] + [a.get("returns")]:
                if used:
                    edge(ident, "uses", f"entity:{used}")
            for acc in a["access"] if isinstance(a["access"], list) else []:
                edge(ident, "needs", f"permission:{m}/{acc['permission']}")
            for p in a.get("purposes", []):
                edge(ident, "for", f"purpose:{m}/{p}")
            for err in a.get("errors", []):
                if err in (data.get("errors") or {}):
                    edge(ident, "raises", f"error:{m}/{err}")
                else:   # a code of the shared catalog
                    node(f"error:{err}", shared=True)
                    edge(ident, "raises", f"error:{err}")
    return {"schema": "graph/1", "sources": sources, "nodes": nodes, "edges": sorted(edges)}


class Invalid(Exception):
    def __init__(self, findings, code):
        super().__init__(findings, code)
        self.findings, self.code = findings, code


def serialise(g: dict) -> str:
    return json.dumps(g, ensure_ascii=False, sort_keys=True, indent=1) + "\n"


def load(graph_path: Path, ontology_path: Path, service: Path | None = None) -> dict:
    if not graph_path.is_file():
        raise NoAnswer(f"no graph at {graph_path}: run `graph.py build` first")
    try:
        now = serialise(build(ontology_path, service))
    except Invalid:
        raise NoAnswer("the graph is stale and the ontology no longer passes its check: fix it, then build")
    if graph_path.read_text(encoding="utf-8") != now:
        raise NoAnswer("the graph is stale or was edited by hand: run `graph.py build` again")
    return json.loads(now)


def lint(g: dict) -> tuple[list[str], list[str]]:
    """(broken, unlinked): broken links fail; what is merely not linked is reported."""
    nodes, edges = g["nodes"], g["edges"]
    broken = [f"{a} {rel} {b}: no such node" for a, rel, b in edges if a not in nodes or b not in nodes]
    broken += [f"term:{t}: the query names it and CONTEXT.md does not define it" for t in TERMS if f"term:{t}" not in nodes]
    applied = {a for a, rel, _ in edges if rel == "applies_to"}
    unlinked = [f"{n}: has no applies_to, so no query selects it by target"
                for n, d in nodes.items() if n.startswith("rule:") and n not in applied and d["policy"] not in ("ontology", "engine")]
    unlinked += [f"{n}: entities names {e}, which no module declares, so no query leaves the rule out"
                 for n, d in nodes.items() for e in d.get("entities", []) if f"entity:{e}" not in nodes]
    reached = {b for _, rel, b in edges if rel not in ("has",)}
    unlinked += [f"{n}: nothing uses it" for n in nodes
                 if n.split(":")[0] in ("entity", "purpose", "permission", "error") and n not in reached]
    return broken, sorted(unlinked)


def find(g: dict, ident: str) -> dict:
    if ident not in g["nodes"]:
        kind = ident.split(":")[0]
        known = sorted(n.split(":", 1)[1] for n in g["nodes"] if n.startswith(f"{kind}:"))
        raise NoAnswer(f"no {ident!r} in the graph (names match exactly). Known {kind}: {', '.join(known) or 'none'}")
    return g["nodes"][ident]


def add_field(g: dict, entity: str, ftype: str | None, fclass: str | None, of: str | None = None) -> dict:
    nodes, edges = g["nodes"], g["edges"]
    target = find(g, f"entity:{entity}")
    base = yaml.safe_load((STANDARDS / "ontology/base/base.ontology.yaml").read_text(encoding="utf-8"))
    for value, known, what in ((ftype, [*base["types"], "list", "object"], "type"), (fclass, base["classes"], "class")):
        if value and value not in known:
            raise NoAnswer(f"unknown {what} {value!r}; known: {', '.join(known)}")
    if of and (ftype not in ("list", "object") or (of not in base["types"] and f"entity:{of}" not in nodes)):
        raise NoAnswer("--of goes with --type list or object, and names a base type or an entity")
    holders = {f"entity:{entity}"}
    while True:   # an embedded entity is reached through every entity that embeds it
        more = {a for a, rel, b in edges if rel == "embeds" and b in holders} - holders
        if not more:
            break
        holders |= more
    touched = {a for a, rel, b in edges if rel in ("on", "uses") and b in holders}
    actions, kinds, targets = [], set(), {"spec", "field", "business_table"}
    secret = bool(fclass and base["classes"][fclass]["secret"])
    pii = bool(fclass and base["classes"][fclass]["pii"])
    for ident in sorted(touched, key=lambda i: nodes[i]["id"]):
        a = nodes[ident]
        kind = base["action_kinds"][a["kind"]]
        direct = f"entity:{a['entity']}" == f"entity:{entity}"
        places = []
        sent = any(f"entity:{e}" in holders for e in a["sends"])
        if kind["input"] in BODY_KINDS and (direct or sent):
            places.append("input")
            targets |= {"request_body", "error_response"}
        returned = any(f"entity:{e}" in holders for e in a["returns_of"])
        shaped_by_own = kind["output"] in ("one", "list")
        if not secret and (returned or (direct and shaped_by_own)):
            places.append("output")
            targets.add("response")
        if direct and not secret and not pii and a["kind"] in ("list", "summary"):
            places += ["filters", "sort"] if a["kind"] == "list" else ["filters"]
            targets |= {"filter", "sort"} if a["kind"] == "list" else {"filter"}
        if kind["writes"]:
            targets.add("write")
        kinds.add(f"action:{a['kind']}")
        actions.append({"id": a["id"], "name": ident.split(":", 1)[1], "kind": a["kind"], "places": places})
    scalar = of if ftype in ("list", "object") else ftype
    types = [scalar] if scalar in base["types"] else list(base["types"])
    targets |= {f"field:{t}" for t in types if f"target:field:{t}" in nodes}

    notes = ["A field goes into input, output, filters or sort only where you list it: nothing is added by itself.",
             "Change the ontology and regenerate the spec; do not edit the spec by hand (GEN-001)."]
    if scalar not in base["types"]:
        notes.append("No scalar type given (--type, or --of for a list): the rules of every field type are listed.")
    if secret:
        notes.append("A SECRET field is never in a response, a filter or a sort (ONT-005).")
    elif pii:
        notes.append("A PII or SENSITIVE field is never a filter or a sort; only a search that declares personal_data "
                     "may read PII (ONT-005).")
    if not fclass or pii:
        notes.append(f"A PII or SENSITIVE field needs purposes (ONT-005). The module's purposes: {purposes(g, target['module'])}.")
    scope = {h.split(":", 1)[1] for h in holders} | {nodes[i]["entity"] for i in touched}
    if of and f"entity:{of}" in nodes:
        scope |= with_embedded(g, {of})
    elif not of and ftype in (None, "list", "object"):   # the field may hold any value object
        scope |= with_embedded(g, embedded_entities(g))
    answer = select(g, targets, scope, kinds)
    return {"change": {"question": "add-field", "entity": entity, "module": target["module"], "type": ftype,
                       "class": fclass}, "actions": actions, **answer, "notes": notes}


def purposes(g: dict, module: str) -> str:
    found = sorted(b.split("/", 1)[1] for a, rel, b in g["edges"] if a == f"module:{module}" and b.startswith("purpose:"))
    return ", ".join(found) or "none"


def other_entities(g: dict, scope: set[str]) -> set[str]:
    """The rules that are about other entities only. A rule that names an entity no module declares is kept: the name
    may be a typo, or an entity that is still to be added."""
    return {n for n, d in g["nodes"].items() if d.get("entities") and not scope & set(d["entities"])
            and all(f"entity:{e}" in g["nodes"] for e in d["entities"])}


def with_embedded(g: dict, names: set[str]) -> set[str]:
    """These entities and everything they embed."""
    holders = {f"entity:{n}" for n in names}
    while True:
        more = {b for a, rel, b in g["edges"] if rel == "embeds" and a in holders} - holders
        if not more:
            return {h.split(":", 1)[1] for h in holders}
        holders |= more


def embedded_entities(g: dict) -> set[str]:
    """Every value object: what a change may hold when it does not say which."""
    return {n.split(":", 1)[1] for n, d in g["nodes"].items() if n.startswith("entity:") and d["embedded"]}


def select(g: dict, targets: set[str], scope: set[str], kinds: set[str] = frozenset()) -> dict:
    """The rules, terms and rulings of a change that has these targets. kinds: the action kinds of operations the
    change only touches, listed apart. scope: the entities of the change; a rule about others only is left out."""
    out = other_entities(g, scope)
    nodes = {n: d for n, d in g["nodes"].items() if n not in out}
    edges = [e for e in g["edges"] if e[0] not in out]
    selected: dict[str, set[str]] = {}
    for a, rel, b in edges:
        if rel == "applies_to" and b.removeprefix("target:") in targets:
            selected.setdefault(a, set()).add(b.removeprefix("target:"))
    of_operations = sorted({a for a, rel, b in edges if rel == "applies_to" and b.removeprefix("target:") in kinds})
    for n, d in nodes.items():
        if d.get("policy") == "ontology":
            selected.setdefault(n, set()).add("every ontology change")

    def rule(ident, **more):
        d = nodes[ident]
        return {"code": ident.split(":", 1)[1], "group": d["group"], "title": d["title"], **more}

    applied = {a for a, rel, _ in edges if rel == "applies_to"}
    return {
        "left_out": sorted(n.split(":", 1)[1] for n in out),
        "rules": [rule(n, targets=sorted(selected[n])) for n in sorted(selected)],
        "operation_rules": [rule(n) for n in of_operations if n not in selected],
        "rules_not_linked": [rule(n) for n in sorted(nodes) if n.startswith("rule:") and n not in applied
                             and nodes[n]["policy"] not in ("ontology", "engine")],
        "terms": [{"name": t, **nodes[f"term:{t}"]} for t in TERMS if f"term:{t}" in nodes],
        # about the service's code or a later change, which no ontology change selects: listed so they are not lost
        "code_rules": [rule(n) for n in sorted({a for a, rel, b in edges if rel == "applies_to"
                                                and b in ("target:outbound_call", "target:deprecated")} - set(selected))],
        "rulings": sorted({a.split(":", 1)[1] for a, rel, b in edges if rel == "about" and b in selected}),
    }


def base_layer() -> dict:
    return yaml.safe_load((STANDARDS / "ontology/base/base.ontology.yaml").read_text(encoding="utf-8"))


def field_targets(g: dict, types) -> set[str]:
    return {f"field:{t}" for t in types if f"target:field:{t}" in g["nodes"]}


def action_scope(g: dict, entity: str, kind: dict) -> set[str]:
    """The entities a new action of this kind may be about: the entity, what the actions it has send and return, and
    any value object when the request (its `of`) or the result (a summary) is still to be chosen."""
    mine = [g["nodes"][a] for a, rel, b in g["edges"] if rel == "on" and b == f"entity:{entity}"]
    names = {entity} | {n for a in mine for n in [*a["sends"], *a["returns_of"]]}
    if kind["input"] in BODY_KINDS or kind["input"] == "own" or kind["output"] not in ("one", "list", "none"):
        names |= embedded_entities(g)
    return with_embedded(g, names)


def add_action(g: dict, entity: str, kind_name: str, critical: bool, public: bool) -> dict:
    nodes, edges = g["nodes"], g["edges"]
    target, base = find(g, f"entity:{entity}"), base_layer()
    if kind_name not in base["action_kinds"]:
        raise NoAnswer(f"unknown kind {kind_name!r}; known: {', '.join(base['action_kinds'])}")
    if target["embedded"]:
        raise NoAnswer(f"{entity} is embedded: an action is on a resource entity")
    kind = base["action_kinds"][kind_name]
    if critical and not kind["writes"]:
        raise NoAnswer(f"a {kind_name} is a read, and a read is never critical (ONT-007)")
    if kind_name == "delete" and target["deletion"] == "never":
        raise NoAnswer(f"{entity} has deletion: never, so it takes no delete action")
    holders = {f"entity:{entity}"}
    while True:   # what the entity embeds is sent and returned with it
        more = {b for a, rel, b in edges if rel == "embeds" and a in holders} - holders
        if not more:
            break
        holders |= more
    targets = {"spec", "url", "operation", "error_response", "error_code", f"action:{kind_name}", "field"}
    types = {nodes[b]["type"] for a, rel, b in edges if a in holders and rel == "has"}
    if kind_name == "summary":   # it returns an entity that is not chosen yet
        types = set(base["types"])
    targets |= field_targets(g, types)
    if not public:
        targets.add("session")
    if kind["input"] in BODY_KINDS:
        targets.add("request_body")
    if kind["output"] != "none":
        targets.add("response")
    if kind["writes"]:
        targets |= {"write", "business_table"} | ({"critical_write"} if critical else set())
    if kind_name in ("list", "summary"):
        targets |= {"filter", "sort"} if kind_name == "list" else {"filter"}
    if target["versioned"] and kind["target"] == "item":
        targets.add("versioned")
    module = target["module"]
    existing = [{"id": nodes[a]["id"], "name": a.split(":", 1)[1], "kind": nodes[a]["kind"]}
                for a, rel, b in edges if rel == "on" and b == f"entity:{entity}"]
    declared = {k: sorted(b.split("/", 1)[1] for a, rel, b in edges if a == f"module:{module}" and b.startswith(f"{k}:"))
                for k in ("permission", "error")}
    ids = sorted(nodes[b]["id"] for a, rel, b in edges if a == f"module:{module}" and b.startswith("action:"))
    notes = [f"Permissions of the module: {', '.join(declared['permission']) or 'none'}.",
             f"Business error codes of the module: {', '.join(declared['error']) or 'none'}.",
             f"Purposes of the module: {purposes(g, module)}.",
             f"Action ids in use: {', '.join(ids)}. Action and operation names are unique across modules (ONT-002).",
             "Change the ontology and regenerate the spec; do not edit the spec by hand (GEN-001)."]
    return {"change": {"question": "add-action", "entity": entity, "module": module, "kind": kind_name,
                       "critical": critical, "public": public},
            "existing_actions": sorted(existing, key=lambda x: x["id"]), **select(g, targets, action_scope(g, entity, kind)), "notes": notes}


def add_entity(g: dict, name: str, module: str) -> dict:
    find(g, f"module:{module}")
    taken = sorted(n.split(":", 1)[1] for n in g["nodes"] if n.startswith("entity:"))
    if name in taken:
        raise NoAnswer(f"entity {name} already exists: ask about add-field or add-action instead")
    if not re.fullmatch(r"[A-Z][A-Za-z0-9]*", name):
        raise NoAnswer(f"an entity name is PascalCase, got {name!r}")
    targets = {"spec", "url", "field", "business_table"} | field_targets(g, base_layer()["types"])
    notes = ["A resource needs a plural kebab-case `resource` noun no other entity has, and `deletion`.",
             f"Purposes of the module: {purposes(g, module)}.",
             "An entity is reached only through actions: ask add-action once it is declared."]
    return {"change": {"question": "add-entity", "entity": name, "module": module}, "existing_entities": taken,
            **select(g, targets, {name}), "notes": notes}


def show(g: dict, ident: str) -> dict:
    return {"node": ident, **find(g, ident),
            "out": [[rel, b] for a, rel, b in g["edges"] if a == ident],
            "in": [[rel, a] for a, rel, b in g["edges"] if b == ident]}


def render(answer: dict) -> str:
    if "node" in answer:
        return yaml.safe_dump(answer, sort_keys=False, allow_unicode=True)
    c = answer["change"]
    out = [" ".join(f"{k}={v}" for k, v in c.items() if v is not None)]
    if "actions" in answer:
        out += ["", "Actions:"] + ([f"  {a['id']} {a['name']} ({a['kind']}): {', '.join(a['places']) or 'no field of its own'}"
                                    for a in answer["actions"]] or ["  none"])
    if "existing_actions" in answer:
        out += ["", "Actions of the entity now:"]
        out += [f"  {a['id']} {a['name']} ({a['kind']})" for a in answer["existing_actions"]] or ["  none"]
    if "existing_entities" in answer:
        out += ["", "Entities now: " + ", ".join(answer["existing_entities"])]
    out += ["", "Rules (read each in docs/rules.md, ontology/rules.md, docs/framework.md or the project's own doc):"]
    out += [f"  {r['code']} [Group {r['group']}] {r['title']}" for r in answer["rules"]]
    if answer["operation_rules"]:
        out += ["", "Rules of those operations, by action kind:",
                "  " + ", ".join(r["code"] for r in answer["operation_rules"])]
    out += ["", "Not linked to a target, so not filtered; check them yourself:",
            "  " + (", ".join(r["code"] for r in answer["rules_not_linked"]) or "none")]
    out += ["", "Rules about the code or a deprecation, which no ontology change selects:",
            "  " + (", ".join(r["code"] for r in answer["code_rules"]) or "none")]
    if answer["left_out"]:
        out += ["", f"Left out, project rules about other entities only ({len(answer['left_out'])}):",
                "  " + ", ".join(answer["left_out"])]
    out += ["", "Terms:"] + [f"  {t['name']}: {t['meaning']} Avoid: {t['avoid']}" for t in answer["terms"]]
    out += ["", "Rulings on these rules: " + (", ".join(answer["rulings"]) or "none")]
    out += ["", "Notes:"] + [f"  {n}" for n in answer["notes"]]
    return "\n".join(out)


def main(argv=None) -> int:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--ontology", type=Path, help="the project's ontology directory (default: ontology/)")
    common.add_argument("--service", type=Path, help="a service root: adds its project rules and takes its ontology.dir")
    common.add_argument("--graph", type=Path, help="default: graph.json in the service's output folder, or .api-standards/")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="command", required=True)
    sub.add_parser("build", parents=[common])
    sub.add_parser("lint", parents=[common])
    query = sub.add_parser("query").add_subparsers(dest="question", required=True)
    text = argparse.ArgumentParser(add_help=False)
    text.add_argument("--format", choices=("text", "json"), default="text")
    q = query.add_parser("add-field", parents=[common, text])
    q.add_argument("entity")
    q.add_argument("--type")
    q.add_argument("--of", help="what a list or object holds: a base type or an entity")
    q.add_argument("--class", dest="fclass")
    q = query.add_parser("add-action", parents=[common, text])
    q.add_argument("entity")
    q.add_argument("--kind", required=True)
    q.add_argument("--critical", action="store_true")
    q.add_argument("--public", action="store_true")
    q = query.add_parser("add-entity", parents=[common, text])
    q.add_argument("entity")
    q.add_argument("--module", required=True)
    q = query.add_parser("show", parents=[common, text])
    q.add_argument("node", help="kind:name, such as entity:Order or rule:DAT-005")
    args = ap.parse_args(argv)
    try:
        if args.service and not args.ontology:
            try:
                cfg, _ = project_config.load_full(project_config.config_path(args.service))
            except project_config.ConfigError as e:
                raise NoAnswer(str(e))
            args.ontology = args.service / ((cfg.get("ontology") or {}).get("dir") or "ontology")
        args.ontology = args.ontology or Path("ontology")
        args.graph = args.graph or (args.service / project_config.output_dir(args.service) if args.service
                                    else Path(".api-standards")) / "graph.json"
        if args.command == "build":
            g = build(args.ontology, args.service)
            args.graph.parent.mkdir(parents=True, exist_ok=True)
            args.graph.write_text(serialise(g), encoding="utf-8")
            print(f"{args.graph}: {len(g['nodes'])} nodes, {len(g['edges'])} edges")
            return 0
        g = load(args.graph, args.ontology, args.service)
        if args.command == "lint":
            broken, unlinked = lint(g)
            for line in broken:
                print(f"BROKEN  {line}")
            for line in unlinked:
                print(f"not linked  {line}")
            print(f"{len(broken)} broken, {len(unlinked)} not linked")
            return 1 if broken else 0
        if args.question == "show":
            answer = show(g, args.node)
        elif args.question == "add-field":
            answer = add_field(g, args.entity, args.type, args.fclass, args.of)
        elif args.question == "add-action":
            answer = add_action(g, args.entity, args.kind, args.critical, args.public)
        else:
            answer = add_entity(g, args.entity, args.module)
        print(json.dumps(answer, ensure_ascii=False, indent=2) if args.format == "json" else render(answer))
        return 0
    except Invalid as e:
        for f in e.findings:
            print(f"{f['rule']}  {f['target']}  {f['message']}  ({f['location']})")
        print("no graph built: the ontology does not pass its check", file=sys.stderr)
        return e.code
    except NoAnswer as e:
        print(f"no answer: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
