"""Stage base.runtime: call a running, disposable instance of the service and check what only shows at runtime.

Rules checked (Group 1), with requests generated from the spec, nothing written by hand per service:

    RES-006  a request body whose JSON shape differs from the documented one gets 400 INVALID_REQUEST: for every
             object in a documented body, an array of its values (the field-by-position trap), and the other
             container swaps (object for array, null or a string for an object)
    RES-007  a JSON body just over the 1 MiB limit gets 413 PAYLOAD_TOO_LARGE, or the server closes the connection
             while the body is still being sent
    STS-003  bad input never gets 5xx: broken JSON, a wrong Content-Type, wrong scalar types, values out of range,
             unknown enum values, overlong strings, bad query parameters, garbage path IDs
    ERR-005  on every 4xx/5xx response of the run, error.trace_id equals the X-Request-Id header
    ERR-004  on every 4xx/5xx response of the run, the body holds no stack trace, SQL, file path or raw library error
    HDR-005  every operation that declares If-Match answers 400 IF_MATCH_REQUIRED without it and 412 VERSION_CONFLICT
             to the stale If-Match: "0" (versions start at 1)
    HDR-003  when the spec declares both the session cookie and a bearer scheme, a GET that needs a session answers
             400 INVALID_REQUEST to a request that carries both. Only GET: the request is otherwise valid, so a
             service that accepts it would carry out a write
    HDR-006  every response of an operation that requires a session or issues a token (x-token-issuer) has
             Cache-Control: no-store, unless the spec marks the operation x-shared-data: true; each GET also gets one
             plain request, so a success is seen
    MTH-005  a PUT body with one required field left out gets 422
    ERR-006  on every 422 response of the run, error.details lists entries with a field and an issue from the issue
             list (errors/catalog.yaml); when the probe broke known fields, every one of them is named

What it does not cover: the STS-003 case of a body ID that names another tenant's or a deleted object (needs test
data the spec does not describe), leaks on code paths the generated requests do not reach, and for RES-007 a body
sent without Content-Length (chunked), uploads, and routes that document no JSON body.

A probe whose answer cannot say anything about the body (401, 403, 404, 412 ...) is "not reached". When every
RES-006, RES-007, HDR-003, HDR-005 or MTH-005 probe of an operation is not reached, the stage reports ENG-001 for that operation: the
check could not run there, which is never a pass. HDR-005 probes of DELETE operations run last: a service that
ignores If-Match deletes the test object, which would stop every later probe on it. Give the run a session and runtime.path_params (IDs that exist) in
api-standards.config.yaml. The session is a cookie (the variable runtime.cookie_env names) or, for an API its clients
reach with a bearer token (HDR-003), that token (the variable runtime.bearer_env names); both variables are read
whatever runtime.auth says, and runtime.login_command gets the one runtime.auth names from the started instance. A
run may hold both. Each request but the HDR-003 probe carries one: the scheme the operation's security accepts, and
the one runtime.auth names when it accepts both or the spec does not say. An operation that accepts only a scheme
the run has no credential for is probed without a session, answers 401 and is reported as not reached (ENG-001).

The requests are hostile on purpose (wrong shapes, broken JSON, huge numbers): run them only against a local,
disposable instance with test data. A host that is not local needs runtime.allow_non_local: true.
"""
import copy
import errno
import http.client
import ipaddress
import json
import re
import socket
import urllib.parse
import uuid

import engine
import yaml

TOOL = "runtime"
METHODS = ("get", "post", "put", "patch", "delete")
WRITE_METHODS = ("post", "put", "patch")
MAX_SHAPE_PROBES = 15      # per operation
MAX_INPUT_PROBES = 20      # per operation
MAX_PUT_PROBES = 5         # MTH-005: required fields left out, per operation
STALE_IF_MATCH = '"0"'     # HDR-005: versions start at 1, so "0" is never current
MAX_BODY_BYTES = 1024 * 1024               # RES-007: the largest limit a service may set for a JSON body
OVERSIZE_BYTES = MAX_BODY_BYTES + 1024     # the body the RES-007 probe sends
SNIPPET = 160
# ERR-006: the issue codes of error.details, shared with docs/rules.md#error-catalog.
FIELD_PATH = re.compile(r"[a-z][a-z0-9_]*(\[\d+\]|\.[a-z][a-z0-9_]*)*")   # items[0].quantity
ISSUES = frozenset(yaml.safe_load((engine.STANDARDS / "errors" / "catalog.yaml").read_text(encoding="utf-8"))["issues"])

