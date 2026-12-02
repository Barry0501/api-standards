#!/usr/bin/env python3
"""Verify an API against standard/rules/errors.yaml.

  api_check.py --spec openapi.yaml --blackbox cases.yaml [--baseline file.json] [--exceptions file.yaml]
  api_check.py --config .api-check.json

--config reads {"spec", "blackbox", "baseline", "exceptions"}; paths are relative to that file.
--exceptions lists approved exceptions: rule, where (exact location as printed), reason, approved_by.
--baseline ignores violations listed in the file, so only new ones are reported.
--write-baseline records the current violations; a person should run and review it.
A leaked canary can be neither excepted nor baselined.

Exit 0 PASS: contract and black-box both ran and found no violation of a MUST or SHOULD rule
             (not proof of compliance).
Exit 1 FAIL: rule violations.
Exit 2 CANNOT VERIFY: something required did not run. Also after --write-baseline.
"""
import argparse, datetime, email.utils, json, os, re, sys, urllib.error, urllib.parse, urllib.request
from pathlib import Path

try:
    import yaml
except ImportError:
    print("CANNOT VERIFY: PyYAML is not installed (pip install pyyaml)")
    sys.exit(2)

RULES_FILE = Path(__file__).resolve().parent.parent / "rules" / "errors.yaml"
METHODS = ("get", "put", "post", "delete", "options", "head", "patch", "trace")
STANDARD_MEMBERS = {"type", "title", "status", "detail", "instance"}
EXTENSION_NAME = re.compile(r"^[A-Za-z][A-Za-z0-9_]{2,}$")
# ERR-007: clear signatures block; ambiguous ones only warn. The list is a heuristic and never complete:
# one entry group per runtime, each with a test sample. A canary does not depend on the runtime.
LEAK_SIGNATURES = {
    "rust": [r"panicked at|stack backtrace:|called `(Option|Result)::unwrap\(\)` on"],
    "python": [r"Traceback \(most recent call last\)", r"File \"[^\"]+\", line \d+, in "],
    "java/kotlin": [r"\bat [\w$./<>-]+\([\w$]+\.(java|kt):\d+\)"],
    "node": [r"\bat .+\.(js|ts|mjs|cjs):\d+:\d+"],
    "go": [r"goroutine \d+ \[[a-z ]+\]:", r"^panic: ", r"\bruntime error: "],
    ".net": [r"\bat [\w.`<>+]+\(.*\) in .+:line \d+", r"\bSystem\.\w+(\.\w+)*Exception\b"],
    "php": [r"Stack trace:\s*#0 ", r"\bPHP (Fatal|Parse) error\b"],
    "ruby": [r"\.rb:\d+:in [`']"],
    "database": [r"SQLSTATE|syntax error at or near|ORA-\d{5}",
                 r"error in your SQL syntax|Incorrect syntax near|no such (table|column): |UNIQUE constraint failed",
                 r"E11000 duplicate key|Duplicate entry '[^']*' for key|jdbc:[\w]+:[^\s\"]*password=",
                 r"violates not-null constraint|violates [\w-]+ (key )?constraint \\?\"",
                 r"relation \\?\"[\w.]+\\?\" does not exist",
                 r"\b(postgres(ql)?|mysql|mariadb|mongodb|rediss?|amqps?)(\+[\w.-]+)?://[^\s\"/@:]*:[^\s\"@]+@"],
}
LEAKS = [re.compile(p, re.M) for group in LEAK_SIGNATURES.values() for p in group]
WEAK_LEAKS = [re.compile(p) for p in (
    r"\.(rs|go|py|rb|php|cs):\d+",
    r"(/home/|/Users/|/var/www/|[A-Z]:\\\\)",
)]
WARNING = "warning: "
CANARY = "response contains canary #"
BODY_RULES = {"ERR-002", "ERR-003", "ERR-004", "ERR-006", "ERR-013"}
POINTER = re.compile(r"#(/([^~/\s]|~[01])*)*")


CASE_KINDS = {
    "unknown_route": {404}, "unsupported_method": {405}, "unknown_resource": {404},
    "no_credentials": {401}, "other_users_resource": {403, 404}, "malformed_body": {400},
    "wrong_content_type": {415}, "invalid_field": {422}, "invalid_query": {400},
}


class CannotCheck(Exception):
    pass


def load(path):
    try:
        return yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as e:
        raise CannotCheck(f"cannot read {path}: {e}")


