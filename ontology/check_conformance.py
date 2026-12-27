#!/usr/bin/env python3
"""Does an OpenAPI spec say what a module's ontology says? (docs/roadmap.md, B1)

    python3 <api-standards>/ontology/check_conformance.py orders.ontology.yaml orders.openapi.yaml

Tier 1 grades the shape of what a spec contains, so a spec with most of the API left out passes it. This compares
the spec with the ontology it is generated from, in both directions (nothing missing, nothing extra):

- one operation per action exposed on rest, at the path and method of its kind, with its operationId;
- the success status, and the fields of the response, down into embedded entities: names, types, null, enum values;
- the fields of the request body, which of them are required, and their limits;
- filters, sort, pagination, If-Match on a versioned entity, Idempotency-Key on a critical write;
- security against auth; the failure statuses against the table in ontology/README.md; x-error-codes against the
  action's errors;
- the server URL, which is /v1, and GET /jobs/{job_id}, which exists exactly when the module has a job action.

Not compared: the cookie's name (the service's config), prose, and access (permissions do not appear in a spec).

Exit code: 0 they match, 1 they differ, 2 the comparison could not run or met something it does not support yet.
A development check for the generator: it emits no rule codes and is not a gate stage.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import toolchain  # noqa: E402

if __name__ == "__main__":
    toolchain.reexec_in_venv(__file__)   # PyYAML comes from tools.lock, not from the machine

import yaml  # noqa: E402

import check_ontology as co  # noqa: E402

METHODS = ("get", "put", "post", "delete", "options", "head", "patch", "trace")
# kind -> (method, addresses one item, success status)
KINDS = {
    "list": ("get", False, "200"),
    "get": ("get", True, "200"),
    "create": ("post", False, "201"),
    "update": ("patch", True, "200"),
    "replace": ("put", True, "200"),
    "delete": ("delete", True, "204"),
    "command": ("post", True, "200"),
    "job": ("post", False, "202"),
    "summary": ("get", False, "200"),
}
TIME_PATTERN = "^([01][0-9]|2[0-3]):[0-5][0-9]$"
SERVERS = [{"url": "/v1"}]
JOB_PATH = "/jobs/{job_id}"
SHARED = {"id": "Id", "timestamp": "Timestamp", "date": "Date", "money": "Money"}
# Tier 1's name-based rules (DAT-003, DAT-006) do not look through anyOf: these two are inline when they may be null.
NULLABLE_INLINE = {"id": {"type": "string"}, "date": {"type": "string", "format": "date"}}
PLAIN = {"string": "string", "integer": "integer", "boolean": "boolean", "enum": "string", "decimal": "number", "time": "string"}
# ontology key -> OpenAPI keyword
LIMITS = {"max_length": "maxLength", "pattern": "pattern", "format": "format", "minimum": "minimum",
          "min_length": "minLength", "maximum": "maximum", "min_items": "minItems", "max_items": "maxItems"}
# The keywords this check reads, and the ones that change nothing about a value. Any other keyword is reported.
READ = {"type", "enum", "format", "pattern", "maxLength", "minimum", "maximum", "minItems", "maxItems", "multipleOf", "minLength",
        "additionalProperties", "readOnly", "writeOnly"}
ANNOTATIONS = {"description", "title", "example", "examples", "default", "deprecated"}
COMMON = co.STANDARDS / "schemas" / "v1" / "common.yaml"


class SpecError(Exception):
    """Part of the spec cannot be read."""


class Spec:
    """An OpenAPI document and the files its $refs reach. A node is read together with the file it is in."""

    def __init__(self, path: Path):
        self.path = path.resolve()
        self.files: dict[Path, object] = {}
        self.root = self.load(self.path)

    def load(self, path: Path):
        if path not in self.files:
            try:
                self.files[path] = yaml.safe_load(path.read_text(encoding="utf-8"))
            except (OSError, yaml.YAMLError) as e:
                raise SpecError(f"cannot read {path}: {e}") from e
        return self.files[path]

    def follow(self, ref, file: Path):
        """(node, file, (file, pointer)) that one $ref points at."""
        if not isinstance(ref, str):
            raise SpecError(f"$ref must be a string, found {ref!r}")
        target, _, pointer = ref.partition("#")
        file = (file.parent / target).resolve() if target else file
        found = self.load(file)
        for part in [p for p in pointer.split("/") if p]:
            part = part.replace("~1", "/").replace("~0", "~")
            if not isinstance(found, dict) or part not in found:
                raise SpecError(f"$ref {ref} does not resolve")
            found = found[part]
        return found, file, (file, pointer)

    def deref(self, node, file: Path):
        """(node, file, shared) with every $ref followed. shared: the name of the component of common.yaml it ends at."""
        seen, name = (), None
        while isinstance(node, dict) and "$ref" in node:
            node, file, key = self.follow(node["$ref"], file)
            if key in seen:
                raise SpecError(f"$ref to {key[1]} refers to itself")
            seen += (key,)
            name = self.shared(key)
        return node, file, name

    def shared(self, key) -> str | None:
        """The component's name if the file is this standard's common.yaml, byte for byte; a file name proves nothing."""
        file, pointer = key
        if file.name == "common.yaml" and pointer.startswith("/components/") and file.read_bytes() == COMMON.read_bytes():
            return pointer.rsplit("/", 1)[-1]
        return None


class Value:
    """One schema as this check reads it: $ref and its siblings and allOf taken together, `null` taken out of the type.
    What cannot be taken together exactly (two different values of one keyword) is in unread, never guessed."""

    def __init__(self, spec: Spec, node, file: Path):
        self.nullable = False
        self.shared: str | None = None      # the name of a schema of common.yaml
        self.keys: dict = {}
        self.properties: dict[str, tuple] = {}
        self.required: set[str] = set()
        self.items: tuple | None = None
        self.unread: set[str] = set()
        self._read(spec, node, file, ())
        beside = set(self.keys) - {"readOnly", "writeOnly"}
        if self.shared and (beside or self.properties or self.required or self.items):
            self.unread.add(f"constraints beside the shared schema {self.shared}")

    def _set(self, key: str, value) -> None:
        if key in self.keys and self.keys[key] != value:
            self.unread.add(f"two different values of {key}")
        self.keys[key] = value

    def _read(self, spec: Spec, node, file: Path, seen: tuple) -> None:
        if not isinstance(node, dict):
            raise SpecError(f"a schema must be a mapping, found {node!r}")
        if "$ref" in node:
            target, target_file, key = spec.follow(node["$ref"], file)
            if key in seen:
                raise SpecError(f"$ref to {key[1]} refers to itself")
            shared = spec.shared(key)
            if shared and key[1].startswith("/components/schemas/"):
                if self.shared not in (None, shared):
                    self.unread.add("two shared schemas at once")
                self.shared = shared
            else:
                self._read(spec, target, target_file, seen + (key,))
        for combiner in ("anyOf", "oneOf"):
            if combiner in node:
                options = node[combiner]
                others = [o for o in options if o != {"type": "null"}]
                if len(others) != 1 or len(others) == len(options):
                    self.unread.add(combiner)
                else:
                    self.nullable = True
                    self._read(spec, others[0], file, seen)
        for part in node.get("allOf") or []:
            self._read(spec, part, file, seen)
        for key, value in node.items():
            if key in ("$ref", "allOf", "anyOf", "oneOf") or key in ANNOTATIONS or str(key).startswith("x-"):
                continue
            if key == "type":
                types = value if isinstance(value, list) else [value]
                if "null" in types:
                    self.nullable = True
                    types = [t for t in types if t != "null"]
                self._set("type", types[0] if len(types) == 1 else types)
            elif key == "properties":
                for name, sub in value.items():
                    if name in self.properties and self.properties[name][0] != sub:
                        self.unread.add(f"two different schemas for {name}")
                    self.properties[name] = (sub, file)
            elif key == "required":
                self.required |= set(value)
            elif key == "items":
                if self.items is not None and self.items[0] != value:
                    self.unread.add("two different values of items")
                self.items = (value, file)
            elif key in READ:
                self._set(key, value)
            else:
                self.unread.add(str(key))


def snake(pascal: str) -> str:
    return re.sub(r"(?<!^)(?=[A-Z])", "_", pascal).lower()


def failure_statuses(kind: str, on_item: bool, has_body: bool, has_query: bool, if_match: bool, critical: bool,
                     rate_limited: bool, both_schemes: bool, error_statuses: set[str], public: bool = False) -> set[str]:
    """The 4xx an operation declares: the table in ontology/README.md. 500 and 503 are never
    declared."""
    when = {
        # both_schemes: a request with the cookie and a token is refused on every operation (HDR-003)
        "400": has_body or has_query or if_match or critical or (both_schemes and not public),
        "401": not public,
        # every write checks Origin (HDR-003), and a list can be refused as a whole; an item one may not read is 404
        "403": kind != "get" and not (public and kind in ("list", "summary")),
        "404": on_item,
        "409": critical,
        "412": if_match,
        "413": has_body,
        "422": has_body,
        "429": rate_limited,
    }
    return {code for code, applies in when.items() if applies} | error_statuses


def contains_itself(name: str, entities: dict, above: tuple = ()) -> bool:
    if name in above:
        return True
    return any(f["type"] == "list" and f["of"] in entities and contains_itself(f["of"], entities, above + (name,))
               for f in (entities[name].get("fields") or {}).values())


def unsupported(module: dict, base: dict) -> list[str]:
    """What the module uses that this check cannot compare yet. It never passes what it did not look at."""
    out = []
    entities = module["entities"]
    rest = [a for a in module["actions"].values() if "rest" in a["exposure"]]
    # these two first: the checks below look entities up and walk into them
    out += [f"{aid}: an action on {a['entity']}, an entity of another module" for aid, a in module["actions"].items()
            if "rest" in a["exposure"] and a["entity"] not in entities]
    out += [f"entity {name}: an embedded entity that contains itself" for name in entities if contains_itself(name, entities)]
    if out:
        return [f"not supported yet: {x}" for x in out]
    if any(a["kind"] == "job" for a in rest) and any(entities[a["entity"]].get("resource") == "jobs" for a in rest):
        out.append("a resource named jobs in a module with a job action (both want GET /jobs/{job_id})")
    for aid, a in module["actions"].items():
        if "rest" not in a["exposure"]:
            continue
        if a["kind"] not in KINDS:
            out.append(f"{aid}: action kind {a['kind']!r}")
            continue
        if a["access"] == "public" and a["kind"] == "job":
            out.append(f"{aid}: a public job (GET /jobs/{{job_id}} needs a session)")
        fields = co.entity_fields(entities[a["entity"]], base, module["module"]["tenancy"])
        for f in a.get("filters") or []:
            if isinstance(f, str) and fields[f]["type"] not in ("enum", "string", "timestamp", "date"):
                out.append(f"{aid}: a filter on a field of type {fields[f]['type']}")
        walk = [(n, fields, "") for n in a.get("output") or []]
        for e in a.get("input") or []:
            e = {"name": e} if isinstance(e, str) else e
            field = fields[e.get("field", e["name"])]
            walk.append((e["name"], {e["name"]: {**field, "of": e["of"]} if "of" in e else field}, ""))
        if a.get("returns"):
            inner = entities[a["returns"]].get("fields") or {}
            walk += [(n, inner, a["returns"] + ".") for n in inner]
        for name, within, prefix in walk:
            for path, f in co.reachable_fields(name, within, entities):
                path, t = prefix + path, f["type"]
                if t == "list":
                    if f.get("nullable"):
                        out.append(f"{aid}: field {path!r}, a list that may be null (an empty list is [], DAT-008)")
                    if f["of"] not in entities:
                        out.append(f"{aid}: field {path!r}, a list of {f['of']}")
                elif t not in SHARED and t not in PLAIN:
                    out.append(f"{aid}: field {path!r} of type {t}")
    return [f"not supported yet: {x}" for x in out]


class Comparison:
    def __init__(self, module: dict, base: dict, spec: Spec):
        self.module, self.base, self.spec = module, base, spec
        self.entities = module["entities"]
        self.problems: list[str] = []
        self.where = ""
        rest = [a for a in module["actions"].values() if "rest" in a["exposure"]]
        self.both_schemes = {s for a in rest for s in a.get("auth") or []} >= {"cookie", "bearer"}
        self.jobs = [a for a in rest if a["kind"] == "job"]
        self.catalog = co.load_yaml(co.CATALOG)["codes"]

    def say(self, message: str) -> None:
        self.problems.append(f"{self.where}: {message}")

    # ---------- operations ----------

    def run(self) -> list[str]:
        servers = self.spec.root.get("servers")
        if servers != SERVERS:
            self.problems.append(f"servers is {servers!r}; a generated spec has exactly one, the relative URL /v1")
        actual = {}
        for path, item in self.spec.root["paths"].items():
            if self.path_has_servers(item):
                self.problems.append(f"{path}: servers on a path overrides /v1")
            item, file, _ = self.spec.deref(item, self.spec.path)
            for method in METHODS:
                if method in item:
                    if (method, path) in actual:
                        ids = [(o or {}).get("operationId") for o in (actual[(method, path)][0], item[method])]
                        self.problems.append(f"{method.upper()} {path}: declared twice, as {ids[0]!r} and {ids[1]!r}")
                    actual[(method, path)] = (item[method], item.get("parameters") or [], file)
        for aid, a in self.module["actions"].items():
            if "rest" not in a["exposure"]:
                continue
            method, on_item, status = KINDS[a["kind"]]
            entity = self.entities[a["entity"]]
            path = "/" + entity["resource"]
            prefix, secret = snake(a["entity"]) + "_", a.get("addressed_by")
            id_param = (secret if secret and secret.startswith(prefix) else prefix + (secret or "id"))
            if on_item:
                path += "/{" + id_param + "}"
            if a.get("verb"):
                path += "/" + a["verb"]
            self.where = f"{method.upper()} {path}"
            found = actual.pop((method, path), None)
            if found is None:
                self.say(f"operation is missing (action {aid} {a['name']})")
                continue
            try:
                self.operation(a, entity, status, id_param if on_item else None, *found)
            except SpecError as e:
                self.say(str(e))
        if self.jobs:
            self.where = f"GET {JOB_PATH}"
            found = actual.pop(("get", JOB_PATH), None)
            if found is None:
                self.say("operation is missing (the module has a job action, and a job is followed here)")
            else:
                try:
                    self.poll(*found)
                except SpecError as e:
                    self.say(str(e))
        for method, path in actual:
            self.where = f"{method.upper()} {path}"
            self.say("no REST action of the ontology gives this operation")
        return self.problems

    def path_has_servers(self, node) -> bool:
        """servers on the path item, beside its $ref or in what the $ref reaches."""
        file, seen = self.spec.path, set()
        while isinstance(node, dict):
            if "servers" in node:
                return True
            if "$ref" not in node:
                break
            node, file, key = self.spec.follow(node["$ref"], file)
            if key in seen:
                break
            seen.add(key)
        return False

    def poll(self, op: dict, shared_params: list, file: Path) -> None:
        """GET /jobs/{job_id} (REL-006): no action declares it; every job action of the module needs it."""
        if op.get("operationId") != "get_job":
            self.say(f"operationId is {op.get('operationId')!r}, the shared endpoint is named 'get_job'")
        responses = {str(code): r for code, r in (op.get("responses") or {}).items()}
        success = sorted(c for c in responses if c.startswith("2"))
        if success != ["200"]:
            self.say(f"it answers 200, the spec declares {', '.join(success) or 'no 2xx'}")
        if "200" in responses:
            self.job_body("200", responses["200"], file)
        if op.get("requestBody") is not None:
            self.say("it has no request body")
        if "servers" in op:
            self.say("servers on an operation overrides /v1")
        if op.get("x-critical-write"):
            self.say("x-critical-write is set on a read")
        self.errors([], responses, file)
        found = self.collect(op, shared_params, file)
        self.compare_parameters({("path", "job_id")}, found)
        auth = sorted({s for a in self.jobs for s in a["auth"]})
        self.security(auth, op)
        self.statuses(responses, file,
                      failure_statuses("get", True, False, False, False, False, False, self.both_schemes, set()))

    def job_body(self, status: str, node, file: Path) -> None:
        node, file, _ = self.spec.deref(node, file)
        if not isinstance(node, dict):
            raise SpecError(f"response {status} is empty")
        body = self.body(node, file, f"response {status}")
        if body is None or body.shared != "JobResponse" or body.nullable or body.unread:
            self.say(f"response {status} must be the shared schema JobResponse of common.yaml")

    def operation(self, a: dict, entity: dict, status: str, id_param, op: dict, shared_params: list, file: Path) -> None:
        if "servers" in op:
            self.say("servers on an operation overrides /v1")
        if op.get("operationId") != a["name"]:
            self.say(f"operationId is {op.get('operationId')!r}, the action is named {a['name']!r}")
        fields = co.entity_fields(entity, self.base, self.module["module"]["tenancy"])
        responses = {str(code): r for code, r in (op.get("responses") or {}).items()}
        success = sorted(c for c in responses if c.startswith("2"))
        if success != [status]:
            self.say(f"a {a['kind']} action answers {status}, the spec declares {', '.join(success) or 'no 2xx'}")
        if status in responses:
            if a["kind"] == "job":
                self.job_body(status, responses[status], file)
            else:
                self.response(a, fields, status, responses[status], file)
        self.request(a, fields, op, file)
        self.parameters(a, entity, id_param, op, shared_params, file)
        self.security(a.get("auth") or [], op, public=a["access"] == "public")
        self.errors(a.get("errors") or [], responses, file)
        self.statuses(responses, file, failure_statuses(
            a["kind"], id_param is not None, bool(a.get("input")), a["kind"] == "list" or bool(a.get("filters")),
            bool(entity.get("versioned")) and a["kind"] in ("update", "replace", "delete"), a["nfr"]["critical"],
            bool(a["nfr"].get("rate_per_minute")), self.both_schemes,
            {str(self.error_status(c)) for c in a.get("errors") or []}, a["access"] == "public"))

    def statuses(self, responses: dict, file: Path, wanted: set[str]) -> None:
        have = {c for c in responses if not c.startswith("2")}
        for code in sorted(wanted - have):
            self.say(f"status {code} is not declared, the table gives it to this operation")
        for code in sorted(have - wanted):
            self.say(f"status {code} is declared, the table does not give it to this operation")
        if "429" in wanted & have and self.spec.deref(responses["429"], file)[2] != "TooManyRequests":
            self.say("status 429 must $ref the shared response TooManyRequests of common.yaml, which has Retry-After")

    def error_status(self, code: str) -> int:
        declared = self.module.get("errors") or {}
        return (declared.get(code) or self.catalog[code])["http"]

    # ---------- bodies ----------

    def body(self, holder: dict, file: Path, label: str):
        """The JSON schema of a requestBody or a response, or None. JSON is the only media type an action has."""
        found = None
        for key, media in (holder.get("content") or {}).items():
            if str(key).split(";")[0].strip().lower() == "application/json" and found is None:
                found = Value(self.spec, media.get("schema") or {}, file)
            else:
                self.say(f"{label}: media type {key!r} is not in the ontology")
        return found

    def is_object(self, value: Value, label: str) -> bool:
        """What every object of a body must be. False: it cannot be looked into."""
        ok = True
        for key in sorted(value.unread):
            self.say(f"{label}: cannot compare a schema that uses {key!r}")
            ok = False
        if value.shared or value.keys.get("type") != "object":
            self.say(f"{label}: must be an object, the spec says {value.shared or value.keys.get('type')}")
            return False
        if value.nullable:
            self.say(f"{label}: allows null, the ontology does not")
        if value.keys.get("additionalProperties", False) is not False:
            self.say(f"{label}: additionalProperties lets through fields the ontology does not list")
        for flag in ("readOnly", "writeOnly"):
            if value.keys.get(flag):
                self.say(f"{label}: must not be {flag}")
        return ok

    def response(self, a: dict, fields: dict, status: str, node, file: Path) -> None:
        node, file, _ = self.spec.deref(node, file)
        if not isinstance(node, dict):
            raise SpecError(f"response {status} is empty")
        if status == "204":
            if node.get("content"):
                self.say("a 204 has no body")
            return
        label = f"response {status}"
        body = self.body(node, file, label)
        if body is None:
            self.say(f"{label} has no application/json body")
            return
        if not self.is_object(body, label):
            return
        is_list, summary = a["kind"] == "list", a["kind"] == "summary"
        top = {"data", "pagination"} if is_list else {"data"}
        for key in sorted(top - set(body.properties)):
            self.say(f"{label}: {key!r} is missing")
        for key in sorted(set(body.properties) - top):
            self.say(f"{label}: {key!r} is not in the ontology")
        for key in sorted((top & set(body.properties)) - body.required):
            self.say(f"{label}: {key!r} must be required")
        if "pagination" in top & set(body.properties):
            page = Value(self.spec, *body.properties["pagination"])
            if page.shared != "Pagination" or page.nullable or page.unread:
                self.say(f"{label}: 'pagination' must $ref the shared schema Pagination of common.yaml")
        if "data" not in body.properties:
            return
        data = Value(self.spec, *body.properties["data"])
        label += " data"
        if is_list:
            if data.unread or data.nullable or data.keys.get("type") != "array" or data.items is None:
                self.say(f"{label}: a list action returns an array")
                return
            data = Value(self.spec, *data.items)
            label += "[]"
        returned = self.entities[a["returns"]].get("fields") or {} if summary else None
        wanted = ({n: (n, f) for n, f in returned.items() if not f.get("internal")} if summary
                  else {n: (n, fields[n]) for n in a["output"]})
        self.object(data, wanted, f"response {status}", label, "", sending=False, rule="all")

    def request(self, a: dict, fields: dict, op: dict, file: Path) -> None:
        entries = [{"name": e} if isinstance(e, str) else e for e in a.get("input") or []]
        names = [e["name"] for e in entries]
        node = op.get("requestBody")
        if not names:
            if node is not None:
                self.say("the action takes no input, so the operation has no request body")
            return
        if node is None:
            self.say(f"request body is missing (input: {', '.join(names)})")
            return
        node, file, _ = self.spec.deref(node, file)
        if node.get("required") is not True:
            self.say("request body must be required")
        body = self.body(node, file, "request")
        if body is None:
            self.say("request body has no application/json schema")
            return
        wanted = {}
        for e in entries:
            field = fields[e.get("field", e["name"])]
            wanted[e["name"]] = (e["name"], {**field, "of": e["of"]} if "of" in e else field)
        rule = {"replace": "all", "update": "none"}.get(a["kind"], "marked")
        self.object(body, wanted, "request", "request", "", sending=True, rule=rule)

    def object(self, value: Value, wanted: dict, label: str, where: str, prefix: str, sending: bool, rule: str) -> None:
        """rule: which fields are required. all (a response, a replace), none (an update), marked (required: true)."""
        if not self.is_object(value, where):
            return
        for name in sorted(set(wanted) - set(value.properties)):
            self.say(f"{label}: field {prefix + name!r} is missing")
        for name in sorted(set(value.properties) - set(wanted)):
            self.say(f"{label}: field {prefix + name!r} is not in the ontology for this action")
        for name in sorted(value.required - set(value.properties)):
            self.say(f"{label}: {prefix + name!r} is in required and is not a property")
        for name in sorted(set(wanted) & set(value.properties)):
            must = rule == "all" or (rule == "marked" and bool(wanted[name][1].get("required")))
            if must != (name in value.required):
                self.say(f"{label}: field {prefix + name!r} must {'' if must else 'not '}be required")
            self.field(Value(self.spec, *value.properties[name]), wanted[name][1], label, prefix + name, sending, rule)

    def field(self, value: Value, f: dict, label: str, path: str, sending: bool, rule: str) -> None:
        def say(message: str) -> None:
            self.say(f"{label}: field {path!r} {message}")

        if value.unread:
            for key in sorted(value.unread):
                say(f"uses {key!r}, which this check cannot compare")
            return
        wrong_way = "readOnly" if sending else "writeOnly"
        if value.keys.get(wrong_way):
            say(f"is {wrong_way}, so it cannot be {'sent' if sending else 'returned'}")
        nullable = bool(f.get("nullable"))
        if value.nullable != nullable:
            say("must allow null (nullable: true)" if nullable else "allows null, the ontology does not")
        t = f["type"]
        if "multipleOf" in value.keys and t != "decimal":
            say("has multipleOf, which only a decimal with scale has")
        if t == "decimal":
            want_step = float(f"1e-{f['scale']}") if "scale" in f else None
            if value.keys.get("multipleOf") != want_step:
                say(f"multipleOf is {value.keys.get('multipleOf')!r}, the ontology's scale gives {want_step!r}")
        if t == "time":
            f = {**f, "pattern": TIME_PATTERN}
            if value.keys.get("pattern") != TIME_PATTERN:
                say("is a time of day, so its pattern is HH:MM")
        if nullable and t in NULLABLE_INLINE:
            want = NULLABLE_INLINE[t]
            got = {k: v for k, v in value.keys.items() if k not in ("readOnly", "writeOnly")}
            if value.shared or got != want:
                say(f"is a {t} that may be null, written as type [string, null]{' with format date' if t == 'date' else ''}")
            return
        if t in SHARED:
            if value.shared != SHARED[t]:
                say(f"must $ref the shared schema {SHARED[t]} of common.yaml")
            return
        expected = "array" if t == "list" else PLAIN[t]
        if value.shared or value.keys.get("type") != expected:
            say(f"is {t} in the ontology, so its type is {expected}; the spec says {value.shared or value.keys.get('type')}")
            return
        enum = value.keys.get("enum")
        if nullable and value.nullable and enum is not None and None not in enum:
            say("allows null in its type, but its enum does not list null")
        have = {x for x in enum or [] if not (x is None and nullable)}
        want = set(f.get("values") or [])
        if have != want:
            say(f"enum differs: missing {sorted(want - have, key=str)}, extra {sorted(have - want, key=str)}")
        if sending:
            for key, keyword in LIMITS.items():
                if f.get(key) != value.keys.get(keyword):
                    say(f"{keyword} is {value.keys.get(keyword)!r}, the ontology says {f.get(key)!r}")
        if t == "list":
            if value.items is None:
                say("has no items")
                return
            inner = self.entities[f["of"]].get("fields") or {}
            keep = {n: (n, x) for n, x in inner.items()
                    if not x.get("internal") and not (sending and x.get("read_only"))}
            # a list is sent whole, so inside it an update is like a create
            inner_rule = "marked" if rule == "none" else rule
            self.object(Value(self.spec, *value.items), keep, label, f"{label} {path}[]", path + "[].", sending, inner_rule)

    # ---------- parameters ----------

    def collect(self, op: dict, shared_params: list, file: Path) -> dict:
        found: dict[tuple[str, str], tuple] = {}
        for raw in list(shared_params) + list(op.get("parameters") or []):
            p, p_file, shared = self.spec.deref(raw, file)
            found[(p["in"], p["name"])] = (p, p_file, shared)
        return found

    def compare_parameters(self, wanted: set, found: dict) -> None:
        for where, name in sorted(wanted - set(found)):
            self.say(f"{where} parameter {name!r} is missing")
        for where, name in sorted(set(found) - wanted):
            self.say(f"{where} parameter {name!r} is not in the ontology for this action")
        for where, name in sorted(wanted & set(found)):
            required = where != "query"
            if bool(found[(where, name)][0].get("required")) != required:
                self.say(f"{where} parameter {name!r} must {'' if required else 'not '}be required")

    def parameters(self, a: dict, entity: dict, id_param, op: dict, shared_params: list, file: Path) -> None:
        found = self.collect(op, shared_params, file)
        fields = co.entity_fields(entity, self.base, self.module["module"]["tenancy"])
        wanted = set()
        if id_param:
            wanted.add(("path", id_param))
        if a["kind"] == "list":
            wanted |= {("query", "page"), ("query", "page_size")}
            if a.get("sort"):
                wanted.add(("query", "sort"))
        for flt in a.get("filters") or []:
            wanted |= {("query", name) for name in self.filter_params(flt, fields)}
        if entity.get("versioned") and a["kind"] in ("update", "replace", "delete"):
            wanted.add(("header", "If-Match"))
        if a["nfr"]["critical"]:
            wanted.add(("header", "Idempotency-Key"))
        self.compare_parameters(wanted, found)
        if id_param and ("path", id_param) in found:
            self.path_schema(a, fields, id_param, *found[("path", id_param)][:2])
        if a["kind"] in ("list", "summary"):
            self.query_schemas(a, fields, found)
        if bool(op.get("x-critical-write")) != bool(a["nfr"]["critical"]):
            self.say(f"x-critical-write must be {str(bool(a['nfr']['critical'])).lower()} (nfr.critical)")
        if a.get("sort") and ("query", "sort") in found:
            p, p_file, _ = found[("query", "sort")]
            self.sort(a["sort"], Value(self.spec, p.get("schema") or {}, p_file))

    def path_schema(self, a: dict, fields: dict, name: str, p: dict, p_file: Path) -> None:
        """The id is the shared Id; a secret (addressed_by) is its string field with that field's limits."""
        value = Value(self.spec, p.get("schema") or {}, p_file)
        secret = a.get("addressed_by")
        if not secret:
            ok, want = value.shared == "Id", "the shared schema Id of common.yaml"
        else:
            f = fields[secret]
            keys = {"type": "string", **{k: f[n] for n, k in LIMITS.items() if n in f}}
            ok, want = not value.shared and value.keys == keys, f"{keys}, from the field {secret!r}"
        if value.unread or value.nullable or not ok:
            self.say(f"path parameter {name!r} must be {want}")

    def query_schemas(self, a: dict, fields: dict, found: dict) -> None:
        for name, component in (("page", "Page"), ("page_size", "PageSize")):
            if ("query", name) in found and found[("query", name)][2] != component:
                self.say(f"query parameter {name!r} must $ref the shared parameter {component} of common.yaml")
        for flt in a.get("filters") or []:
            for name in self.filter_params(flt, fields):
                if ("query", name) in found:
                    self.query_schema(name, flt, fields, *found[("query", name)][:2])

    @staticmethod
    def filter_params(flt, fields: dict) -> list[str]:
        if isinstance(flt, dict):
            if "search" in flt:
                return ["q"]
            if "derived" in flt:
                return [flt["name"]]
            return [flt["field"] + "_from", flt["field"] + "_to"]
        if fields[flt]["type"] in ("timestamp", "date"):
            return [flt + "_from", flt + "_to"]
        return [flt]

    def query_schema(self, name: str, flt, fields: dict, p: dict, p_file: Path) -> None:
        value = Value(self.spec, p.get("schema") or {}, p_file)
        search = isinstance(flt, dict) and "search" in flt
        if search and bool(p.get("x-pii")) != ("personal_data" in flt):
            self.say(f"query parameter 'q' must {'' if 'personal_data' in flt else 'not '}be marked x-pii (API-08)")
        if search:
            ok = not value.shared and value.keys == {"type": "string", "minLength": 1, "maxLength": 200}
            want = "a string of 1 to 200 characters"
        elif isinstance(flt, dict) and "derived" in flt or not isinstance(flt, dict) and fields[flt]["type"] == "enum":
            values = flt["derived"] if isinstance(flt, dict) else fields[flt]["values"]
            any_of = "|".join(values)
            ok = not value.shared and value.keys == {"type": "string", "pattern": f"^({any_of})(,({any_of}))*$"}
            want = f"a string listing {any_of} (COL-005)"
        elif isinstance(flt, dict) or fields[flt]["type"] in ("timestamp", "date"):
            shared = "Date" if isinstance(flt, dict) or fields[flt]["type"] == "date" else "Timestamp"
            ok, want = value.shared == shared, f"the shared schema {shared} of common.yaml"
        else:
            ok = not value.shared and value.keys == {"type": "string"}
            want = "a string (one value or several, COL-005)"
        if value.unread or not ok:
            self.say(f"query parameter {name!r} must be {want}")

    def sort(self, allowed: list, value: Value) -> None:
        """A regular expression cannot be tested for what else it accepts, so only the one form of COL-003 passes."""
        pattern = value.keys.get("pattern") or ""
        m = re.fullmatch(r"\^-\?\(([a-z0-9_|]+)\)\(,-\?\(([a-z0-9_|]+)\)\)\*\$", pattern)
        if value.unread or value.keys.get("type") != "string" or not m or \
                any(sorted(g.split("|")) != sorted(allowed) for g in m.groups()):
            fields = "|".join(allowed)
            self.say(f"sort has pattern {pattern!r}; for the sort fields of the ontology it is '^-?({fields})(,-?({fields}))*$'")

    # ---------- security and errors ----------

    def security(self, auth: list, op: dict, public: bool = False) -> None:
        if public:
            if op.get("x-public") is not True or op.get("security") != []:
                self.say("a public action has x-public: true and security: []")
            return
        if op.get("x-public"):
            self.say("x-public is set, the action is not public")
        schemes = (self.spec.root.get("components") or {}).get("securitySchemes") or {}
        requirements = op.get("security", self.spec.root.get("security"))
        got = []
        for req in requirements or []:
            kinds = []
            for name in req:
                s, _, _ = self.spec.deref(schemes.get(name) or {}, self.spec.path)
                if s.get("type") == "apiKey" and s.get("in") == "cookie":
                    kinds.append("cookie")
                elif s.get("type") == "http" and str(s.get("scheme", "")).lower() == "bearer":
                    kinds.append("bearer")
                else:
                    kinds.append(f"unknown scheme {name}")
            got.append(" + ".join(kinds) or "none")
        if sorted(got) != sorted(auth):
            self.say(f"security accepts [{', '.join(sorted(got))}], the ontology's auth is [{', '.join(sorted(auth))}]")

    def errors(self, codes_of_action: list, responses: dict, file: Path) -> None:
        want = {(c, str(self.error_status(c))) for c in codes_of_action}
        have = set()
        for status, raw in responses.items():
            node, _, _ = self.spec.deref(raw, file)
            codes = list(node.get("x-error-codes") or [])
            if isinstance(raw, dict):
                codes += raw.get("x-error-codes") or []       # written beside the $ref
            have |= {(c, status) for c in codes}
        for code, status in sorted(want - have):
            self.say(f"error {code} is not declared under {status} (x-error-codes)")
        for code, status in sorted(have - want):
            self.say(f"error {code} is declared under {status}, the ontology does not give it to this action there")