# 4xx answers that stop before the body is read: they say nothing about RES-006.
NOT_REACHED = {401, 403, 404, 405, 409, 412, 428, 429}
AUTH_STOPPED = {401, 403}   # a GET probe stopped here never reached the parameter parsing STS-003 is about
# HDR-005: answers that stop before the If-Match check, so they say nothing about it.
IF_MATCH_NOT_REACHED = {401, 403, 404, 405, 409, 429}
# HDR-003, both credentials: 404 may be a route that is not served. 401 and 403 are a wrong answer: the server looked.
BOTH_NOT_REACHED = {404, 405, 429}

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
    def __init__(self, status: int, headers: dict, body: bytes, error: str | None = None, reset: bool = False,
                 secrets: list[str] | None = None):
        self.secrets = secrets or []   # hidden in what is quoted from the answer; the checks judge the original
        self.status, self.headers, self.body, self.error = status, headers, body, error
        self.reset = reset   # no answer, and the server closed the connection on the request (RES-007 reads this)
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
        return self.quote(re.sub(r"\s+", " ", self.text()).strip(), SNIPPET)

    def quote(self, text: str, limit: int) -> str:
        """Text of the answer for a message. Credentials are hidden before the cut, which could leave half of one."""
        t = hide(text, self.secrets)
        return t[:limit] + ("…" if len(t) > limit else "")


def is_local(host: str) -> bool:
    host = (host or "").strip("[]").lower()
    if host == "localhost" or host.endswith((".localhost", ".test")):
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def is_reset(e: Exception) -> bool:
    """The server closed the connection: while the request was being sent, or before it answered. macOS reports a
    write to such a socket as EPROTOTYPE."""
    return isinstance(e, (BrokenPipeError, ConnectionResetError, ConnectionAbortedError)) or (
        isinstance(e, OSError) and e.errno == errno.EPROTOTYPE)


MIN_SECRET = 8   # a shorter value is not a secret, and hiding it would garble ordinary words of an answer


def secret_values(cookie: str | None, bearer: str | None) -> list[str]:
    """The forms in which a service may echo the run's credentials, longest first: as sent, URL-encoded or -decoded,
    and escaped in JSON. A part of a token (one segment of a JWT) is not recognized."""
    values = {bearer, cookie}
    for pair in (cookie or "").split(";"):
        value = pair.partition("=")[2].strip()
        values |= {value, value.strip('"')}   # a cookie parser hands a quoted value to the service without the quotes
    values = {v for v in values if v and len(v) >= MIN_SECRET}
    values |= {urllib.parse.quote(v, safe="") for v in values} | {urllib.parse.unquote(v) for v in values}
    values |= {json.dumps(v)[1:-1] for v in values} | {json.dumps(v, ensure_ascii=False)[1:-1] for v in values}
    values |= {v.replace("/", "\\/") for v in values}
    return sorted(values, key=len, reverse=True)


def hide(text: str, secrets: list[str]) -> str:
    for v in secrets:
        text = text.replace(v, "[credential]")
    return text


def header_value(value: str | None, source: str) -> str | None:
    """A credential as it goes into a header. Checked here because http.client quotes a bad value in its error."""
    value = (value or "").strip()
    if not value:
        return None
    if not re.fullmatch(r"[\x20-\x7e]+", value):
        raise RuntimeConfigError(f"{source} holds a character a header cannot carry (a line break, or not ASCII)")
    return value


class Client:
    def __init__(self, base_url: str, origin: str | None, cookie: str | None, timeout: float, bearer: str | None = None):
        u = urllib.parse.urlsplit(base_url)
        if u.scheme not in ("http", "https") or not u.hostname:
            raise RuntimeConfigError(f"runtime.base_url must be an http(s) URL, got {base_url!r}")
        self.scheme, self.host, self.port = u.scheme, u.hostname, u.port
        self.prefix = u.path.rstrip("/")
        self.origin = origin or f"{u.scheme}://{u.netloc}"
        self.cookie = cookie
        self.bearer = bearer
        self.prefer = "cookie"     # runtime.auth: the credential sent when an operation accepts both, or says nothing
        self.accept = None         # the schemes the operation being probed accepts (HDR-003); None: the spec does not say
        self.timeout = timeout
        self.sent = 0

    def credential(self) -> str | None:
        """The one credential this request carries: "cookie", "bearer" or None. Never both (HDR-003)."""
        order = [self.prefer, "bearer" if self.prefer == "cookie" else "cookie"]
        for scheme in order:
            if getattr(self, scheme) and (self.accept is None or scheme in self.accept):
                return scheme
        return None

    def url(self, path: str) -> str:
        return f"{self.scheme}://{self.host}{f':{self.port}' if self.port else ''}{path}"

    def send(self, method: str, path: str, body: bytes | None = None, content_type: str | None = None,
             headers: dict | None = None, both: tuple[str, str] | None = None) -> Response:
        """both: (cookie, bearer token) sent together, for the HDR-003 probe; otherwise credential() decides."""
        conn_cls = http.client.HTTPSConnection if self.scheme == "https" else http.client.HTTPConnection
        conn = conn_cls(self.host, self.port, timeout=self.timeout)
        h = {"Accept": "application/json", "Origin": self.origin, **(headers or {})}
        scheme = None if both else self.credential()
        if both:
            h["Cookie"], h["Authorization"] = both[0], f"Bearer {both[1]}"
        elif scheme == "cookie":
            h["Cookie"] = self.cookie
        elif scheme == "bearer":
            h["Authorization"] = f"Bearer {self.bearer}"
        if body is not None:
            h["Content-Type"] = content_type or "application/json; charset=utf-8"
        self.sent += 1
        cut = False
        try:
            conn.connect()
            try:
                conn.request(method.upper(), path, body=body, headers=h)
            except OSError as e:
                if not is_reset(e):
                    raise
                cut = True   # the server stopped reading the body; its answer may still be there to read
            r = conn.getresponse()
            data = r.read()
            return Response(r.status, {k.lower(): v for k, v in r.getheaders()}, data,
                            secrets=secret_values(self.cookie, self.bearer))
        except (OSError, http.client.HTTPException) as e:
            return Response(0, {}, b"", error=f"{type(e).__name__}: {e}", reset=cut or is_reset(e))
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