def resolve(doc, ref):
    """The target of one local $ref."""
    if not ref.startswith("#/"):
        raise CannotCheck(f"external $ref not supported, bundle the spec first: {ref}")
    target = doc
    for part in ref[2:].split("/"):
        part = urllib.parse.unquote(part).replace("~1", "/").replace("~0", "~")
        if not isinstance(target, dict) or part not in target:
            raise CannotCheck(f"unresolved $ref: {ref}")
        target = target[part]
    return target


def deref(doc, node, seen=()):
    """Follow local $ref chains. Anything we cannot follow stops the check."""
    while isinstance(node, dict) and "$ref" in node:
        ref = node["$ref"]
        if ref in seen:
            raise CannotCheck(f"circular $ref: {ref}")
        seen += (ref,)
        node = resolve(doc, ref)
    return node


def keeps_ref_siblings(doc):
    return not str(doc.get("openapi", "")).startswith("3.0")


def intersect(a, b):
    """Allowed JSON types; None means unconstrained."""
    if a is None or b is None:
        return b if a is None else a
    return a & b


def type_set(names):
    return {t for n in names for t in (("number", "integer") if n == "number" else (n,))}


def value_type(value):
    for kind, name in ((bool, "boolean"), (int, "integer"), (float, "number"), (str, "string"),
                       (list, "array"), (dict, "object")):
        if isinstance(value, kind):
            return name
    return "null"


def combine(left, right):
    out = [{"required": a["required"] | b["required"],
            "props": {k: a["props"].get(k, []) + b["props"].get(k, [])
                      for k in {**a["props"], **b["props"]}},
            "items": a["items"] + b["items"],
            "types": intersect(a["types"], b["types"])} for a in left for b in right]
    if len(out) > 200:
        raise CannotCheck("schema has too many alternatives")
    return out


def blank(types=None):
    return {"required": set(), "props": {}, "items": [], "types": types}


def variants(doc, schema, depth=0, seen=()):
    """Return every alternative shape. allOf and $ref siblings narrow; oneOf/anyOf branch."""
    if depth > 20:
        raise CannotCheck("schema nesting too deep or recursive")
    if isinstance(schema, bool):
        return [blank(None if schema else set())]
    if schema is None:
        return [blank()]
    if not isinstance(schema, dict):
        raise CannotCheck(f"schema is not an object: {schema!r}")
    if "$ref" in schema:
        ref = schema["$ref"]
        if ref in seen:
            raise CannotCheck(f"circular $ref: {ref}")
        shapes = variants(doc, resolve(doc, ref), depth + 1, seen + (ref,))
        siblings = {k: v for k, v in schema.items() if k != "$ref"}
        if siblings and keeps_ref_siblings(doc):
            shapes = combine(shapes, variants(doc, siblings, depth + 1, seen))
        return shapes
    own = blank()
    own["required"] = set(schema.get("required") or [])
    own["props"] = {k: [v] for k, v in (schema.get("properties") or {}).items()}
    if "items" in schema:
        own["items"] = [schema["items"]]
    if "type" in schema:
        names = schema["type"] if isinstance(schema["type"], list) else [schema["type"]]
        own["types"] = type_set(names)
    values = [schema["const"]] if "const" in schema else schema.get("enum")
    if values:
        own["types"] = intersect(own["types"], {value_type(v) for v in values})
    shapes = [own]
    for part in schema.get("allOf") or []:
        shapes = combine(shapes, variants(doc, part, depth + 1, seen))
    for key in ("oneOf", "anyOf"):
        if schema.get(key):
            shapes = combine(shapes, [s for p in schema[key] for s in variants(doc, p, depth + 1, seen)])
    return shapes


def merged(doc, schemas):
    """Shapes of a value that must satisfy all the given schemas."""
    shapes = [blank()]
    for schema in schemas:
        shapes = combine(shapes, variants(doc, schema))
    return shapes


def only_type(shapes, name):
    """True if every possible shape declares exactly this type."""
    possible = [s["types"] for s in shapes if s["types"] != set()]
    return bool(possible) and all(t == {name} for t in possible)


def may_be(shapes, name):
    """True unless the declared types rule out this type or allow another one."""
    possible = [s["types"] for s in shapes if s["types"] != set()]
    return bool(possible) and all(t is None or t == {name} for t in possible)


def allows_blank_type(doc, schema):
    """True if the schema names about:blank as a fixed or listed value of type."""
    schema = deref(doc, schema)
    if not isinstance(schema, dict):
        return False
    if schema.get("const") == "about:blank" or "about:blank" in (schema.get("enum") or []):
        return True
    return any(allows_blank_type(doc, p) for k in ("allOf", "oneOf", "anyOf") for p in schema.get(k) or [])


