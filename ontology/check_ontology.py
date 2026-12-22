#!/usr/bin/env python3
"""Check ontology files against the meta-schema and rules ONT-001 to ONT-008 (ontology/rules.md). Draft, phase 1.

    python3 <api-standards>/ontology/check_ontology.py ontology/              # a service's ontology directory
    python3 <api-standards>/ontology/check_ontology.py a.ontology.yaml --format json
    python3 <api-standards>/ontology/check_ontology.py ontology/ --emit findings/framework.ontology.jsonl

Reads every *.ontology.yaml under the paths given, against the base layer of this repo (ontology/base/) and the
tier 1 error catalog (errors/catalog.yaml). Findings use the shared format of scripts/engine.py, so gate.py can
judge them; every ONT code is Group 1 (rules/registry.yaml).

Exit code: 0 no findings, 1 findings, 2 the check could not run (ENG-001: the base or the meta-schema is missing
or unreadable, or no ontology file was found).

Tier 2 code: it may use tier 1 (scripts/engine.py, errors/catalog.yaml); tier 1 never imports this file
(docs/design.md, section 12).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
STANDARDS = HERE.parent
sys.path.insert(0, str(STANDARDS / "scripts"))
import engine  # noqa: E402  (tier 2 may use tier 1)

META_SCHEMA = HERE / "meta-schema.yaml"
BASE = HERE / "base" / "base.ontology.yaml"
CATALOG = STANDARDS / "errors" / "catalog.yaml"
TOOL = "check-ontology"
COMPOSITE = ("list", "object")


# ---------- a small JSON Schema subset (the keywords meta-schema.yaml lists) ----------

def _type_ok(value, t: str) -> bool:
    return {
        "object": isinstance(value, dict),
        "array": isinstance(value, list),
        "string": isinstance(value, str),
        "integer": isinstance(value, int) and not isinstance(value, bool),
        "number": isinstance(value, (int, float)) and not isinstance(value, bool),
        "boolean": isinstance(value, bool),
        "null": value is None,
    }[t]


def validate(value, schema: dict, root: dict, path: tuple = ()) -> list[tuple[tuple, str]]:
    """(path, problem) for every place value breaks schema. Unknown keywords are an error in the meta-schema."""
    if "$ref" in schema:
        ref = schema["$ref"]
        if not ref.startswith("#/$defs/"):
            raise ValueError(f"meta-schema: unsupported $ref {ref}")
        return validate(value, root["$defs"][ref.split("/")[-1]], root, path)
    known = {"type", "enum", "const", "pattern", "minimum", "minLength", "minItems", "minProperties", "items",
             "properties", "required", "additionalProperties", "propertyNames", "description"}
    unknown = set(schema) - known
    if unknown:
        raise ValueError(f"meta-schema: unsupported keyword(s) {sorted(unknown)}")
    out = []
    if "const" in schema and value != schema["const"]:
        return [(path, f"must be {schema['const']!r}, found {value!r}")]
    if "enum" in schema and value not in schema["enum"]:
        return [(path, f"must be one of {schema['enum']}, found {value!r}")]
    if "type" in schema:
        types = schema["type"] if isinstance(schema["type"], list) else [schema["type"]]
        if not any(_type_ok(value, t) for t in types):
            return [(path, f"must be {' or '.join(types)}, found {type(value).__name__} {value!r}")]
    if isinstance(value, str):
        if "minLength" in schema and len(value) < schema["minLength"]:
            out.append((path, "must not be empty"))
        if "pattern" in schema and not re.search(schema["pattern"], value):
            out.append((path, f"{value!r} does not match {schema['pattern']}"))
    if isinstance(value, (int, float)) and not isinstance(value, bool) and "minimum" in schema and value < schema["minimum"]:
        out.append((path, f"must be at least {schema['minimum']}"))
    if isinstance(value, list):
        if "minItems" in schema and len(value) < schema["minItems"]:
            out.append((path, f"must have at least {schema['minItems']} item(s)"))
        if "items" in schema:
            for i, item in enumerate(value):
                out += validate(item, schema["items"], root, path + (i,))
    if isinstance(value, dict):
        if "minProperties" in schema and len(value) < schema["minProperties"]:
            out.append((path, f"must have at least {schema['minProperties']} entr{'y' if schema['minProperties'] == 1 else 'ies'}"))
        for key in schema.get("required", []):
            if key not in value:
                out.append((path, f"missing required key {key!r}"))
        props = schema.get("properties", {})
        extra = schema.get("additionalProperties", True)
        for key, sub in value.items():
            if "propertyNames" in schema:
                out += [(path + (key,), f"name {msg}") for _, msg in validate(key, schema["propertyNames"], root)]
            if key in props:
                out += validate(sub, props[key], root, path + (key,))
            elif extra is False:
                out.append((path + (key,), f"unknown key {key!r}"))
            elif isinstance(extra, dict):
                out += validate(sub, extra, root, path + (key,))
    return out


# ---------- loading ----------

class Doc:
    def __init__(self, path: Path, data: dict, label: str):
        self.path, self.data, self.label = path, data, label

    @property
    def code(self) -> str:
        return str(((self.data.get("module") or {}).get("code")) or self.path.stem)


def load_yaml(path: Path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def find_files(paths: list[Path]) -> list[Path]:
    out = []
    for p in paths:
        if p.is_dir():
            out += sorted(x for x in p.rglob("*.ontology.yaml") if x.resolve() != BASE.resolve())
        elif p.is_file():
            out.append(p)
    return out


# The first line of a spec the generator wrote: a service may keep its generated specs inside the module directory.
GENERATED = b"# Generated by api-standards (generator/generate.py)"


def is_generated_spec(path: Path) -> bool:
    if not path.name.endswith(".openapi.yaml"):
        return False
    try:
        with path.open("rb") as f:
            return f.readline().startswith(GENERATED)
    except OSError:
        return False


def unread(paths: list[Path]) -> list[str]:
    """What is, or could hold, a module file in the given directories and find_files() does not return. A check that
    passed over it would say PASS about a module nobody checked."""
    out = []
    read = {os.path.abspath(x) for x in find_files(paths)}
    ours = {str(BASE.resolve()), str(META_SCHEMA.resolve())}
    for root in paths:
        if not root.is_dir():
            continue

        def shown(path) -> str:
            return Path(os.path.relpath(path, root)).as_posix()

        def cannot_list(e: OSError) -> None:
            out.append(f"{shown(e.filename)} could not be read ({e.strerror}), so a module file in it would not be checked")

        for top, dirs, names in os.walk(root, onerror=cannot_list):
            dirs.sort()
            linked = [d for d in dirs if os.path.islink(os.path.join(top, d))]
            # a link whose target is missing is listed as a file; without an extension it was most likely a directory
            linked += [n for n in names if not Path(n).suffix and not n.startswith(".")
                       and os.path.islink(os.path.join(top, n)) and not os.path.exists(os.path.join(top, n))]
            for d in sorted(linked):
                out.append(f"{shown(os.path.join(top, d))} is a symbolic link to a directory and was not read: "
                           "put the module files in the directory itself")
            for n in sorted(names):
                low = n.lower()
                if n.startswith(".") or n.endswith("~") or not (low.endswith((".yaml", ".yml")) or ".ontology" in low):
                    continue
                path = os.path.join(top, n)
                if n in linked or os.path.abspath(path) in read or os.path.realpath(path) in ours:
                    continue
                if is_generated_spec(Path(path)):
                    continue
                out.append(f"{shown(path)} was not read: a module file is named <name>.ontology.yaml. "
                           "Rename it, or move it out of this directory")
    return out


# ---------- findings ----------

class Findings:
    def __init__(self):
        self.items: list[dict] = []

    def add(self, rule: str, doc: Doc, path: tuple, message: str) -> None:
        """target: the action id (+ path) for anything under actions.<id>, else ontology:<module>.<path>."""
        parts = [str(p) for p in path]
        if len(parts) >= 2 and parts[0] == "actions":
            target = ".".join(parts[1:])
        else:
            target = f"ontology:{doc.code}" + ("." + ".".join(parts) if parts else "")
        self.items.append(engine.finding(rule, TOOL, rule.lower(), None, target, doc.label, message))


# ---------- the checks ----------

def entity_fields(entity: dict, base: dict, tenancy: str) -> dict:
    """Every field of an entity: its own plus, for a resource entity, the base system fields that apply to it."""
    own = dict(entity.get("fields") or {})
    if entity.get("embedded"):
        return own
    context = {"tenancy": tenancy, "deletion": entity.get("deletion")}
    system = {n: f for n, f in base["system_fields"].items()
              if all(context.get(k) == v for k, v in (f.get("only_when") or {}).items())}
    return {**system, **own}


def writable(fields: dict) -> set[str]:
    return {n for n, f in fields.items() if not f.get("read_only") and not f.get("internal")}


def reachable_fields(name: str, fields: dict, entities: dict, of: str | None = None, seen=()) -> list[tuple[str, dict]]:
    """The field itself and, through list/object of an embedded entity, every field inside it. of: an embedded
    entity that replaces the field's own of (an input entry's of)."""
    f = fields.get(name)
    if f is None:
        return []
    out = [(name, f)]
    target_name = of or (f.get("of") if f.get("type") in COMPOSITE else None)
    target = entities.get(target_name) if target_name else None
    if target and target_name not in seen:
        for sub in (target.get("fields") or {}):
            out += [(f"{name}.{n}", x) for n, x in reachable_fields(sub, target["fields"], entities, None, seen + (target_name,))]
    return out


def entry(e) -> dict:
    """An input entry as {name, field, of}."""
    if isinstance(e, str):
        return {"name": e, "field": e, "of": None}
    return {"name": e["name"], "field": e.get("field", e["name"]), "of": e.get("of")}


def filter_fields(flt) -> list[str]:
    """The entity fields a filter reads."""
    if isinstance(flt, str):
        return [flt]
    return list(flt.get("search") or []) + ([flt["field"]] if "field" in flt else [])


def check_project(docs: list[Doc], base: dict, catalog: dict, fx: Findings) -> None:
    """ONT-002 to ONT-008 over the module files that passed ONT-001."""
    types, classes, system = base["types"], base["classes"], base["system_fields"]
    shared_codes = set((catalog or {}).get("codes") or {})

    # ONT-002: identity, across every file of the project
    seen: dict[str, dict] = {"module": {}, "entity": {}, "resource": {}, "action": {}, "name": {}}

    def once(kind: str, key: str, doc: Doc, path: tuple, what: str):
        if key in seen[kind]:
            fx.add("ONT-002", doc, path, f"{what} {key!r} is declared twice (also in {seen[kind][key]})")
        else:
            seen[kind][key] = doc.label

    for doc in docs:
        d = doc.data
        once("module", d["module"]["code"], doc, ("module", "code"), "module code")
        for ename, e in d["entities"].items():
            once("entity", ename, doc, ("entities", ename), "entity")
            if e.get("resource"):
                once("resource", e["resource"], doc, ("entities", ename, "resource"), "resource")
            for fname in (e.get("fields") or {}):
                if fname in system and not e.get("embedded"):
                    fx.add("ONT-002", doc, ("entities", ename, "fields", fname),
                           f"{fname!r} is a base system field; a module never declares it")
        for aid, a in d["actions"].items():
            once("action", aid, doc, ("actions", aid), "action id")
            once("name", a["name"], doc, ("actions", aid, "name"), "action name")
            if not aid.startswith(d["module"]["code"] + "-ACT-"):
                fx.add("ONT-002", doc, ("actions", aid),
                       f"action id must start with the module code: {d['module']['code']}-ACT-<nnn>")

    all_entities = {n: e for doc in docs for n, e in doc.data["entities"].items()}
    sendable = sendable_entities(docs, all_entities)

    for doc in docs:
        d = doc.data
        tenancy = d["module"]["tenancy"]
        purposes, perms = d.get("purposes") or {}, d["permissions"]
        errors = d.get("errors") or {}
        entities = d["entities"]

        # ONT-003: references resolve; ONT-005: classification of every field
        for ename, e in entities.items():
            p = ("entities", ename)
            if e.get("embedded"):
                for key in ("resource", "deletion", "owner", "versioned"):
                    if key in e:
                        fx.add("ONT-003", doc, p + (key,), f"an embedded entity has no {key}")
            else:
                if not e.get("resource"):
                    fx.add("ONT-003", doc, p, "a resource entity needs resource (or embedded: true for a value object)")
                if "deletion" not in e:
                    fx.add("ONT-003", doc, p, "a resource entity says its deletion: soft, hard or never")
                if "role" in e:
                    fx.add("ONT-003", doc, p + ("role",), "only an embedded entity has a role")
                if "owner" in e:
                    of = (e.get("fields") or {}).get(e["owner"])
                    if not of or of["type"] != "id" or not of.get("read_only"):
                        fx.add("ONT-003", doc, p + ("owner",),
                               f"owner {e['owner']!r} is a read-only id field of {ename} (set from the session)")
            for fname, f in (e.get("fields") or {}).items():
                fp = p + ("fields", fname)
                check_field(doc, fp, f, types, classes, purposes, all_entities, fx)
                never_sent = e.get("embedded") and ename not in sendable
                if never_sent and f.get("required") and not f.get("read_only") and not f.get("internal"):
                    fx.add("ONT-003", doc, fp + ("required",),
                           f"no client sends {ename} (it is only returned, or only under read-only or internal fields), "
                           "so its fields cannot be required")

        # ONT-004: every permission is used
        used = {x["permission"] for a in d["actions"].values() if isinstance(a["access"], list) for x in a["access"]}
        for perm in perms:
            if perm not in used:
                fx.add("ONT-004", doc, ("permissions", perm), "permission is not used by any action")
        # ONT-006: the module's own error codes
        prefixes = tuple(re.sub(r"(?<!^)(?=[A-Z])", "_", n).upper() + "_" for n in entities)
        used_errors = {c for a in d["actions"].values() for c in a.get("errors") or []}
        for code in errors:
            if code in shared_codes:
                fx.add("ONT-006", doc, ("errors", code), "redefines a shared code of errors/catalog.yaml")
            elif not code.startswith(prefixes):
                fx.add("ONT-006", doc, ("errors", code),
                       f"a business code starts with its entity's name ({', '.join(p + '...' for p in prefixes)}) (ERR-002)")
            if code not in used_errors:
                fx.add("ONT-006", doc, ("errors", code), "error code is not used by any action")

        for aid, a in d["actions"].items():
            check_action(doc, aid, a, base, tenancy, all_entities, purposes, perms, errors, shared_codes, fx)


def sendable_entities(docs: list[Doc], entities: dict) -> set[str]:
    """The embedded entities a request body can contain: role input, the of of an input entry, and what a writable
    field of a resource or of another sendable entity holds."""
    out = {n for n, e in entities.items() if e.get("embedded") and e.get("role") == "input"}
    out |= {x["of"] for doc in docs for a in doc.data["actions"].values() for x in a.get("input") or []
            if isinstance(x, dict) and x.get("of")}
    queue = [n for n, e in entities.items() if not e.get("embedded") or n in out]
    seen = set()
    while queue:
        name = queue.pop()
        if name in seen or name not in entities:
            continue
        seen.add(name)
        for f in (entities[name].get("fields") or {}).values():
            of = f.get("of")
            if of in entities and not f.get("read_only") and not f.get("internal") and entities[of].get("role") != "output":
                out.add(of)
                queue.append(of)
    return out


def check_field(doc, fp, f, types, classes, purposes, entities, fx) -> None:
    t = f["type"]
    if t not in types and t not in COMPOSITE:
        fx.add("ONT-003", doc, fp + ("type",), f"type {t!r} is not a base type ({', '.join(types)}) or list/object")
    if t in COMPOSITE:
        of = f.get("of")
        if not of:
            fx.add("ONT-003", doc, fp, f"a {t} field needs of: a scalar type or an embedded entity")
        elif of in entities:
            target = entities[of]
            if not target.get("embedded"):
                fx.add("ONT-003", doc, fp + ("of",), f"{of!r} is a resource entity; refer to it by an id field")
            elif target.get("role") == "input":
                fx.add("ONT-003", doc, fp + ("of",), f"{of!r} has role input: it is only sent, never stored or returned")
        elif t == "object" or of not in types:
            fx.add("ONT-003", doc, fp + ("of",), f"{of!r} is not an embedded entity{'' if t == 'object' else ' or a base type'}")
    elif "of" in f:
        fx.add("ONT-003", doc, fp + ("of",), "only list and object fields take of")
    if t == "enum" and not f.get("values"):
        fx.add("ONT-003", doc, fp, "an enum field needs values")
    if "only_when" in f:
        fx.add("ONT-003", doc, fp + ("only_when",), "only a base system field takes only_when")
    if f.get("required") and (f.get("read_only") or f.get("internal")):
        fx.add("ONT-003", doc, fp + ("required",), "a read-only or internal field is never sent, so it cannot be required")
    allowed = set(types.get(t, {}).get("limits") or []) | ({"min_items", "max_items"} if t == "list" else set())
    for limit in ("max_length", "pattern", "format", "min_items", "max_items", "minimum", "maximum", "scale", "values"):
        if limit in f and limit not in allowed:
            fx.add("ONT-003", doc, fp + (limit,), f"{limit} does not apply to type {t}")
    if "pattern" in f:
        try:
            re.compile(f["pattern"])
        except re.error as e:
            fx.add("ONT-003", doc, fp + ("pattern",), f"not a regular expression: {e}")

    cls = f["class"]
    if cls not in classes:
        fx.add("ONT-005", doc, fp + ("class",), f"class {cls!r} is not a base class ({', '.join(classes)})")
        return
    if classes[cls]["pii"]:
        if not f.get("purposes"):
            fx.add("ONT-005", doc, fp, f"a {cls} field lists the purposes it may serve (API-07)")
        for pur in f.get("purposes") or []:
            if pur not in purposes:
                fx.add("ONT-005", doc, fp + ("purposes",), f"purpose {pur!r} is not declared in purposes")
    elif f.get("purposes"):
        fx.add("ONT-005", doc, fp + ("purposes",), f"a {cls} field is not personal data; purposes apply only to PII")


def check_action(doc, aid, a, base, tenancy, entities, purposes, perms, errors, shared_codes, fx) -> None:
    kinds, channels, classes, scopes = base["action_kinds"], base["channels"], base["classes"], base["scopes"]
    p = ("actions", aid)
    kind = kinds.get(a["kind"])
    entity = entities.get(a["entity"])
    cls = lambda f: classes.get((f or {}).get("class"), {})  # noqa: E731

    # ONT-003: references
    if kind is None:
        fx.add("ONT-003", doc, p + ("kind",), f"kind {a['kind']!r} is not a base action kind ({', '.join(kinds)})")
    if entity is None:
        fx.add("ONT-003", doc, p + ("entity",), f"entity {a['entity']!r} is not declared")
    elif entity.get("embedded"):
        fx.add("ONT-003", doc, p + ("entity",), f"{a['entity']!r} is embedded; an action acts on a resource entity")
        entity = None
    fields = entity_fields(entity, base, tenancy) if entity else {}
    inputs = [entry(e) for e in a.get("input") or []]
    for i, e in enumerate(inputs):
        if entity and e["field"] not in fields:
            fx.add("ONT-003", doc, p + ("input", i), f"{e['field']!r} is not a field of {a['entity']}")
        if e["of"]:
            target = entities.get(e["of"])
            if not target or not target.get("embedded") or target.get("role") == "output":
                fx.add("ONT-003", doc, p + ("input", i, "of"), f"{e['of']!r} is not an embedded entity a client may send")
            elif e["field"] in fields and fields[e["field"]]["type"] not in COMPOSITE:
                fx.add("ONT-003", doc, p + ("input", i, "of"), f"{e['field']!r} is not a list or object; it takes no of")
    for key in ("output", "sort"):
        for i, name in enumerate(a.get(key) or []):
            if entity and name not in fields:
                fx.add("ONT-003", doc, p + (key, i), f"{name!r} is not a field of {a['entity']}")
    field_names = set(fields)
    for i, flt in enumerate(a.get("filters") or []):
        fp = p + ("filters", i)
        if isinstance(flt, dict):
            forms = [k for k in ("field", "search", "derived") if k in flt]
            if len(forms) != 1 or ("as" in flt) != ("field" in flt) or (("name" in flt) != ("derived" in flt)):
                fx.add("ONT-003", doc, fp, "a filter object is { field, as: date }, { search: [...] } or { name, derived: [...] }")
                continue
            if "personal_data" in flt and "search" not in flt:
                fx.add("ONT-003", doc, fp + ("personal_data",), "only a search takes personal_data")
            if "derived" in flt and flt["name"] in field_names:
                fx.add("ONT-003", doc, fp, f"derived filter {flt['name']!r} has the name of a field")
            if "field" in flt and entity and (fields.get(flt["field"]) or {}).get("type") != "timestamp":
                fx.add("ONT-003", doc, fp, f"as: date filters a timestamp field; {flt['field']!r} is not one")
        for name in filter_fields(flt):
            if entity and name not in fields:
                fx.add("ONT-003", doc, fp, f"{name!r} is not a field of {a['entity']}")
        if isinstance(flt, dict) and "search" in flt:
            for name in flt["search"]:
                if entity and name in fields and fields[name]["type"] != "string":
                    fx.add("ONT-003", doc, fp, f"search reads string fields; {name!r} is {fields[name]['type']}")
    if "returns" in a:
        target = entities.get(a["returns"])
        if not target or not target.get("embedded") or target.get("role") == "input":
            fx.add("ONT-003", doc, p + ("returns",), f"{a['returns']!r} is not an embedded entity that may be returned")
    for i, pur in enumerate(a.get("purposes") or []):
        if pur not in purposes:
            fx.add("ONT-003", doc, p + ("purposes", i), f"purpose {pur!r} is not declared in purposes")
    if "addressed_by" in a:
        f = fields.get(a["addressed_by"])
        if entity and (not f or not cls(f).get("secret") or f.get("type") != "string"):
            fx.add("ONT-003", doc, p + ("addressed_by",), f"addressed_by names a SECRET field, a string, of {a['entity']}")

    # ONT-004: access and exposure
    public = a["access"] == "public"
    if public:
        if "mcp" in a["exposure"]:
            fx.add("ONT-004", doc, p + ("exposure",), "a public action is not exposed on mcp")
        if not a["nfr"].get("rate_per_minute"):
            fx.add("ONT-004", doc, p + ("nfr",), "a public action sets nfr.rate_per_minute, its limit per client (API-15)")
    else:
        if "addressed_by" in a:
            fx.add("ONT-004", doc, p + ("addressed_by",), "only a public action is addressed by a secret; others use the id")
        seen_perms = set()
        for i, x in enumerate(a["access"]):
            if x["permission"] not in perms:
                fx.add("ONT-004", doc, p + ("access", i, "permission"),
                       f"permission {x['permission']!r} is not declared in permissions (API-02)")
            if x["permission"] in seen_perms:
                fx.add("ONT-004", doc, p + ("access", i), f"permission {x['permission']!r} is listed twice")
            seen_perms.add(x["permission"])
            if x["scope"] not in scopes:
                fx.add("ONT-004", doc, p + ("access", i, "scope"), f"scope {x['scope']!r} is not a base scope ({', '.join(scopes)})")
            if x["scope"] == "own" and entity and not entity.get("owner"):
                fx.add("ONT-004", doc, p + ("access", i, "scope"),
                       f"scope own needs an owner field on {a['entity']} (API-05)")
    if not a["exposure"]:
        fx.add("ONT-004", doc, p + ("exposure",), "an action is exposed on at least one channel (API-01)")
    for i, ch in enumerate(a["exposure"]):
        if ch not in channels:
            fx.add("ONT-004", doc, p + ("exposure", i), f"channel {ch!r} is not a base channel ({', '.join(channels)})")
    writes = bool(kind and kind["writes"])
    if writes and "mcp" in a["exposure"] and a.get("mcp_confirmation") is not True:
        fx.add("ONT-004", doc, p, "a write exposed on mcp sets mcp_confirmation: true")
    # ONT-008: the auth schemes the action accepts (HDR-003)
    schemes = base["auth_schemes"]
    auth = a.get("auth")
    if public:
        if auth is not None:
            fx.add("ONT-008", doc, p + ("auth",), "a public action needs no session, so it declares no auth")
    elif auth is None:
        fx.add("ONT-008", doc, p, f"an action that is not public declares auth, the schemes it accepts ({', '.join(schemes)}) (HDR-003)")
    else:
        for i, s in enumerate(auth):
            if s not in schemes:
                fx.add("ONT-008", doc, p + ("auth", i), f"auth scheme {s!r} is not a base auth scheme ({', '.join(schemes)})")
            elif s in auth[:i]:
                fx.add("ONT-008", doc, p + ("auth", i), f"auth scheme {s!r} is listed twice")
        exposed = [ch for ch in dict.fromkeys(a["exposure"]) if ch in channels]
        unserved = [ch for ch in exposed if not set(channels[ch]["auth"]) & set(auth)]
        if all(s in schemes for s in auth):   # an unknown scheme is reported once, above
            for ch in unserved:
                fx.add("ONT-008", doc, p + ("auth",),
                       f"an action exposed on {ch} must accept one of: {', '.join(channels[ch]['auth'])}")
            for i, s in enumerate(auth):   # a channel left without a scheme already says what is wrong
                if not unserved and exposed and s not in auth[:i] and not any(s in channels[ch]["auth"] for ch in exposed):
                    fx.add("ONT-008", doc, p + ("auth", i),
                           f"no exposed channel ({', '.join(exposed)}) can send auth scheme {s!r}")

    # ONT-005: purposes for personal data, secrets kept in
    reached = {}   # by name: a field both sent and returned is judged once
    for e in inputs:
        reached.update(reachable_fields(e["field"], fields, entities, e["of"]))
    for name in a.get("output") or []:
        reached.update(reachable_fields(name, fields, entities))
    for flt in a.get("filters") or []:
        if isinstance(flt, dict) and "search" in flt and "personal_data" in flt:
            reached.update((n, fields[n]) for n in flt["search"] if n in fields)   # searching processes them too
    if "returns" in a and a["returns"] in entities:
        for sub, f in (entities[a["returns"]].get("fields") or {}).items():
            reached.update(reachable_fields(sub, entities[a["returns"]]["fields"], entities))
    action_purposes = set(a.get("purposes") or [])
    served, mismatch = set(), False
    for n, f in reached.items():
        if not cls(f).get("pii"):
            continue
        if not action_purposes:
            fx.add("ONT-005", doc, p, f"reads, writes or searches {f['class']} field {n!r}, so it declares purposes (API-07)")
            break
        allowed = set(f.get("purposes") or [])
        served |= allowed & action_purposes
        if allowed and not allowed & action_purposes:
            mismatch = True
            fx.add("ONT-005", doc, p + ("purposes",),
                   f"none of the action's purposes {sorted(action_purposes)} is one {n!r} allows ({sorted(allowed)})")
    pii = [f for f in reached.values() if cls(f).get("pii")]
    # a field without purposes, or one no purpose of the action covers, is already reported
    judged = pii and all(f.get("purposes") for f in pii) and not mismatch
    for i, pur in enumerate(a.get("purposes") or []):
        if pur in purposes and judged and pur not in served:
            fx.add("ONT-005", doc, p + ("purposes", i), f"purpose {pur!r} covers no personal data the action touches")
    if entity and action_purposes and not pii:
        fx.add("ONT-005", doc, p + ("purposes",), "the action touches no personal data, so it lists no purposes")
    for i, name in enumerate(a.get("output") or []):
        for n, f in reachable_fields(name, fields, entities):
            if cls(f).get("secret"):
                fx.add("ONT-005", doc, p + ("output", i), f"{n!r} is a secret; it never goes in a response")
    returned = entities[a["returns"]].get("fields") or {} if a.get("returns") in entities else {}
    for sub_name in returned:
        for n, f in reachable_fields(sub_name, returned, entities):
            if cls(f).get("secret"):
                fx.add("ONT-005", doc, p + ("returns",), f"{n!r} is a secret; it never goes in a response")
    for key in ("filters", "sort"):
        for i, flt in enumerate(a.get(key) or []):
            excepted = isinstance(flt, dict) and "search" in flt and "personal_data" in flt
            if excepted and a["access"] == "public":
                fx.add("ONT-005", doc, p + (key, i, "personal_data"), "a public action never searches personal data")
            for name in filter_fields(flt):
                c = cls(fields.get(name))
                if excepted and c.get("pii") and not c.get("sensitive") and not c.get("secret"):
                    continue   # the API-08 exception: plain PII, through q, for the action's purposes
                if excepted and (c.get("sensitive") or c.get("secret")):
                    fx.add("ONT-005", doc, p + (key, i),
                           f"{name!r} is {fields[name]['class']}; the personal data exception covers PII only (API-08)")
                    continue
                if c.get("pii") or c.get("secret"):
                    via = "search (q)" if isinstance(flt, dict) and "search" in flt else key
                    fx.add("ONT-005", doc, p + (key, i),
                           f"{name!r} is {'a secret' if c.get('secret') else 'personal data'}; it never goes in a query, here through {via} (API-08)"
                           + ("; a search may take personal_data: { reason } for PII" if via == "search (q)" and c.get("pii") else ""))

    # ONT-006: error codes
    for i, code in enumerate(a.get("errors") or []):
        if code not in errors and code not in shared_codes:
            fx.add("ONT-006", doc, p + ("errors", i), f"{code!r} is neither in the module's errors nor in errors/catalog.yaml")

    # ONT-007: the action's shape matches its kind
    if kind is None:
        return
    inp, out = a.get("input"), a.get("output")
    w = writable(fields) if entity else set()
    if kind["input"] == "none" and inp:
        fx.add("ONT-007", doc, p + ("input",), f"a {a['kind']} action takes no input")
    if kind["input"] in ("writable", "writable_all", "own") and inp is None:
        fx.add("ONT-007", doc, p, f"a {a['kind']} action lists its input (an allowlist, API-06; [] for none)")
    if kind["input"] == "writable" and inp == []:
        fx.add("ONT-007", doc, p + ("input",), f"a {a['kind']} action takes at least one field")
    names = [e["name"] for e in inputs]
    for dup in sorted({n for n in names if names.count(n) > 1}):
        fx.add("ONT-007", doc, p + ("input",), f"body key {dup!r} appears twice")
    targets = [e["field"] for e in inputs]
    for dup in sorted({n for n in targets if targets.count(n) > 1}):
        fx.add("ONT-007", doc, p + ("input",), f"field {dup!r} is set twice, by two body keys")
    if entity and inputs:
        for i, e in enumerate(inputs):
            if e["field"] in fields and e["field"] not in w:
                fx.add("ONT-007", doc, p + ("input", i), f"{e['field']!r} is read-only or internal; a client never sends it")
        if kind["input"] == "writable_all" and {e["field"] for e in inputs} != w:
            fx.add("ONT-007", doc, p + ("input",),
                   f"a replace takes every writable field (MTH-005); missing {sorted(w - {e['field'] for e in inputs})}")
        for e in inputs:
            for n, f in reachable_fields(e["field"], fields, entities, e["of"]):
                if f.get("read_only") or f.get("internal"):
                    continue
                if f["type"] == "string" and "max_length" not in f:
                    fx.add("ONT-007", doc, p + ("input",), f"input field {n!r} is a string without max_length (API-14)")
                if f["type"] == "list" and "max_items" not in f:
                    fx.add("ONT-007", doc, p + ("input",), f"input field {n!r} is a list without max_items (API-14)")
    if a["kind"] == "get" and entity and "version" in (out or []) and not entity.get("versioned"):
        fx.add("ONT-007", doc, p + ("output",),
               f"a get that returns version needs versioned: true on {a['entity']}: the API then has ETag and If-Match (HDR-005)")
    if a["kind"] == "create" and entity and inp:
        sent = {e["field"] for e in inputs}
        for name in sorted(n for n in w if fields[n].get("required") and n not in sent):
            fx.add("ONT-007", doc, p + ("input",), f"a create takes every required field; {name!r} is required and not in input")
    if kind["output"] in ("list", "one") and not out:
        fx.add("ONT-007", doc, p, f"a {a['kind']} action lists its output fields (an allowlist, API-06)")
    if kind["output"] in ("none", "job", "returns") and out:
        what = {"none": "nothing", "job": "the shared Job", "returns": "the entity in returns"}[kind["output"]]
        fx.add("ONT-007", doc, p + ("output",), f"a {a['kind']} action returns {what}")
    if (kind["output"] == "returns") != ("returns" in a):
        fx.add("ONT-007", doc, p, "returns is set exactly on a summary action")
    for i, name in enumerate(out or []):
        if (fields.get(name) or {}).get("internal"):
            fx.add("ONT-007", doc, p + ("output", i), f"{name!r} is internal; it never goes in a response (API-03)")
    if a.get("filters") and kind["output"] not in ("list", "returns"):
        fx.add("ONT-007", doc, p, "only a list or summary action takes filters")
    if a.get("sort") and kind["output"] != "list":
        fx.add("ONT-007", doc, p, "only a list action takes sort")
    if "addressed_by" in a and kind["target"] != "item":
        fx.add("ONT-007", doc, p + ("addressed_by",), f"a {a['kind']} action does not address one item")
    if a["kind"] == "delete" and entity and entity.get("deletion") == "never":
        fx.add("ONT-007", doc, p, f"{a['entity']} has deletion: never; it takes no delete action")
    needs_verb = a["kind"] in ("command", "job", "summary")
    if needs_verb and not a.get("verb"):
        fx.add("ONT-007", doc, p, f"a {a['kind']} action names its verb (URL-007)")
    if not needs_verb and a.get("verb"):
        fx.add("ONT-007", doc, p + ("verb",), f"a {a['kind']} action has no verb")
    nfr = a["nfr"]
    if not writes and nfr.get("critical"):
        fx.add("ONT-007", doc, p + ("nfr", "critical"), "a read is never critical")
    if (a["kind"] == "job") != bool(nfr.get("async")):
        fx.add("ONT-007", doc, p + ("nfr", "async"), "async: true exactly for a job action (REL-006)")


def run(paths: list[Path]) -> tuple[list[dict], int]:
    """(findings, exit code)."""
    fx = Findings()
    try:
        meta = load_yaml(META_SCHEMA)
        base_data = load_yaml(BASE)
        catalog = load_yaml(CATALOG)
    except (OSError, yaml.YAMLError) as e:
        return [engine.engine_failure(TOOL, f"cannot read the meta-schema, the base or the catalog: {e}")], 2
    try:
        problems = validate(base_data, meta["$defs"]["base"], meta)
    except ValueError as e:
        return [engine.engine_failure(TOOL, str(e))], 2
    if problems:
        return [engine.engine_failure(TOOL, f"the base ontology breaks the meta-schema at {'.'.join(map(str, p))}: {m}")
                for p, m in problems], 2
    unknown = [f"channels.{ch}.auth: {s!r}" for ch, c in base_data["channels"].items() for s in c["auth"]
               if s not in base_data["auth_schemes"]]
    if unknown:
        return [engine.engine_failure(TOOL, f"the base ontology names an auth scheme it does not declare in auth_schemes ({u})")
                for u in unknown], 2

    skipped = [engine.engine_failure(TOOL, message) for message in unread(paths)]
    files = find_files(paths)
    if not files:
        return skipped + [engine.engine_failure(TOOL, f"no *.ontology.yaml under {', '.join(map(str, paths))}")], 2

    docs = []
    for path in files:
        label = str(path)
        try:
            data = load_yaml(path)
        except (OSError, UnicodeDecodeError, yaml.YAMLError) as e:
            fx.add("ONT-001", Doc(path, {}, label), (), f"not readable YAML: {e}")
            continue
        doc = Doc(path, data if isinstance(data, dict) else {}, label)
        if not isinstance(data, dict):
            fx.add("ONT-001", doc, (), "an ontology file is a mapping")
            continue
        errs = validate(data, meta["$defs"]["module"], meta)
        for p, m in errs:
            fx.add("ONT-001", doc, p, m)
        if not errs:
            docs.append(doc)
    check_project(docs, base_data, catalog, fx)
    if skipped:
        return skipped + fx.items, 2
    return fx.items, 1 if fx.items else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="*", type=Path, default=[Path("ontology")])
    ap.add_argument("--format", choices=("text", "json"), default="text")
    ap.add_argument("--emit", type=Path, help="also write the findings as JSON lines (e.g. findings/framework.ontology.jsonl)")
    args = ap.parse_args(argv)
    findings, code = run(args.paths)
    if args.emit:
        args.emit.parent.mkdir(parents=True, exist_ok=True)
        engine.write_findings(args.emit, findings)
    if args.format == "json":
        print(json.dumps({"exit_code": code, "findings": findings}, ensure_ascii=False, indent=2))
    else:
        for f in findings:
            print(f"{f['rule']}  {f['target']}  {f['message']}  ({f['location']})")
        print({0: "PASS: no findings", 1: f"FAIL: {len(findings)} finding(s)", 2: "INCOMPLETE: the check could not run"}[code])
    return code


if __name__ == "__main__":
    sys.exit(main())