def input_probes(schema, body) -> list[tuple[str, bytes, str, tuple]]:
    """STS-003: bad input in the body. (description, raw bytes, content type, the body fields it makes invalid)."""
    j = "application/json; charset=utf-8"
    enc = lambda v: json.dumps(v).encode()  # noqa: E731
    out = [("broken JSON", b'{"probe": ', j, ()), ("an empty body", b"", j, ()), ("a text/plain body", b"probe", "text/plain", ())]
    s = flatten(schema)
    if isinstance(body, dict) and "object" in types_of(s):
        if s.get("required"):
            out.append(("an empty object (required fields missing)", b"{}", j, tuple(s["required"])))
        for k, sub in (s.get("properties") or {}).items():
            if k not in body:
                continue
            sub = flatten(sub)
            t = (types_of(sub) or [None])[0]
            bad = wrong_scalar(sub)
            if t in ("string", "integer", "number", "boolean") and bad is not None:
                out.append((f"a wrong type for body.{k}", enc({**body, k: bad}), j, (k,)))
            # ERR-006 expects body.k named only where the schema forbids the value: elsewhere the probe is valid input
            # and a 422 may be about something else (a sample ID that does not exist, STS-003).
            only = lambda forbidden: (k,) if forbidden else ()  # noqa: E731
            if t in ("integer", "number"):
                out.append((f"a number too large for body.{k}", enc({**body, k: 10 ** 30}), j,
                            only("maximum" in sub or "exclusiveMaximum" in sub)))
                out.append((f"a negative number for body.{k}", enc({**body, k: -1}), j,
                            only(sub.get("minimum", -1) >= 0 or sub.get("exclusiveMinimum", -2) >= -1)))
            if t == "string":
                if sub.get("enum"):
                    out.append((f"a value outside the enum of body.{k}", enc({**body, k: "NOT_AN_ALLOWED_VALUE"}), j, (k,)))
                elif sub.get("format") or sub.get("pattern"):
                    out.append((f"a value that breaks the format of body.{k}", enc({**body, k: "%%not-valid%%"}), j,
                                only(sub.get("pattern"))))
                out.append((f"a 100000-character string for body.{k}", enc({**body, k: "x" * 100_000}), j,
                            only(sub.get("maxLength", 100_000) < 100_000)))
    return out[:MAX_INPUT_PROBES]