def fixed_values(doc, schema, depth=0, seen=()):
    """Values a schema pins down with const or enum (through $ref, allOf, oneOf, anyOf); None if none."""
    if depth > 20:
        raise CannotCheck("schema nesting too deep or recursive")
    if not isinstance(schema, dict):
        return None
    out = None
    if "$ref" in schema:
        ref = schema["$ref"]
        if ref in seen:
            raise CannotCheck(f"circular $ref: {ref}")
        out = fixed_values(doc, resolve(doc, ref), depth + 1, seen + (ref,))
        if not keeps_ref_siblings(doc):
            return out
        schema = {k: v for k, v in schema.items() if k != "$ref"}

    def both(left, right):
        return right if left is None else (left if right is None else left & right)

    if "const" in schema:
        out = both(out, {schema["const"]})
    elif schema.get("enum"):
        out = both(out, set(schema["enum"]))
    for part in schema.get("allOf") or []:
        out = both(out, fixed_values(doc, part, depth + 1, seen))
    for key in ("oneOf", "anyOf"):
        if schema.get(key):
            branches = [fixed_values(doc, b, depth + 1, seen) for b in schema[key]]
            if all(b is not None for b in branches):
                out = both(out, set().union(*branches))
    return out


def path_item(doc, item):
    """Resolve a Path Item. Keys written next to $ref are kept, not dropped."""
    if isinstance(item, dict) and "$ref" in item:
        target = deref(doc, item)
        siblings = {k: v for k, v in item.items() if k not in ("$ref", "summary", "description")}
        if set(siblings) & set(target):
            raise CannotCheck(f"path item defines the same key as its $ref: {sorted(set(siblings) & set(target))}")
        return {**target, **siblings}
    return item


def media(value):
    return value.split(";")[0].strip().lower()


def check_contract(doc):
    if not isinstance(doc, dict) or not re.match(r"3\.[01](\.|$)", str(doc.get("openapi", ""))):
        raise CannotCheck("spec is not OpenAPI 3.0 or 3.1 (3.2 is not supported yet)")
    found, operations = [], 0

    def add(rule, where, msg):
        found.append((rule, where, msg))

    for path, item in (doc.get("paths") or {}).items():
        if path.startswith("x-"):
            continue
        item = path_item(doc, item)
        for method in METHODS:
            if method not in item:
                continue
            operations += 1
            op = f"{method.upper()} {path}"
            responses = {str(k): v for k, v in (item[method].get("responses") or {}).items()}
            for key in responses:
                if not re.fullmatch(r"[1-5](\d\d|XX)|default|x-.*", key):
                    raise CannotCheck(f"{op}: invalid response key '{key}'")
            errors = [k for k in responses if re.fullmatch(r"[45](\d\d|XX)|default", k)]
            if not any(k.startswith("4") for k in errors):
                add("ERR-010", op, "no 4xx response declared")
            if not {"500", "5XX", "default"} & set(errors):
                add("ERR-010", op, "no 500, 5XX or default response declared")
            if method == "head":
                continue
            if "requestBody" in item[method] and "422" not in responses:
                add("ERR-006", op, "has a request body but declares no 422")
            for code in errors:
                where = f"{op} -> {code}"
                response = deref(doc, responses[code])
                declared = {str(name).lower() for name in (response.get("headers") or {})}
                for status, header, rule in (("401", "www-authenticate", "ERR-008"), ("405", "allow", "ERR-008"),
                                             ("429", "retry-after", "ERR-009")):
                    if code == status and header not in declared:
                        add(rule, where, f"{status} response does not declare the {header} header")
                content = response.get("content") or {}
                types = {media(k): v for k, v in content.items()}
                if "application/problem+json" not in types:
                    add("ERR-001", where, "application/problem+json not declared")
                extra = set(types) - {"application/problem+json", "application/problem+xml"}
                if extra:
                    add("ERR-001", where, f"other error media types declared: {sorted(extra)}")
                if "application/problem+json" not in types:
                    continue
                schema = types["application/problem+json"].get("schema")
                if schema is None:
                    add("ERR-002", where, "no schema")
                    continue
                for shape in variants(doc, schema):
                    required, props = shape["required"], shape["props"]
                    if shape["types"] is not None and shape["types"] != {"object"}:
                        add("ERR-002", where, "the problem schema must be an object")
                    if "type" in props and not only_type(merged(doc, props["type"]), "string"):
                        add("ERR-002", where, "'type', when declared, must be a string")
                    pinned = None
                    for schema_of_status in props.get("status", []):
                        values = fixed_values(doc, schema_of_status)
                        pinned = values if pinned is None else (pinned & values if values is not None else pinned)
                    if pinned is not None and code.isdigit() and int(code) not in pinned:
                        add("ERR-003", where, f"'status' is fixed to {sorted(map(str, pinned))}, not {code}")
                    if "code" in props:
                        add("ERR-005", where, WARNING + "problem schema has a 'code' member; ERR-005 says use type")
                    if "trace_id" not in required or not only_type(merged(doc, props.get("trace_id", [])), "string"):
                        add("ERR-013", where, "'trace_id' must be required with type string")
                    for name, kind in (("title", "string"), ("status", "integer")):
                        if (name not in required or name not in props
                                or not only_type(merged(doc, props[name]), kind)):
                            add("ERR-002", where, f"'{name}' must be required with type {kind}")
                    for name in sorted(set(props) - STANDARD_MEMBERS):
                        if not EXTENSION_NAME.match(name):
                            add("ERR-004", where, f"extension name '{name}'")
                    if code == "422":
                        if ("type" not in required or "type" not in props
                                or any(allows_blank_type(doc, p) for p in props["type"])):
                            add("ERR-006", where, "'type' must be required and not about:blank")
                        errs = merged(doc, props.get("errors", []))
                        if "errors" not in required or not only_type(errs, "array"):
                            add("ERR-006", where, "'errors' must be a required array")
                            continue
                        if any(isinstance(deref(doc, e), dict) and deref(doc, e).get("maxItems") == 0
                               for e in props.get("errors", [])):
                            add("ERR-006", where, "'errors' declares maxItems 0, so it can never be non-empty")
                        for item in (i for e in errs for i in merged(doc, e["items"])):
                            if not {"detail", "pointer"} <= item["required"]:
                                add("ERR-006", where, "errors items must require detail and pointer")
                            elif not may_be([item], "object") or any(
                                    not may_be(merged(doc, item["props"].get(n, [])), "string")
                                    for n in ("detail", "pointer")):
                                add("ERR-006", where, "errors items must be objects with string detail and pointer")
    if not operations:
        raise CannotCheck("spec has no operations")
    return list(dict.fromkeys(found)), operations


