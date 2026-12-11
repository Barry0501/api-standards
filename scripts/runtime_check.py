"""Stage base.runtime: call a running, disposable instance of the service and check what only shows at runtime.

Rules checked (Group 1), with requests generated from the spec, nothing written by hand per service:

    RES-006  a request body whose JSON shape differs from the documented one gets 400 INVALID_REQUEST: for every
             object in a documented body, an array of its values (the field-by-position trap), and the other
             container swaps (object for array, null or a string for an object)
    STS-003  bad input never gets 5xx: broken JSON, a wrong Content-Type, wrong scalar types, values out of range,
             unknown enum values, overlong strings, bad query parameters, garbage path IDs
    ERR-005  on every 4xx/5xx response of the run, error.trace_id equals the X-Request-Id header
    ERR-004  on every 4xx/5xx response of the run, the body holds no stack trace, SQL, file path or raw library error

What it does not cover: the STS-003 case of a body ID that names another tenant's or a deleted object (needs test
data the spec does not describe), and leaks on code paths the generated requests do not reach.

A probe whose answer cannot say anything about the body (401, 403, 404, 412 ...) is "not reached". When every
RES-006 probe of an operation is not reached, the stage reports ENG-001 for that operation: the check could not run
there, which is never a pass. Set runtime.cookie_env (a session) and runtime.path_params (IDs that exist) in
api-standards.config.yaml.

The requests are hostile on purpose (wrong shapes, broken JSON, huge numbers): run them only against a local,
disposable instance with test data. A host that is not local needs runtime.allow_non_local: true.
"""
import copy
import http.client
import ipaddress
import json
import re
import socket
import urllib.parse
import uuid

import engine

TOOL = "runtime"
METHODS = ("get", "post", "put", "patch", "delete")
WRITE_METHODS = ("post", "put", "patch")
MAX_SHAPE_PROBES = 15      # per operation
MAX_INPUT_PROBES = 20      # per operation
SNIPPET = 160

# 4xx answers that stop before the body is read: they say nothing about RES-006.
NOT_REACHED = {401, 403, 404, 405, 409, 412, 428, 429}

# Technical details that must never reach a client (ERR-004). Kept narrow, so a business message does not match:
# "Please select a value from the list" is not SQL, "SELECT o.id FROM orders" is.
TECH = [
    re.compile(r"Traceback \(most recent call last\)|File \"[^\"]+\", line \d+|panicked at|stack backtrace"
               r"|goroutine \d+ \[|\bat [\w.$<>]+ \([^()]*:\d+:\d+\)|\bat [\w.$]+\([\w$]+\.(?:java|kt|cs):\d+\)"
               r"|\.(?:py|js|ts|mjs|cjs|go|rs|java|rb|php|cs):\d+"),
    re.compile(r"\bSELECT\s+(?:\*|DISTINCT\b|[\w\"`]+\.[\w\"`*]+|[\w\"`]+\s*,)|\bINSERT INTO\b|\bUPDATE\s+[\w\"`.]+\s+SET\b"
               r"|\bDELETE FROM\b|\bselect\s+[\w\"`]+\.[\w\"`*]+.*?\bfrom\b"),
    re.compile(r"SQLSTATE|syntax error at or near|duplicate key value violates|violates (?:foreign key|not-null|unique|check) constraint"
               r"|ORA-\d{5}|\b(?:psycopg2?|sqlalchemy|asyncpg|sqlx|diesel|sequelize|prisma|typeorm|knex|hibernate|mongoose|pymysql)\b"
               r"|Cannot read propert(?:y|ies) of (?:undefined|null)|undefined is not a function|\bECONNREFUSED\b|\bETIMEDOUT\b",
               re.I),
    re.compile(r"\b(?:NullPointerException|IllegalArgumentException|IllegalStateException|TypeError|ValueError|KeyError"
               r"|AttributeError|IndexError|ReferenceError|RangeError|ZeroDivisionError|IntegrityError|OperationalError"
               r"|ProgrammingError|DataError)\b"),
    re.compile(r"(?:^|[\s\"'(])/(?:home|Users|usr|var|opt|srv|app|root|tmp)/[\w.-]+/|[A-Za-z]:\\{1,2}(?:Users|Windows|inetpub|app)\b"),
]