def required_query(params: list[dict]) -> dict:
    """A plausible value for each required query parameter, so a GET gets past them."""
    out = {}
    for p in params:
        if p.get("in") == "query" and p.get("required") is True and p.get("name"):
            named = [e["value"] for e in (p.get("examples") or {}).values() if isinstance(e, dict) and "value" in e] \
                if isinstance(p.get("examples"), dict) else []
            v = p["example"] if "example" in p else named[0] if named else sample(p.get("schema") or {})
            v = ",".join(map(str, v)) if isinstance(v, list) else v
            out[p["name"]] = str(v).lower() if isinstance(v, bool) else v
    return out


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
        self.secrets = secret_values(client.cookie, client.bearer) if client else []
        self.found: dict = {}          # (rule, tool_id, target) -> finding
        self.counts: dict = {}         # same key -> number of requests
        self.unreached: list[tuple[str, set]] = []       # (operation, statuses) whose probes never reached the body
        self.unreached_get: list[tuple[str, set]] = []   # GET operations whose probes all stopped at authentication
        self.unreached_by: dict[str, list[tuple[str, set]]] = {"HDR-003": [], "HDR-005": [], "MTH-005": [], "RES-007": []}
        self.same_400: list[str] = []   # GETs that answer one credential and two with the same 400 (HDR-003)
        self.private: set[str] = set()   # targets whose responses must not be cached (HDR-006)
        self.accept: dict[str, set] = {}   # target -> the auth schemes that operation accepts (HDR-003)
        self.errors_seen = 0
        self.cache_checked = 0
        self.details_checked = 0
        self.oversize_sent = self.oversize_413 = self.oversize_closed = 0   # RES-007

    def add(self, rule: str, tool_id: str, target: str, location: str, message: str):
        message = hide(message, self.secrets)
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
        if leak(text[:20_000]):
            # quoted from the hidden text: a match in the original can end inside a credential, which then stays in part
            m = leak(hide(text, r.secrets)[:20_000])
            shown = r.quote(m.group(0), 80) if m else "[credential]"
            self.add("ERR-004", "err-004", target, location,
                     f"{what}: the {r.status} response shows technical details ({shown!r}): {r.snippet()}")

    def details(self, r: Response, target: str, location: str, what: str, fields: tuple):
        """ERR-006 on every 422 of the run; fields are the body fields the probe made invalid."""
        if r.status != 422:
            return
        self.details_checked += 1
        err = r.error_body()
        d = err.get("details") if err else None
        problem = None
        if not isinstance(d, list) or not d:
            problem = (f"error.details is {r.quote(json.dumps(d), 60)}; a 422 must list one entry per invalid field")
        else:
            bad = [e for e in d if not (isinstance(e, dict) and isinstance(e.get("field"), str)
                                        and FIELD_PATH.fullmatch(e["field"]) and e.get("issue") in ISSUES)]
            if bad:
                problem = (f"the details entry {r.quote(json.dumps(bad[0], ensure_ascii=False), 100)} needs field (the path "
                           f"in the body, like items[0].quantity) and an issue from the issue list ({', '.join(sorted(ISSUES))})")
            else:
                named = [e["field"] for e in d]
                missing = [k for k in fields if not any(n == k or n.startswith((k + ".", k + "[")) for n in named)]
                if missing:
                    problem = (f"error.details names {', '.join(named)} but not the invalid field(s) "
                               f"{', '.join(missing)}; a 422 lists one entry per invalid field")
        if problem:
            self.add("ERR-006", "err-006", target, location, f"{what}: {problem}")

    def no_store(self, r: Response, target: str, location: str, what: str):
        """HDR-006 on every response of an operation that requires a session or issues a token."""
        if r.status == 0 or target not in self.private:
            return
        self.cache_checked += 1
        value = r.headers.get("cache-control")
        directives = {d.strip().split("=")[0].lower() for d in (value or "").split(",")}
        if "no-store" not in directives:
            self.add("HDR-006", "hdr-006", target, location,
                     f"{what}: {r.status} with Cache-Control {value!r}; a response of an operation that requires a "
                     "session or issues a token must have Cache-Control: no-store (x-shared-data: true in the spec exempts "
                     "shared data, never a token issuer)")

    def call(self, method, path, target, what, sts: bool = True, fields: tuple = (), **kw) -> Response:
        self.client.accept = self.accept.get(target)
        r = self.client.send(method, path, **kw)
        location = f"{method.upper()} {self.client.url(path)}"
        self.no_store(r, target, location, what)
        self.details(r, target, location, what, fields)
        if not sts:
            self.observe(r, target, location, what)
            return r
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


def needs_session(doc: dict, op: dict) -> bool:
    """The operation requires a session: its security, or the spec's, names a scheme."""
    sec = op.get("security", doc.get("security"))
    return isinstance(sec, list) and any(isinstance(r, dict) and r for r in sec)


def is_private(doc: dict, op: dict) -> bool:
    """HDR-006: its responses must not be cached. A token issuer always; an operation that requires a session unless
    the spec marks its data shared."""
    return op.get("x-token-issuer") is True or (needs_session(doc, op) and op.get("x-shared-data") is not True)


def declares_if_match(params: list[dict]) -> bool:
    return any(p.get("in") == "header" and str(p.get("name", "")).lower() == "if-match" for p in params)


def without_if_match(headers: dict) -> dict:
    return {k: v for k, v in headers.items() if k.lower() != "if-match"}