def required_kinds(doc):
    """Which case kinds apply, as far as the spec shows. Call after check_contract."""
    kinds = {"unknown_route", "unsupported_method"}
    parameter_path = secured = False
    for path, item in (doc.get("paths") or {}).items():
        if path.startswith("x-"):
            continue
        item = path_item(doc, item)
        parameter_path |= "{" in path
        for method in METHODS:
            if method not in item:
                continue
            operation = item[method]
            # An empty requirement {} means anonymous access is allowed.
            security = operation.get("security", doc.get("security")) or []
            secured |= bool(security) and all(security)
            if "requestBody" in operation:
                kinds |= {"malformed_body", "wrong_content_type", "invalid_field"}
            for parameter in (item.get("parameters") or []) + (operation.get("parameters") or []):
                if deref(doc, parameter).get("in") == "query":
                    kinds.add("invalid_query")
    if parameter_path:
        kinds.add("unknown_resource")
    if secured:
        kinds.add("no_credentials")
    if parameter_path and secured:
        kinds.add("other_users_resource")
    return kinds


def strings_in(value):
    """Every key and string of decoded JSON, unescaped."""
    if isinstance(value, str):
        yield value
    elif isinstance(value, list):
        for item in value:
            yield from strings_in(item)
    elif isinstance(value, dict):
        for key, item in value.items():
            yield key
            yield from strings_in(item)


def parse_json(text):
    def reject(constant):
        raise ValueError(f"{constant} is not JSON")
    return json.loads(text, parse_constant=reject)


TOKEN = r"[!#$%&'*+.^_`|~0-9A-Za-z-]+"


def retry_after_ok(value):
    if re.fullmatch(r"\d+", value.strip()):
        return True
    try:
        return email.utils.parsedate_to_datetime(value) is not None
    except (TypeError, ValueError):
        return False


def is_absolute_uri(value):
    if not isinstance(value, str) or re.search(r"\s", value):
        return False
    try:
        return bool(urllib.parse.urlsplit(value).scheme)
    except ValueError:
        return False


CREDENTIAL_HEADERS = {"authorization", "cookie", "proxy-authorization"}


def locate(doc, base, path):
    """The (template, path item) of the spec path a request path hits, or None."""
    full = urllib.parse.urlsplit(base).path.rstrip("/") + path.split("?")[0]
    prefixes = {""} | {urllib.parse.urlsplit(str(sv.get("url", ""))).path.rstrip("/")
                       for sv in doc.get("servers") or [] if isinstance(sv, dict)}
    for prefix in prefixes:
        if not full.startswith(prefix):
            continue
        rest = full[len(prefix):] or "/"
        for template, item in (doc.get("paths") or {}).items():
            if template.startswith("x-"):
                continue
            pattern = re.sub(r"\\\{[^/]+?\\\}", "[^/]+", re.escape(template))
            if re.fullmatch(pattern, rest):
                return template, path_item(doc, item)
    return None