def run(module_path: Path, spec_path: Path) -> tuple[list[str], int]:
    """(problems, exit code)."""
    findings, code = co.run([module_path], names=False)   # it compares; names are check_ontology.py's
    if code != 0:
        return [f"the ontology does not pass check_ontology.py: {f['rule']} {f['target']} {f['message']}"
                for f in findings], 2
    module, base = co.load_yaml(module_path), co.load_yaml(co.BASE)
    cannot = unsupported(module, base)
    if cannot:
        return cannot, 2
    try:
        spec = Spec(spec_path)
    except SpecError as e:
        return [str(e)], 2
    if not isinstance(spec.root, dict) or not isinstance(spec.root.get("paths"), dict):
        return [f"{spec_path} is not an OpenAPI document with paths"], 2
    try:
        problems = Comparison(module, base, spec).run()
    except Exception as e:  # noqa: BLE001  (a spec of an unexpected shape is "could not compare", never a traceback)
        return [f"could not compare the spec: {type(e).__name__}: {e}"], 2
    return problems, 1 if problems else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("ontology", type=Path, help="one module file, *.ontology.yaml")
    ap.add_argument("spec", type=Path, help="the OpenAPI file to compare with it")
    args = ap.parse_args(argv)
    problems, code = run(args.ontology, args.spec)
    for p in problems:
        print(p)
    print({0: "MATCH: the spec says what the ontology says", 1: f"DIFFERS: {len(problems)} problem(s)",
           2: "INCOMPLETE: the comparison could not run"}[code])
    return code


if __name__ == "__main__":
    sys.exit(main())