def if_match_probes(run: "Run", method: str, url_path: str, target: str, op_name: str, op: dict, params: list[dict]):
    """HDR-005: once without If-Match, once with a stale one."""
    schema = json_schema(op)
    body = json.dumps(sample(schema)).encode() if schema is not None and method != "delete" else None
    base = without_if_match(operation_headers(params))
    cases = [("without If-Match", base, 400, "IF_MATCH_REQUIRED"),
             (f"with the stale If-Match: {STALE_IF_MATCH}", {**base, "If-Match": STALE_IF_MATCH}, 412, "VERSION_CONFLICT")]
    reached, statuses = 0, []
    for what, headers, want_status, want_code in cases:
        r = run.call(method, url_path, target, f"HDR-005 probe, {what}", body=body, headers=headers)
        statuses.append(r.status)
        code = (r.error_body() or {}).get("code")
        if r.status == 0 or r.status >= 500:
            reached += 1   # reported as STS-003
        elif r.status in IF_MATCH_NOT_REACHED:
            continue
        else:
            reached += 1
            if (r.status, code) != (want_status, want_code):
                got = f"{r.status} {code or ''}".strip()
                run.add("HDR-005", "hdr-005", target, f"{method.upper()} {run.client.url(url_path)}",
                        f"{op_name} {what}: got {got}, expected {want_status} {want_code}: {r.snippet()}")
    if statuses and not reached:
        run.unreached_by["HDR-005"].append((op_name, set(statuses)))


def put_probes(run: "Run", url_path: str, target: str, op_name: str, schema, body, params: list[dict]):
    """MTH-005: the documented PUT body with one required field left out must get 422."""
    s = flatten(schema)
    if not isinstance(body, dict) or "object" not in types_of(s):
        return
    fields = [k for k in s.get("required") or [] if k in body][:MAX_PUT_PROBES]
    reached, statuses = 0, []
    for k in fields:
        partial = {n: v for n, v in body.items() if n != k}
        r = run.call("put", url_path, target, f"MTH-005 probe, body.{k} left out", body=json.dumps(partial).encode(),
                     fields=(k,), headers=operation_headers(params))
        statuses.append(r.status)
        err = r.error_body() or {}
        if r.status == 0 or r.status >= 500:
            reached += 1   # reported as STS-003
        elif r.status in NOT_REACHED or (r.status == 400 and err.get("code") == "IF_MATCH_REQUIRED"):
            continue
        else:
            reached += 1
            if r.status != 422:
                got = f"{r.status} {err.get('code') or ''}".strip()
                run.add("MTH-005", "mth-005", target, f"PUT {run.client.url(url_path)}",
                        f"{op_name} with the required field body.{k} left out: got {got}, expected 422 "
                        f"VALIDATION_FAILED; PUT replaces the whole resource: {r.snippet()}")
    if statuses and not reached:
        run.unreached_by["MTH-005"].append((op_name, set(statuses)))


def oversize_body() -> bytes:
    """RES-007: valid JSON of OVERSIZE_BYTES bytes. It holds no documented field, so a server without a limit that
    reads it does not create anything from it."""
    head, tail = b'{"probe_padding": "', b'"}'
    return head + b"x" * (OVERSIZE_BYTES - len(head) - len(tail)) + tail


def body_limit_probe(run: "Run", method: str, url_path: str, target: str, op_name: str, params: list[dict]):
    """RES-007: a JSON body over the limit must get 413, or the server closes the connection on it."""
    what = f"RES-007 probe, a JSON body of {OVERSIZE_BYTES} bytes"
    r = run.call(method, url_path, target, what, sts=False, body=oversize_body(), headers=operation_headers(params))
    run.oversize_sent += 1
    location = f"{method.upper()} {run.client.url(url_path)}"
    err = r.error_body() or {}
    if r.status == 0 and r.reset:
        run.oversize_closed += 1
    elif r.status == 0:
        run.add("STS-003", "sts-003-no-answer", target, location, f"{what}: no HTTP answer ({r.error}); bad input must get a 4xx")
    elif r.status >= 500:
        run.add("STS-003", "sts-003", target, location, f"{what}: got {r.status}, bad input must get a 4xx: {r.snippet()}")
    elif r.status == 413 and err.get("code") in (None, "PAYLOAD_TOO_LARGE"):
        run.oversize_413 += 1
    elif r.status in NOT_REACHED or (r.status == 400 and err.get("code") == "IF_MATCH_REQUIRED"):
        run.unreached_by["RES-007"].append((op_name, {r.status}))
    else:
        got = f"{r.status} {err.get('code') or ''}".strip()
        run.add("RES-007", "res-007", target, location,
                f"{op_name} read a JSON body of {OVERSIZE_BYTES} bytes: got {got}, expected 413 PAYLOAD_TOO_LARGE; "
                f"a JSON body over {MAX_BODY_BYTES} bytes (1 MiB) is refused before it is read: {r.snippet()}")


def declared_schemes(doc: dict) -> dict[str, dict]:
    """The HDR-003 schemes the spec declares: {"cookie": scheme, "bearer": scheme}."""
    components = doc.get("components")
    schemes = components.get("securitySchemes") if isinstance(components, dict) else None
    out = {}
    for s in schemes.values() if isinstance(schemes, dict) else []:
        kind = scheme_kind(s)
        if kind:
            out.setdefault(kind, s)
    return out