def check_case_links(doc, config):
    """ERR-014: a case of a kind must exercise a spec operation that fits that kind."""
    found = []
    base = expand(str(config.get("base_url", "")))
    key_headers = {str(sc.get("name", "")).lower() for sc in
                   ((doc.get("components") or {}).get("securitySchemes") or {}).values()
                   if isinstance(sc, dict) and sc.get("type") == "apiKey" and sc.get("in") == "header"}
    for case in config.get("cases") or []:
        kind = case.get("kind")
        if not kind:
            continue
        method = str(case.get("method", "")).lower()
        path = expand(str(case.get("path", "")))
        hit = locate(doc, base, path)
        item = hit[1] if hit else {}
        op = item.get(method) if hit else None
        sent = {str(k).lower() for k in (case.get("headers") or {})}
        credentials = bool(sent & (CREDENTIAL_HEADERS | key_headers))
        secured = False
        if op is not None:
            security = op.get("security", doc.get("security")) or []
            secured = bool(security) and all(security)
        queries = {k for k, _ in urllib.parse.parse_qsl(urllib.parse.urlsplit(path).query, keep_blank_values=True)}
        declared = set()
        if op is not None:
            declared = {deref(doc, x).get("name") for x in (item.get("parameters") or []) + (op.get("parameters") or [])
                        if deref(doc, x).get("in") == "query"}
        fits = {
            "unknown_route": hit is None,
            "unsupported_method": hit is not None and op is None,
            "unknown_resource": op is not None and "{" in hit[0],
            "no_credentials": op is not None and secured and not credentials,
            "other_users_resource": op is not None and "{" in hit[0] and secured and credentials,
            "malformed_body": op is not None and "requestBody" in op,
            "wrong_content_type": op is not None and "requestBody" in op,
            "invalid_field": op is not None and "requestBody" in op,
            "invalid_query": op is not None and bool(queries & declared),
        }[kind]
        if not fits:
            found.append(("ERR-014", f"case: {case.get('name')}",
                          f"a '{kind}' case must exercise a matching spec operation; "
                          f"{method.upper()} {path.split('?')[0]} does not"))
    return found


def check_response(method, status, headers, body, canaries=(), valid_utf8=True):
    """Check one observed error response. headers keys are lower case; repeated values are joined."""
    found, exercised = [], set()

    def ran(rule, ok, msg):
        exercised.add(rule)
        if not ok:
            found.append((rule, msg))

    if status == 401:
        value = headers.get("www-authenticate", "")
        ran("ERR-008", bool(value), "401 without WWW-Authenticate")
        if value:
            ran("ERR-008", re.match(TOKEN + r"(\s|$)", value) is not None,
                "WWW-Authenticate does not start with an authentication scheme")
    if status == 405:
        ran("ERR-008", "allow" in headers, "405 without Allow")
        if "allow" in headers:
            methods = [m.strip() for m in headers["allow"].split(",") if m.strip()]
            ran("ERR-008", all(re.fullmatch(TOKEN, m) for m in methods) and method not in
                [m.upper() for m in methods], "Allow is not a list of methods that excludes the request method")
    if status == 429:
        value = headers.get("retry-after", "")
        ran("ERR-009", bool(value), "429 without Retry-After")
        if value:
            ran("ERR-009", retry_after_ok(value), "Retry-After is neither seconds nor an HTTP date")
    try:  # also search decoded JSON, so escaping cannot hide a value
        decoded = list(strings_in(json.loads(body)))
    except ValueError:
        decoded = []
    raw_seen = "\n".join([body, *decoded, *headers.values()])
    seen = "\n".join([body, urllib.parse.unquote(body), *decoded, *headers, *headers.values()]).casefold()
    for number, canary in enumerate(canaries, 1):  # never print the value itself
        leaked = canary.casefold() in seen
        ran("ERR-007", not leaked, f"{CANARY}{number}")
    hits = [n for n, p in enumerate(LEAKS, 1) if p.search(raw_seen)]
    if hits:
        ran("ERR-007", False, f"response exposes implementation details (signature {hits})")
    else:
        ran("ERR-007", not any(p.search(body) for p in WEAK_LEAKS),
            WARNING + "body may expose a file path or source location")
    if method == "HEAD":
        return found, exercised
    ran("ERR-001", media(headers.get("content-type", "")) == "application/problem+json",
        f"content-type is '{headers.get('content-type', '')}'")
    try:
        problem = parse_json(body) if valid_utf8 else None
    except ValueError:
        problem = None
    if not isinstance(problem, dict):
        ran("ERR-002", False, "body is not a JSON object (valid UTF-8 JSON required)")
        return found, exercised
    kind = problem.get("type", "about:blank")
    ran("ERR-002", is_absolute_uri(kind), "type must be about:blank or an absolute URI")
    ran("ERR-002", isinstance(problem.get("title"), str), "title must be a string")
    code = problem.get("status")
    ran("ERR-002", type(code) is int, "status must be an integer")
    if type(code) is int:
        ran("ERR-003", code == status, f"status member {code} != HTTP {status}")
    for name in set(problem) - STANDARD_MEMBERS:
        ran("ERR-004", bool(EXTENSION_NAME.match(name)), f"extension name '{name}'")
    trace = problem.get("trace_id")
    ran("ERR-013", isinstance(trace, str) and bool(trace.strip()), "no trace_id string")
    if "code" in problem:
        ran("ERR-005", False, WARNING + "body has a 'code' member; ERR-005 says use type")
    if status == 422:
        ran("ERR-006", kind != "about:blank", "422 needs its own type, not about:blank")
        items = problem.get("errors")
        ok = isinstance(items, list) and bool(items) and all(
            isinstance(i, dict) and isinstance(i.get("detail"), str) and i["detail"]
            and isinstance(i.get("pointer"), str)
            and POINTER.fullmatch(i["pointer"]) for i in items)
        ran("ERR-006", ok, "422 needs a non-empty errors array with detail and pointer")
    return found, exercised


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None  # never forward credentials to another location