def leak(text: str):
    for rx in TECH:
        m = rx.search(text)
        if m:
            return m
    return None


class RuntimeConfigError(Exception):
    """The stage cannot run with this configuration (→ ENG-001)."""


# ---------- HTTP ----------

class Response:
    def __init__(self, status: int, headers: dict, body: bytes, error: str | None = None):
        self.status, self.headers, self.body, self.error = status, headers, body, error
        self.json = None
        if body:
            try:
                self.json = json.loads(body.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                pass

    def text(self) -> str:
        return self.body.decode("utf-8", errors="replace")

    def error_body(self) -> dict | None:
        e = self.json.get("error") if isinstance(self.json, dict) else None
        return e if isinstance(e, dict) else None

    def snippet(self) -> str:
        t = re.sub(r"\s+", " ", self.text()).strip()
        return t[:SNIPPET] + ("…" if len(t) > SNIPPET else "")


def is_local(host: str) -> bool:
    host = (host or "").strip("[]").lower()
    if host == "localhost" or host.endswith((".localhost", ".test")):
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


class Client:
    def __init__(self, base_url: str, origin: str | None, cookie: str | None, timeout: float):
        u = urllib.parse.urlsplit(base_url)
        if u.scheme not in ("http", "https") or not u.hostname:
            raise RuntimeConfigError(f"runtime.base_url must be an http(s) URL, got {base_url!r}")
        self.scheme, self.host, self.port = u.scheme, u.hostname, u.port
        self.prefix = u.path.rstrip("/")
        self.origin = origin or f"{u.scheme}://{u.netloc}"
        self.cookie = cookie
        self.timeout = timeout
        self.sent = 0

    def url(self, path: str) -> str:
        return f"{self.scheme}://{self.host}{f':{self.port}' if self.port else ''}{path}"

    def send(self, method: str, path: str, body: bytes | None = None, content_type: str | None = None,
             headers: dict | None = None) -> Response:
        conn_cls = http.client.HTTPSConnection if self.scheme == "https" else http.client.HTTPConnection
        conn = conn_cls(self.host, self.port, timeout=self.timeout)
        h = {"Accept": "application/json", "Origin": self.origin, **(headers or {})}
        if self.cookie:
            h["Cookie"] = self.cookie
        if body is not None:
            h["Content-Type"] = content_type or "application/json; charset=utf-8"
        self.sent += 1
        try:
            conn.request(method.upper(), path, body=body, headers=h)
            r = conn.getresponse()
            data = r.read()
            return Response(r.status, {k.lower(): v for k, v in r.getheaders()}, data)
        except (OSError, http.client.HTTPException) as e:
            return Response(0, {}, b"", error=f"{type(e).__name__}: {e}")
        finally:
            conn.close()


# ---------- the spec ----------

def server_prefix(doc: dict) -> str:
    servers = doc.get("servers") or []
    url = str((servers[0] or {}).get("url", "")) if servers and isinstance(servers[0], dict) else ""
    return urllib.parse.urlsplit(url).path.rstrip("/") if url else ""


def types_of(schema) -> list:
    t = schema.get("type") if isinstance(schema, dict) else None
    if isinstance(t, list):
        return [x for x in t if x != "null"]
    if t:
        return [t]
    if isinstance(schema, dict):
        if "properties" in schema:
            return ["object"]
        if "items" in schema:
            return ["array"]
    return []


def nullable(schema) -> bool:
    t = schema.get("type") if isinstance(schema, dict) else None
    return (isinstance(t, list) and "null" in t) or bool(isinstance(schema, dict) and schema.get("nullable"))


def flatten(schema):
    """allOf merged, oneOf/anyOf: the first option that is not null."""
    if not isinstance(schema, dict):
        return {}
    if "allOf" in schema:
        merged = {k: v for k, v in schema.items() if k != "allOf"}
        for part in schema["allOf"]:
            part = flatten(part)
            merged.setdefault("properties", {}).update(part.get("properties") or {})
            merged["required"] = sorted(set(merged.get("required") or []) | set(part.get("required") or []))
            for k, v in part.items():
                if k not in ("properties", "required"):
                    merged.setdefault(k, v)
        return merged
    for key in ("oneOf", "anyOf"):
        if key in schema:
            options = [flatten(o) for o in schema[key] if types_of(o) or not (isinstance(o, dict) and o.get("type") == "null")]
            base = {k: v for k, v in schema.items() if k != key}
            return {**(options[0] if options else {}), **base}
    return schema


def sample(schema, depth: int = 0):
    """A plausible valid value for a schema (examples and defaults first)."""
    s = flatten(schema)
    if depth > 6:
        return None
    for k in ("example", "default", "const"):
        if k in s:
            return copy.deepcopy(s[k])
    if isinstance(s.get("examples"), list) and s["examples"]:
        return copy.deepcopy(s["examples"][0])
    if isinstance(s.get("enum"), list) and s["enum"]:
        return next((e for e in s["enum"] if e is not None), None)
    t = (types_of(s) or ["string"])[0]
    if t == "object":
        return {k: sample(v, depth + 1) for k, v in (s.get("properties") or {}).items()
                if not (isinstance(v, dict) and v.get("readOnly"))}
    if t == "array":
        return [sample(s.get("items") or {}, depth + 1)]
    if t == "integer":
        return int(s.get("minimum", 1))
    if t == "number":
        return s.get("minimum", 1)
    if t == "boolean":
        return True
    fmt = s.get("format")
    return {"date-time": "2026-01-01T00:00:00Z", "date": "2026-01-01", "uuid": "00000000-0000-4000-8000-000000000000",
            "email": "probe@example.test", "uri": "https://example.test/probe"}.get(fmt) or "p" * max(int(s.get("minLength", 5)), 1)


def json_schema(op: dict):
    content = ((op.get("requestBody") or {}).get("content") or {})
    for media, m in content.items():
        if media.split(";")[0].strip() in ("application/json",) or media.endswith("+json"):
            return (m or {}).get("schema") or {}
    return None


# ---------- probes ----------

def set_at(root, path: tuple, value):
    if not path:
        return value
    node = root
    for p in path[:-1]:
        node = node[p]
    node[path[-1]] = value
    return root


def show(path: tuple) -> str:
    out = "body"
    for p in path:
        out += f"[{p}]" if isinstance(p, int) else f".{p}"
    return out


def containers(schema, value, path=()):
    """(path, 'object'|'array', schema) for every container in the sample, outermost first."""
    s = flatten(schema)
    t = types_of(s)
    if "object" in t and isinstance(value, dict):
        yield path, "object", s
        for k, sub in (s.get("properties") or {}).items():
            if k in value:
                yield from containers(sub, value[k], path + (k,))
    elif "array" in t and isinstance(value, list):
        yield path, "array", s
        if value:
            yield from containers(s.get("items") or {}, value[0], path + (0,))


def shape_probes(schema, body) -> list[tuple[str, object]]:
    """RES-006: wrong JSON container types at every level. (description, body to send)."""
    out = []
    for path, kind, s in containers(schema, body):
        here = body
        for p in path:
            here = here[p]
        where = show(path)
        if kind == "object":
            out.append((f"an array of the values of {where} where an object is documented",
                        set_at(copy.deepcopy(body), path, list(here.values()))))
            if not path:
                out.append(("a string where the body object is documented", "probe"))
            elif not nullable(s):
                out.append((f"null for {where}, a non-nullable object", set_at(copy.deepcopy(body), path, None)))
        else:
            first = here[0] if here else "probe"
            out.append((f"an object where the array {where} is documented",
                        set_at(copy.deepcopy(body), path, first if isinstance(first, dict) else {"0": first})))
            out.append((f"a string where the array {where} is documented", set_at(copy.deepcopy(body), path, "probe")))
    return out[:MAX_SHAPE_PROBES]


def wrong_scalar(s):
    t = (types_of(s) or ["string"])[0]
    return {"string": 12345, "integer": "not-a-number", "number": "not-a-number", "boolean": "not-a-boolean"}.get(t)


def input_probes(schema, body) -> list[tuple[str, bytes, str]]:
    """STS-003: bad input in the body. (description, raw bytes, content type)."""
    j = "application/json; charset=utf-8"
    enc = lambda v: json.dumps(v).encode()  # noqa: E731
    out = [("broken JSON", b'{"probe": ', j), ("an empty body", b"", j), ("a text/plain body", b"probe", "text/plain")]
    s = flatten(schema)
    if isinstance(body, dict) and "object" in types_of(s):
        if s.get("required"):
            out.append(("an empty object (required fields missing)", b"{}", j))
        for k, sub in (s.get("properties") or {}).items():
            if k not in body:
                continue
            sub = flatten(sub)
            t = (types_of(sub) or [None])[0]
            bad = wrong_scalar(sub)
            if t in ("string", "integer", "number", "boolean") and bad is not None:
                out.append((f"a wrong type for body.{k}", enc({**body, k: bad}), j))
            if t in ("integer", "number"):
                out.append((f"a number too large for body.{k}", enc({**body, k: 10 ** 30}), j))
                out.append((f"a negative number for body.{k}", enc({**body, k: -1}), j))
            if t == "string":
                if sub.get("enum"):
                    out.append((f"a value outside the enum of body.{k}", enc({**body, k: "NOT_AN_ALLOWED_VALUE"}), j))
                elif sub.get("format") or sub.get("pattern"):
                    out.append((f"a value that breaks the format of body.{k}", enc({**body, k: "%%not-valid%%"}), j))
                out.append((f"a 100000-character string for body.{k}", enc({**body, k: "x" * 100_000}), j))
    return out[:MAX_INPUT_PROBES]


def query_probes(params: list[dict]) -> list[tuple[str, dict]]:
    """STS-003: bad query parameters, one at a time."""
    out = []
    for p in params:
        if p.get("in") != "query":
            continue
        name, s = p["name"], flatten(p.get("schema") or {})
        t = (types_of(s) or ["string"])[0]
        if t in ("integer", "number"):
            out += [(f"{name}=abc", {name: "abc"}), (f"{name}=-1", {name: "-1"}), (f"{name}=10^30", {name: "1" + "0" * 30})]
            if "maximum" in s:
                out.append((f"{name} over its maximum", {name: str(int(s["maximum"]) + 1)}))
        elif s.get("enum") or s.get("pattern") or s.get("format"):
            out.append((f"{name} with an invalid value", {name: "%%not-valid%%"}))
        if name == "sort":
            out.append(("sort by an unknown field", {name: "not_a_field"}))
    out.append(("an undeclared query parameter", {"probe_unknown_param": "1"}))
    return out[:MAX_INPUT_PROBES]


GARBAGE_IDS = ["probe'\"<>", "-1", "1" + "0" * 30, "x" * 2000, "../../etc/passwd"]


# ---------- the run ----------

class Run:
    def __init__(self, spec_name: str, client: Client):
        self.spec = spec_name
        self.client = client
        self.found: dict = {}          # (rule, tool_id, target) -> finding
        self.counts: dict = {}         # same key -> number of requests
        self.unreached: list[str] = []
        self.errors_seen = 0

    def add(self, rule: str, tool_id: str, target: str, location: str, message: str):
        key = (rule, tool_id, target)
        self.counts[key] = self.counts.get(key, 0) + 1
        if key not in self.found:
            self.found[key] = engine.finding(rule, TOOL, tool_id, self.spec, target, location, message)

    def findings(self) -> list[dict]:
        out = []
        for key, f in self.found.items():
            n = self.counts[key]
            out.append({**f, "message": f["message"] + (f" (and {n - 1} more request(s) like it)" if n > 1 else "")})
        return out

    def observe(self, r: Response, target: str, location: str, what: str):
        """ERR-005 and ERR-004 on every error response of the run."""
        if r.status < 400:
            return
        self.errors_seen += 1
        err = r.error_body()
        rid = r.headers.get("x-request-id")
        trace = err.get("trace_id") if err else None
        if not rid or trace != rid:
            self.add("ERR-005", "err-005", target, location,
                     f"{what}: {r.status} with error.trace_id {trace!r} but X-Request-Id {rid!r}; they must be equal")
        text = json.dumps({"message": err.get("message"), "details": err.get("details")}, ensure_ascii=False) if err else r.text()
        m = leak(text[:20_000])
        if m:
            self.add("ERR-004", "err-004", target, location,
                     f"{what}: the {r.status} response shows technical details ({m.group(0)[:80]!r}): {r.snippet()}")

    def call(self, method, path, target, what, **kw) -> Response:
        r = self.client.send(method, path, **kw)
        location = f"{method.upper()} {self.client.url(path)}"
        if r.status == 0:
            self.add("STS-003", "sts-003-no-answer", target, location,
                     f"{what}: no HTTP answer ({r.error}); bad input must get a 4xx")
        elif r.status >= 500:
            self.add("STS-003", "sts-003", target, location, f"{what}: got {r.status}, bad input must get a 4xx: {r.snippet()}")
        self.observe(r, target, location, what)
        return r


def operation_headers(params: list[dict]) -> dict:
    h = {}
    for p in params:
        if p.get("in") != "header":
            continue
        name = p["name"]
        if name.lower() == "idempotency-key":
            h[name] = str(uuid.uuid4())
        elif name.lower() == "if-match":
            h[name] = '"1"'
        elif p.get("required"):
            h[name] = str(sample(p.get("schema") or {}))
    return h


def fill_path(path: str, params: list[dict], path_params: dict, override: dict | None = None) -> str:
    def value(name):
        if override and name in override:
            return override[name]
        if name in path_params:
            return str(path_params[name])
        p = next((x for x in params if x.get("in") == "path" and x.get("name") == name), {})
        s = flatten(p.get("schema") or {})
        if s.get("format") == "uuid":
            return "00000000-0000-4000-8000-000000000000"
        return "1" if (types_of(s) or ["string"])[0] == "integer" else "probe-id"
    return re.sub(r"\{([^}]+)\}", lambda m: urllib.parse.quote(value(m.group(1)), safe=""), path)


def check_spec(doc: dict, spec_name: str, client: Client, path_params: dict) -> tuple[list[dict], list[str]]:
    """All probes for one resolved spec. (findings, notes)."""
    run = Run(spec_name, client)
    prefix = server_prefix(doc)
    if client.prefix.endswith(prefix):
        prefix = ""
    base = client.prefix + prefix
    notes = []
    shape_ok = shape_total = 0
    for path, item in (doc.get("paths") or {}).items():
        if not isinstance(item, dict):
            continue
        for method in METHODS:
            op = item.get(method)
            if not isinstance(op, dict):
                continue
            params = [p for p in (item.get("parameters") or []) + (op.get("parameters") or []) if isinstance(p, dict)]
            target = engine.spec_target(spec_name, ["paths", path, method])
            url_path = base + fill_path(path, params, path_params)
            op_name = f"{method.upper()} {path}"

            if method in WRITE_METHODS:
                schema = json_schema(op)
                if schema is None:
                    continue
                body = sample(schema)
                reached, statuses = 0, []
                for what, bad in shape_probes(schema, body):
                    r = run.call(method, url_path, target, f"RES-006 probe, {what}", body=json.dumps(bad).encode(),
                                 headers=operation_headers(params))
                    shape_total += 1
                    statuses.append(r.status)
                    err = r.error_body() or {}
                    if r.status == 0 or r.status >= 500:
                        reached += 1   # reported as STS-003
                    elif r.status in NOT_REACHED or (r.status == 400 and err.get("code") == "IF_MATCH_REQUIRED"):
                        continue
                    elif r.status == 400 and err.get("code") in (None, "INVALID_REQUEST"):
                        reached += 1
                        shape_ok += 1
                    else:
                        reached += 1
                        expected = "400 INVALID_REQUEST"
                        got = f"{r.status} {err.get('code') or ''}".strip()
                        run.add("RES-006", "res-006", target, f"{method.upper()} {client.url(url_path)}",
                                f"{op_name} accepted {what}: got {got}, expected {expected}: {r.snippet()}")
                if statuses and not reached:
                    run.unreached.append(f"{op_name} (got {', '.join(str(s) for s in sorted(set(statuses)))})")
                for what, raw, ctype in input_probes(schema, body):
                    run.call(method, url_path, target, f"STS-003 probe, {what}", body=raw, content_type=ctype,
                             headers=operation_headers(params))
            elif method == "get":
                for what, query in query_probes(params):
                    run.call("get", f"{url_path}?{urllib.parse.urlencode(query)}", target, f"STS-003 probe, {what}",
                             headers=operation_headers(params))
                names = re.findall(r"\{([^}]+)\}", path)
                for name in names[-1:]:
                    for garbage in GARBAGE_IDS:
                        bad_path = base + fill_path(path, params, path_params, {name: garbage})
                        run.call("get", bad_path, target, f"STS-003 probe, path parameter {name}={garbage[:20]!r}",
                                 headers=operation_headers(params))

    out = run.findings()
    if run.unreached:
        out.append(engine.engine_failure(
            TOOL, f"RES-006 could not be checked on {len(run.unreached)} operation(s), every probe stopped before the "
                  f"body was read: {'; '.join(run.unreached)}. Give the run a session (runtime.cookie_env) and IDs that "
                  f"exist (runtime.path_params) in api-standards.config.yaml", spec_name))
    notes.append(f"base.runtime ({spec_name}): {client.sent} request(s), {shape_total} RES-006 probe(s) "
                 f"({shape_ok} answered 400), {run.errors_seen} error response(s) checked for ERR-004 and ERR-005. "
                 "Not covered: STS-003 for body IDs of another tenant or deleted objects")
    return out, notes


def client_from_config(rt: dict, base_url: str | None, environ: dict) -> Client:
    base_url = base_url or rt.get("base_url")
    if not base_url:
        raise RuntimeConfigError("no runtime.base_url in api-standards.config.yaml and no --runtime-url")
    host = urllib.parse.urlsplit(base_url).hostname or ""
    if not is_local(host) and not rt.get("allow_non_local"):
        raise RuntimeConfigError(f"{base_url} is not a local host; the probes send hostile requests, so they run only "
                                 "against a disposable instance. Set runtime.allow_non_local: true if this host is one")
    cookie = environ.get(rt.get("cookie_env") or "") or None
    return Client(base_url, rt.get("origin"), cookie, float(rt.get("timeout_seconds") or 10))


def preflight(client: Client) -> None:
    """The service must answer at all; otherwise every probe would be noise."""
    try:
        socket.create_connection((client.host, client.port or (443 if client.scheme == "https" else 80)),
                                 timeout=client.timeout).close()
    except OSError as e:
        raise RuntimeConfigError(f"cannot connect to {client.url('')}: {e}; start the service first") from e