def scheme_kind(s) -> str | None:
    if not isinstance(s, dict):
        return None
    if s.get("type") == "apiKey" and s.get("in") == "cookie":
        return "cookie"
    return "bearer" if s.get("type") == "http" and str(s.get("scheme")).lower() == "bearer" else None


def both_credentials_probe(run: "Run", declared: dict, url_path: str, target: str, op_name: str, params: list[dict],
                           plain: Response):
    """HDR-003: the cookie and Authorization together get 400 before either is looked at, so a made-up value stands in
    for a credential the run does not hold. A made-up cookie goes under both names the rule allows, because a local
    HTTP instance uses <session_cookie_name>_dev. plain is the answer to the same request with one credential."""
    name = str(declared["cookie"].get("name") or "session")
    cookie = run.client.cookie or f"{name}=api-standards-probe; {name.removeprefix('__Host-')}_dev=api-standards-probe"
    r = run.call("get", url_path, target, "HDR-003 probe, the session cookie and a bearer token together", sts=False,
                 headers=operation_headers(params), both=(cookie, run.client.bearer or "api-standards-probe"))
    code = (r.error_body() or {}).get("code")
    if r.status == 400 and code in (None, "INVALID_REQUEST"):
        if plain.status == 400 and (plain.error_body() or {}).get("message") == (r.error_body() or {}).get("message"):
            run.same_400.append(op_name)   # refused for something else in the request, or a message that says nothing
        return
    if r.status in BOTH_NOT_REACHED:
        run.unreached_by["HDR-003"].append((op_name, {r.status}))
        return
    got = f"{r.status} {code or ''}".strip() if r.status else f"no HTTP answer ({r.error})"
    run.add("HDR-003", "hdr-003-both", target, f"GET {run.client.url(url_path)}",
            f"{op_name} with the session cookie and a bearer token together: got {got}, expected 400 INVALID_REQUEST "
            f"whatever the two values are; the server must not choose one: {r.snippet()}")


def accepted_schemes(doc: dict, op: dict) -> set | None:
    """The HDR-003 schemes the operation accepts, from its security (or the spec's): "cookie", "bearer" or both.
    None when it needs no session or names only schemes the conventions do not know: the run then sends the
    credential runtime.auth names, as it always did. A token issuer never accepts the session cookie, so a public
    one accepts nothing (an empty set)."""
    sec = op.get("security", doc.get("security"))
    components = doc.get("components")
    schemes = (components.get("securitySchemes") if isinstance(components, dict) else None) or {}
    out = set()
    for requirement in sec if isinstance(sec, list) else []:
        for name in requirement if isinstance(requirement, dict) else []:
            kind = scheme_kind(schemes.get(name) if isinstance(schemes, dict) else None)
            if kind:
                out.add(kind)
    if op.get("x-token-issuer") is True:
        return out - {"cookie"}
    return out or None