def expand(value):
    def sub(match):
        if match[1] not in os.environ:
            raise CannotCheck(f"environment variable {match[1]} is not set")
        return os.environ[match[1]]
    return re.sub(r"\$\{(\w+)\}", sub, value)


def check_blackbox(config, local_only=False):
    base = expand(str((config or {}).get("base_url", ""))).rstrip("/")
    if not base.startswith(("http://", "https://")):
        raise CannotCheck("base_url must start with http:// or https://")
    if local_only and urllib.parse.urlsplit(base).hostname not in ("localhost", "127.0.0.1", "::1"):
        raise CannotCheck("--local-only: base_url must point to localhost")
    cases = config.get("cases") or []
    if not cases:
        raise CannotCheck("no black-box cases")
    canaries = config.get("canaries") or []
    if not isinstance(canaries, list):
        raise CannotCheck("canaries must be a list")
    canaries = [expand(str(v)) for v in canaries]
    if any(len(v) < 8 for v in canaries):
        raise CannotCheck("each canary needs at least 8 characters, to avoid accidental matches")
    # No proxy for local targets, so a proxy setting cannot send these requests elsewhere.
    handlers = [NoRedirect] + ([urllib.request.ProxyHandler({})] if local_only else [])
    opener = urllib.request.build_opener(*handlers)
    names = [case.get("name") for case in cases]
    repeated = sorted({str(n) for n in names if names.count(n) > 1})
    if repeated:  # baselines and exceptions are matched by name
        raise CannotCheck(f"case names must be unique: {repeated}")
    found, exercised = [], set()
    for case in cases:
        missing = {"name", "method", "path", "expect_status"} - set(case)
        if missing:
            raise CannotCheck(f"case is missing {sorted(missing)}")
        expected, method = case["expect_status"], case["method"].upper()
        if type(expected) is not int or not 400 <= expected <= 599:
            raise CannotCheck(f"{case['name']}: expect_status must be 400-599")
        if "kind" in case:
            if method == "HEAD":
                raise CannotCheck(f"{case['name']}: a case with a kind cannot use HEAD, its body is never checked")
            if case["kind"] not in CASE_KINDS:
                raise CannotCheck(f"{case['name']}: unknown kind {case['kind']}")
            if expected not in CASE_KINDS[case["kind"]]:
                raise CannotCheck(f"{case['name']}: kind {case['kind']} must expect "
                                  f"{sorted(CASE_KINDS[case['kind']])}")
        if not case["path"].startswith("/"):
            raise CannotCheck(f"{case['name']}: path must start with /")
        headers = {k: expand(str(v)) for k, v in (case.get("headers") or {}).items()}
        body = case.get("body")
        if body is not None and not isinstance(body, str):
            body = json.dumps(body)
            headers.setdefault("Content-Type", "application/json")
        request = urllib.request.Request(base + expand(case["path"]), method=method, headers=headers,
                                         data=None if body is None else body.encode())
        try:
            try:
                response = opener.open(request, timeout=15)
            except urllib.error.HTTPError as e:
                response = e
            with response:
                status = response.getcode()
                got = {}
                for name, value in response.headers.items():  # keep every repeated header
                    name = name.lower()
                    got[name] = f"{got[name]}, {value}" if name in got else value
                payload = response.read(1_000_000)
                text = payload.decode("utf-8", "replace")
                try:
                    payload.decode("utf-8")
                    valid_utf8 = True
                except UnicodeDecodeError:
                    valid_utf8 = False
        except OSError as e:
            raise CannotCheck(f"{case['name']}: request failed: {e}")
        where = case["name"]
        exercised.add("ERR-012")
        if status != expected:
            found.append(("ERR-012", where, f"expected {expected}, got {status}"))
        exercised.add("ERR-011")
        if 200 <= status < 300:
            found.append(("ERR-011", where, f"failure answered with {status}"))
        if status >= 400:
            problems, ran = check_response(method, status, got, text, canaries, valid_utf8)
            exercised |= ran
            found += [(rule, where, msg) for rule, msg in problems]
    return list(dict.fromkeys(found)), exercised