def check_spec(doc: dict, spec_name: str, client: Client, path_params: dict) -> tuple[list[dict], list[str]]:
    """All probes for one resolved spec. (findings, notes)."""
    run = Run(spec_name, client)
    prefix = server_prefix(doc)
    if client.prefix.endswith(prefix):
        prefix = ""
    base = client.prefix + prefix
    notes = []
    shape_ok = shape_total = 0
    deferred = []   # HDR-005 probes of DELETE operations, run last
    declared = declared_schemes(doc)
    no_credential: dict[str, list[str]] = {}   # scheme(s) the run has no credential for -> the operations that need one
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
            if is_private(doc, op):
                run.private.add(target)
            accepts = accepted_schemes(doc, op)
            if accepts is not None:
                run.accept[target] = accepts
                sec = op.get("security", doc.get("security"))
                optional = isinstance(sec, list) and {} in sec   # it also accepts no credential
                # a run with no credential at all is reported once, by the caller
                if accepts and not optional and (client.cookie or client.bearer) and not any(getattr(client, s) for s in accepts):
                    no_credential.setdefault(" or ".join(sorted(accepts)), []).append(op_name)
            if method in ("patch", "put", "delete") and declares_if_match(params):
                probe = (run, method, url_path, target, op_name, op, params)
                if method == "delete":
                    deferred.append(probe)
                else:
                    if_match_probes(*probe)

            if method in WRITE_METHODS:
                schema = json_schema(op)
                if schema is None:
                    continue
                body = sample(schema)
                if method == "put":
                    put_probes(run, url_path, target, op_name, schema, body, params)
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
                    run.unreached.append((op_name, set(statuses)))
                for what, raw, ctype, fields in input_probes(schema, body):
                    run.call(method, url_path, target, f"STS-003 probe, {what}", body=raw, content_type=ctype,
                             fields=fields, headers=operation_headers(params))
                body_limit_probe(run, method, url_path, target, op_name, params)
            elif method == "get":
                needed = required_query(params)
                plain_url = f"{url_path}?{urllib.parse.urlencode(needed)}" if needed else url_path
                plain = run.call("get", plain_url, target, "a plain GET", sts=False, headers=operation_headers(params))
                statuses = [plain.status]
                if len(declared) == 2 and needs_session(doc, op):
                    both_credentials_probe(run, declared, plain_url, target, op_name, params, plain)
                for name in needed:
                    rest = urllib.parse.urlencode({k: v for k, v in needed.items() if k != name})
                    statuses.append(run.call("get", f"{url_path}?{rest}" if rest else url_path, target,
                                             f"STS-003 probe, without the required {name}", headers=operation_headers(params)).status)
                for what, query in query_probes(params):
                    statuses.append(run.call("get", f"{url_path}?{urllib.parse.urlencode({**needed, **query})}", target,
                                             f"STS-003 probe, {what}", headers=operation_headers(params)).status)
                names = re.findall(r"\{([^}]+)\}", path)
                for name in names[-1:]:
                    for garbage in GARBAGE_IDS:
                        bad_path = base + fill_path(path, params, path_params, {name: garbage})
                        bad_path += f"?{urllib.parse.urlencode(needed)}" if needed else ""
                        statuses.append(run.call("get", bad_path, target,
                                                 f"STS-003 probe, path parameter {name}={garbage[:20]!r}",
                                                 headers=operation_headers(params)).status)
                if statuses and all(s in AUTH_STOPPED for s in statuses):
                    run.unreached_get.append((op_name, set(statuses)))

    for probe in deferred:
        if_match_probes(*probe)

    out = run.findings()
    for rule, stops in run.unreached_by.items():
        if stops:
            out.append(engine.engine_failure(
                TOOL, f"not checked (the check did not reach the handler, the tool did not fail): {rule} on "
                      f"{len(stops)} operation(s), every probe was answered before the rule could show: "
                      f"{stop_list(stops)}. Why, and what lets the probes through: {stop_hint(stops)}", spec_name))
    if run.unreached:
        out.append(engine.engine_failure(
            TOOL, f"not checked (the check did not reach the handler, the tool did not fail): RES-006 on "
                  f"{len(run.unreached)} operation(s), every probe was answered before the body was read: "
                  f"{stop_list(run.unreached)}. Why, and what lets the probes through: {stop_hint(run.unreached)}",
            spec_name))
    if run.unreached_get:
        out.append(engine.engine_failure(
            TOOL, f"not checked (the check did not reach the handler, the tool did not fail): STS-003 on "
                  f"{len(run.unreached_get)} GET operation(s), every probe was refused before the parameters were read: "
                  f"{stop_list(run.unreached_get, 10)}. Why, and what lets the probes through: "
                  f"{stop_hint(run.unreached_get)}", spec_name))
    if client.sent == 0:
        out.append(engine.engine_failure(TOOL, "the spec gave nothing to probe: no write operation with a JSON body and "
                                               "no GET operation, so the runtime rules checked nothing",
                                         spec_name))
    if run.same_400:
        notes.append(f"base.runtime ({spec_name}): HDR-003 not shown on {len(run.same_400)} operation(s): the request with one "
                     "credential and the one with both got the same 400, so nothing says the two credentials were the "
                     f"reason; the independent review grades them: {', '.join(run.same_400[:10])}"
                     f"{' ...' if len(run.same_400) > 10 else ''}")
    for schemes, ops in no_credential.items():
        notes.append(f"base.runtime ({spec_name}): {len(ops)} operation(s) accept only the {schemes} scheme and the run has "
                     f"no such credential, so any request to them goes without a session: {', '.join(ops[:10])}"
                     f"{' ...' if len(ops) > 10 else ''}. {SESSION_HINT}")
    notes.append(f"base.runtime ({spec_name}): {client.sent} request(s), {shape_total} RES-006 probe(s) "
                 f"({shape_ok} answered 400), {run.errors_seen} error response(s) checked for ERR-004 and ERR-005, "
                 f"{run.cache_checked} response(s) checked for HDR-006, {run.details_checked} 422 response(s) "
                 f"checked for ERR-006, {run.oversize_sent} RES-007 probe(s) ({run.oversize_413} answered 413, "
                 f"{run.oversize_closed} refused by closing the connection). "
                 "Not covered: STS-003 for body IDs of another tenant or deleted objects; RES-007 for chunked "
                 "bodies, uploads and routes without a documented JSON body")
    return out, notes


SESSION_HINT = ("Give the run a credential for each scheme its operations accept: the session cookie in the variable "
                "runtime.cookie_env names, the bearer token in the one runtime.bearer_env names, or "
                "runtime.login_command for the scheme runtime.auth names")
# What each answer that stops a probe means, and how to let the probes through. Only the statuses seen are named.
STOP_HINTS = {
    401: f"401: the run has no valid session. {SESSION_HINT}",
    403: "403: the run's test account may not call it; give that account the permission, or log in as one that has it",
    404: "404: the path or method is not served as the spec says (see the route coverage step), or an ID in "
         "runtime.path_params does not exist in the test data",
    405: "405: the method is not served on that path, as the spec says it is",
    409: "409: the test data is in a state the operation refuses; give runtime.path_params an ID in a usable state",
    412: "412 or IF_MATCH_REQUIRED: the operation needs If-Match, which the run cannot know for an object it did not read",
    428: "428: the operation needs a precondition header the run does not send",
    429: "429: the instance rate-limited the run; raise its limit for the test instance",
}


def stop_hint(stops: list[tuple[str, set]]) -> str:
    """The hints for the statuses these operations stopped at, most common cause first."""
    seen = set().union(*(s for _, s in stops)) if stops else set()
    if 400 in seen:
        seen = (seen - {400}) | {412}   # 400 is only a stop when its code is IF_MATCH_REQUIRED
    return " ".join(f"[{STOP_HINTS[s]}]" for s in sorted(seen) if s in STOP_HINTS)


def stop_list(stops: list[tuple[str, set]], limit: int | None = None) -> str:
    shown = stops[:limit] if limit else stops
    text = "; ".join(f"{op} (got {', '.join(str(s) for s in sorted(st))})" for op, st in shown)
    return text + (" ..." if limit and len(stops) > limit else "")


def client_from_config(rt: dict, base_url: str | None, environ: dict) -> Client:
    base_url = base_url or rt.get("base_url")
    if not base_url:
        raise RuntimeConfigError("no runtime.base_url in api-standards.config.yaml and no --runtime-url")
    host = urllib.parse.urlsplit(base_url).hostname or ""
    if not is_local(host) and not rt.get("allow_non_local"):
        raise RuntimeConfigError(f"{base_url} is not a local host; the probes send hostile requests, so they run only "
                                 "against a disposable instance. Set runtime.allow_non_local: true if this host is one")
    client = Client(base_url, rt.get("origin"), None, float(rt.get("timeout_seconds") or 10))
    client.prefer = "bearer" if rt.get("auth") == "bearer" else "cookie"
    client.cookie = header_value(environ.get(rt.get("cookie_env") or ""), f"${rt.get('cookie_env')}")
    client.bearer = header_value(environ.get(rt.get("bearer_env") or ""), f"${rt.get('bearer_env')}")
    return client


def set_session(client: Client, rt: dict, value: str | None) -> None:
    """What runtime.login_command printed: a cookie ("name=value") or, with runtime.auth: bearer, a bearer token."""
    value = header_value(value, "the session runtime.login_command printed")
    if rt.get("auth") == "bearer":
        client.bearer = value
    else:
        client.cookie = value


LOGIN_TIMEOUT = 60


def login(client: Client, rt: dict, root, environ: dict) -> None:
    """runtime.login_command, once the instance answers: its last non-empty output line is the session (a cookie
    "name=value", or the bearer token with runtime.auth: bearer). The value is never written to a file or a finding."""
    import subprocess
    env = {**environ, "API_STANDARDS_BASE_URL": client.url(client.prefix), "API_STANDARDS_ORIGIN": client.origin}
    try:
        done = subprocess.run(rt["login_command"], shell=True, cwd=root, env=env, capture_output=True, text=True,
                              timeout=LOGIN_TIMEOUT)
    except subprocess.TimeoutExpired:
        raise RuntimeConfigError(f"runtime.login_command did not finish within {LOGIN_TIMEOUT} s")
    lines = [ln.strip() for ln in done.stdout.splitlines() if ln.strip()]
    if done.returncode != 0 or not lines:
        why = f"exited with {done.returncode}" if done.returncode != 0 else "printed nothing"
        said = hide(done.stderr.strip(), secret_values(client.cookie, client.bearer))   # before the cut
        raise RuntimeConfigError(f"runtime.login_command {why}; it must print the session on its last line. "
                                 f"Its error output: {said[-400:] or '(none)'}")
    set_session(client, rt, lines[-1])


def preflight(client: Client) -> None:
    """The service must answer at all; otherwise every probe would be noise."""
    try:
        socket.create_connection((client.host, client.port or (443 if client.scheme == "https" else 80)),
                                 timeout=client.timeout).close()
    except OSError as e:
        raise RuntimeConfigError(f"cannot connect to {client.url('')}: {e}; start the service first") from e