def load_exceptions(path, rules):
    entries = load(path)
    if not isinstance(entries, list):
        raise CannotCheck("exceptions file must be a list")
    keys = set()
    for entry in entries:
        fields = ("rule", "where", "reason", "approved_by")
        if not isinstance(entry, dict) or not all(
                isinstance(entry.get(f), str) and entry[f].strip() for f in fields):
            raise CannotCheck(f"each exception needs non-empty {', '.join(fields)}")
        if rules.get(entry["rule"], {}).get("exceptions") != "allowed":
            raise CannotCheck(f"rule {entry['rule']} does not allow exceptions")
        keys.add((entry["rule"], entry["where"]))
    return keys


def load_baseline(path):
    data = load(path)
    fields = ("approved_by", "reason", "expires")
    if not isinstance(data, dict) or not all(isinstance(data.get(f), str) and data[f].strip() for f in fields):
        raise CannotCheck("baseline must be an object with non-empty approved_by, reason and expires, "
                          "and a list of violations")
    try:
        expires = datetime.date.fromisoformat(data["expires"])
    except ValueError:
        raise CannotCheck("baseline expires must be a date as YYYY-MM-DD")
    if expires < datetime.date.today():
        raise CannotCheck(f"baseline expired on {data['expires']}; review it and set a new date")
    listed = data.get("violations")
    if not isinstance(listed, list) or not all(isinstance(k, list) and len(k) == 3 for k in listed):
        raise CannotCheck("baseline violations must be a list of [rule, where, message]")
    return {tuple(k) for k in listed}, f"approved by {data['approved_by']}, expires {data['expires']}"


def apply_config(args):
    config = load(args.config)
    if not isinstance(config, dict) or set(config) - {"spec", "blackbox", "baseline", "exceptions"}:
        raise CannotCheck("config must be an object with only spec, blackbox, baseline, exceptions")
    for key, value in config.items():
        if not isinstance(value, str) or not value:
            raise CannotCheck(f"config: {key} must be a file path")
        if not getattr(args, key):
            setattr(args, key, str(Path(args.config).resolve().parent / value))


def verify(args, rules):
    """Return (violations, notes, problems that stopped a required part)."""
    found, notes, stopped = [], [], []
    doc, contract_ran = None, False
    if args.spec:
        try:
            doc = load(args.spec)
            problems, count = check_contract(doc)
            found += problems
            contract_ran = True
            notes.append(f"contract: ran on {count} operations")
        except CannotCheck as e:
            stopped.append(str(e))
    else:
        stopped.append("contract: NOT RUN, no spec given")
    if args.blackbox:
        try:
            config = load(args.blackbox)
            problems, exercised = check_blackbox(config, args.local_only)
            found += problems
            count = len(config.get("canaries") or [])
            notes.append(f"ERR-007 canaries: {count or 'NONE DECLARED'}")
            if not contract_ran:
                stopped.append("required cases (ERR-014): NOT CHECKED, needs a readable spec")
            else:
                exercised.add("ERR-014")
                present = {case.get("kind") for case in config["cases"]}
                found += [("ERR-014", f"case: {kind}", "required black-box case is missing")
                          for kind in sorted(required_kinds(doc) - present)]
                found += check_case_links(doc, config)
            idle = [i for i, r in rules.items() if "blackbox" in r["check"] and i not in exercised]
            notes.append(f"blackbox: not exercised by any case: {', '.join(idle) or 'none'}")
        except CannotCheck as e:
            stopped.append(str(e))
    else:
        stopped.append("blackbox: NOT RUN, no cases given")
    return found, notes, stopped


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("--config", help="project config file, such as .api-check.json")
    parser.add_argument("--spec", help="OpenAPI 3.0 or 3.1 file (YAML or JSON)")
    parser.add_argument("--blackbox", help="black-box case file; use a test environment only")
    parser.add_argument("--local-only", action="store_true", help="refuse a base_url that is not localhost")
    parser.add_argument("--baseline", help="JSON list of already known violations")
    parser.add_argument("--write-baseline", metavar="FILE", help="record current violations (not a verification)")
    parser.add_argument("--exceptions", help="YAML list of approved exceptions")
    args = parser.parse_args(argv)
    if not (args.config or args.spec or args.blackbox):
        parser.error("give --config, or --spec and --blackbox")
    try:
        if args.config:
            apply_config(args)
        rules = {r["id"]: r for r in load(RULES_FILE)["rules"]}
        found, notes, stopped = verify(args, rules)

        def is_canary(violation):  # a leaked canary can never be excused
            return violation[0] == "ERR-007" and violation[2].startswith(CANARY)

        if args.exceptions:  # applied first, so exceptions never end up in a baseline
            allowed = load_exceptions(args.exceptions, rules)
            foreign = {w for r, w in allowed if r == "ERR-001"}  # an endpoint with an externally fixed format
            excused = [f for f in found if not is_canary(f) and (
                (f[0], f[1]) in allowed or (f[1] in foreign and f[0] in BODY_RULES))]
            used = {(r, w) for r, w, _ in excused if (r, w) in allowed}
            found = [f for f in found if f not in excused]
            notes.append(f"exceptions: {len(used)} used, {len(excused)} violation(s) excused")
            notes += [f"exceptions: unused entry {r} at {w}" for r, w in sorted(allowed - used)]
        if args.write_baseline:
            if stopped or any(map(is_canary, found)):
                print("CANNOT VERIFY: baseline not written. "
                      + "; ".join(stopped or ["a canary leaked; fix that first"]))
                return 2
            Path(args.write_baseline).write_text(json.dumps({
                "approved_by": "", "reason": "", "expires": "YYYY-MM-DD",
                "violations": sorted(map(list, found))}, indent=2) + "\n", encoding="utf-8")
            print(f"baseline written: {len(found)} known violation(s). It is not valid until a person fills in "
                  "approved_by, reason and expires. This run is not a verification.")
            return 2
        if args.baseline:
            known, label = load_baseline(args.baseline)
            total = len(found)
            found = [f for f in found if f not in known or is_canary(f)]
            ignored = total - len(found)
            notes.append(f"baseline: {ignored} known violation(s) ignored ({label})")
        return report(found, notes, stopped, rules)
    except CannotCheck as e:
        print(f"CANNOT VERIFY: {e}")
    except Exception as e:  # a crash must never look like a rule violation or a pass
        print(f"CANNOT VERIFY: the checker failed on this input: {type(e).__name__}: {e}")
    return 2


def report(found, notes, stopped, rules):
    def warning(violation):
        return violation[2].startswith(WARNING)

    failures = [f for f in found if not warning(f)]
    for rule, where, msg in sorted(found, key=lambda f: (warning(f), f[0])):
        label = "WARN" if warning((rule, where, msg)) else "FAIL"
        print(f"{label} {rule} [{rules[rule]['level']}]  {where}: {msg}")
    broken = sorted({r for r, _, _ in failures})
    if broken:
        print("\nviolated rules:")
        for rule in broken:
            excuse = ("an approved exception is possible" if rules[rule].get("exceptions") == "allowed"
                      else "no exception allowed")
            print(f"{rule}: {' '.join(rules[rule]['rule'].split())}")
            print(f"  why: {' '.join(rules[rule]['why'].split())} ({excuse})")
        print()
    for note in notes:
        print(note)
    for problem in stopped:
        print(f"CANNOT VERIFY: {problem}")
    print("not decided by this tool, needs human review: "
          + ", ".join(i for i, r in rules.items() if "review" in r["check"]))
    counts = f"{len(failures)} violation(s) of {len(broken)} rule(s), {len(found) - len(failures)} warning(s)"
    if stopped:
        print(f"result: CANNOT VERIFY ({counts} in the parts that ran)")
        return 2
    if failures:
        print(f"result: FAIL ({counts})")
        return 1
    print(f"result: PASS ({counts}). Only what the checks cover; not proof of compliance.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
