"""A small in-process HTTP service that serves any OpenAPI spec, correctly or with planted faults.

Used by the base.runtime stage as its canary (like examples/bad.openapi.yaml for Spectral): the runtime checks run
against the faulty service and must report exactly CANARY_RULES, otherwise the chain is broken (ENG-001). The tests
also run it with no faults, where the checks must report nothing.

Faults:
    positional  accepts a JSON array where an object is documented, reading it by field position   (RES-006)
    crash       answers 500 to broken JSON and to odd path IDs                                     (STS-003)
    leak        error messages carry a Python traceback                                            (ERR-004)
    trace-id    error.trace_id differs from the X-Request-Id header                                (ERR-005)
    no-if-match ignores If-Match: writes without it and with a stale one                           (HDR-005)
    cache       sends no Cache-Control: no-store                                                   (HDR-006)
    put-partial a PUT body missing a required field is accepted, the field filled in               (MTH-005)
    no-details  a 422 has an empty details list                                                    (ERR-006)
    first-only  a 422 names only the first invalid field                                           (ERR-006)
    no-body-limit reads a body of any size                                                         (RES-007)
    both-credentials takes a request with the cookie and a bearer token, and picks whichever is valid (HDR-003)

With a cookie ("name=value") or a bearer token it also authenticates: an operation that needs a session answers 401
unless the request carries the right value of a scheme its security accepts. Without them it lets every request in.
It has no Origin check: no runtime probe sends a foreign Origin.

Run on its own (a demo of the runtime stage, or a stand-in service in tests):
    python3 scripts/runtime_canary.py examples/orders.openapi.yaml 8000 [fault ...]
It authenticates when API_STANDARDS_SESSION_COOKIE or API_STANDARDS_BEARER_TOKEN is set, the variables the stage reads.
"""
import json
import os
import re
import sys
import threading
from pathlib import Path
import urllib.parse
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import runtime_check as rc

FAULTS = ("positional", "crash", "leak", "trace-id", "no-if-match", "cache", "put-partial", "no-details", "first-only",
          "no-body-limit", "both-credentials")
CANARY_RULES = {"RES-006", "STS-003", "ERR-004", "ERR-005", "HDR-005", "HDR-006", "MTH-005", "ERR-006", "RES-007", "HDR-003"}
CURRENT_VERSION = '"1"'   # the ETag of every object of the fake service
LEAK = 'Traceback (most recent call last):\n  File "/app/orders/views.py", line 42, in create\npsycopg2.errors.DataError'


def problems(schema, value, path=""):
    """Every way value breaks schema: (status, field, issue, why). '400' for a wrong JSON type, '422' for a broken
    constraint; field is the path in the body (ERR-006), issue a code of the issue list."""
    s = rc.flatten(schema)
    where = path or "the body"
    if value is None:
        return [] if rc.nullable(s) or not rc.types_of(s) else [("400", path, None, f"{where} is null")]
    t = (rc.types_of(s) or [None])[0]
    ok = {"object": isinstance(value, dict), "array": isinstance(value, list), "string": isinstance(value, str),
          "boolean": isinstance(value, bool), "integer": isinstance(value, int) and not isinstance(value, bool),
          "number": isinstance(value, (int, float)) and not isinstance(value, bool)}.get(t, True)
    if not ok:
        return [("400", path, None, f"{where} must be {t}")]
    out = []
    child = lambda k: f"{path}.{k}" if path else k  # noqa: E731
    if t == "object":
        for k in s.get("required") or []:
            if k not in value:
                out.append(("422", child(k), "REQUIRED", f"{child(k)} is required"))
        for k, sub in (s.get("properties") or {}).items():
            if k in value:
                out += problems(sub, value[k], child(k))
    if t == "array":
        for i, item in enumerate(value):
            out += problems(s.get("items") or {}, item, f"{path}[{i}]")
    if t == "string":
        if "maxLength" in s and len(value) > s["maxLength"]:
            out.append(("422", path, "TOO_LONG", f"{where} is too long"))
        if s.get("enum") and value not in s["enum"]:
            out.append(("422", path, "NOT_ALLOWED_VALUE", f"{where} is not an allowed value"))
        if s.get("pattern") and not re.search(s["pattern"], value):
            out.append(("422", path, "INVALID_FORMAT", f"{where} has the wrong format"))
    if t in ("integer", "number"):
        if ("minimum" in s and value < s["minimum"]) or ("maximum" in s and value > s["maximum"]):
            out.append(("422", path, "OUT_OF_RANGE", f"{where} is out of range"))
    return out


class FakeService:
    def __init__(self, doc: dict, faults=(), port: int = 0, cookie: str | None = None, bearer: str | None = None):
        self.doc, self.faults, self.port = doc, set(faults), port
        self.cookie, self.bearer = cookie, bearer
        unknown = self.faults - set(FAULTS)
        if unknown:
            raise ValueError(f"unknown fault(s): {sorted(unknown)}")
        self.prefix = rc.server_prefix(doc)
        self.routes = []
        for path, item in (doc.get("paths") or {}).items():
            rx = re.compile("^" + re.sub(r"\\\{[^}]+\\\}", "([^/]+)", re.escape(path)) + "$")
            self.routes.append((rx, path, item))
        self.server = None
        self.served: set[str] = set()   # "GET /path" of the operations whose handler answered 200

    def __enter__(self):
        return self.start()

    def __exit__(self, *exc):
        self.stop()

    def start(self) -> str:
        svc = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                svc.handle(self, "get")

            def do_POST(self):
                svc.handle(self, "post")

            def do_PUT(self):
                svc.handle(self, "put")

            def do_PATCH(self):
                svc.handle(self, "patch")

            def do_DELETE(self):
                svc.handle(self, "delete")

        self.server = ThreadingHTTPServer(("127.0.0.1", self.port), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        return f"http://127.0.0.1:{self.server.server_address[1]}"

    def stop(self):
        if self.server:
            self.server.shutdown()
            self.server.server_close()

    # ---------- answers ----------

    def headers(self, h, status, rid):
        h.send_response(status)
        h.send_header("X-Request-Id", rid)
        if "cache" not in self.faults:
            h.send_header("Cache-Control", "no-store")

    def send(self, h, status, payload, rid):
        body = json.dumps(payload).encode() if payload is not None else b""
        self.headers(h, status, rid)
        h.send_header("Content-Type", "application/json; charset=utf-8")
        h.send_header("Content-Length", str(len(body)))
        h.end_headers()
        h.wfile.write(body)

    def error(self, h, status, code, message, rid, details=()):
        if "leak" in self.faults:
            message = f"{message}: {LEAK}"
        trace = str(uuid.uuid4()) if "trace-id" in self.faults else rid
        details = [] if "no-details" in self.faults else list(details)[:1] if "first-only" in self.faults else list(details)
        self.send(h, status, {"error": {"code": code, "message": message, "details": details, "trace_id": trace}}, rid)

    def schemes(self, op) -> tuple[set, set]:
        """(schemes the spec declares, schemes the operation accepts). Read here, not with runtime_check's functions:
        a mistake there must show as a difference between the two."""
        kinds = {name: "cookie" if s["type"] == "apiKey" else "bearer"
                 for name, s in (self.doc.get("components") or {}).get("securitySchemes", {}).items()}
        return set(kinds.values()), {kinds[name] for req in op.get("security", self.doc.get("security", [])) for name in req if name in kinds}

    def refused(self, h, op, rid) -> bool:
        """HDR-003: both credentials together get 400 before either is read; a missing or wrong one gets 401."""
        declared, accepts = self.schemes(op)
        if not accepts:
            return False
        cookie, auth = h.headers.get("Cookie"), h.headers.get("Authorization")
        names = {c.partition("=")[0].strip() for c in (cookie or "").split(";")}
        session = False
        for s in ((self.doc.get("components") or {}).get("securitySchemes") or {}).values():
            if s.get("in") == "cookie":
                session = bool(names & {s["name"], s["name"].removeprefix("__Host-") + "_dev"})
        if session and auth and len(declared) == 2 and "both-credentials" not in self.faults:
            self.error(h, 400, "INVALID_REQUEST", "Send the session cookie or a bearer token, not both", rid)
            return True
        valid = ("cookie" in accepts and self.cookie and cookie == self.cookie) or (
            "bearer" in accepts and self.bearer and auth == f"Bearer {self.bearer}")
        if (self.cookie or self.bearer) and not valid:
            self.error(h, 401, "UNAUTHENTICATED", "Log in first", rid)
            return True
        return False

    def handle(self, h, method):
        rid = str(uuid.uuid4())
        url = urllib.parse.urlsplit(h.path)
        path = url.path
        if self.prefix and path.startswith(self.prefix):
            path = path[len(self.prefix):]
        length = int(h.headers.get("Content-Length") or 0)
        if length > rc.MAX_BODY_BYTES and "no-body-limit" not in self.faults:
            # Refused from Content-Length alone. The body is read and dropped piece by piece, never kept, so the
            # client gets the 413 on every platform; a real server may close the connection instead.
            left = length
            while left > 0:
                piece = h.rfile.read(min(left, 65536))
                if not piece:
                    break
                left -= len(piece)
            return self.error(h, 413, "PAYLOAD_TOO_LARGE", "The request body is too large", rid)
        raw = h.rfile.read(length) if length else b""
        for rx, template, item in self.routes:
            m = rx.match(path)
            if not m:
                continue
            op = item.get(method)
            if not isinstance(op, dict):
                return self.error(h, 405, "INVALID_REQUEST", "Method not allowed", rid)
            if self.refused(h, op, rid):
                return None
            ids = [urllib.parse.unquote(v) for v in m.groups()]
            if any(not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", i) or i.startswith("-") for i in ids):
                if "crash" in self.faults:
                    return self.error(h, 500, "INTERNAL_ERROR", "Internal error", rid)
                return self.error(h, 404, "NOT_FOUND", "Not found", rid)
            params = (item.get("parameters") or []) + (op.get("parameters") or [])
            if method == "get":
                return self.get(h, params, urllib.parse.parse_qs(url.query), rid, f"GET {template}")
            if rc.declares_if_match(params) and "no-if-match" not in self.faults:
                sent = h.headers.get("If-Match")
                if sent is None:
                    return self.error(h, 400, "IF_MATCH_REQUIRED", "If-Match is required", rid)
                if sent != CURRENT_VERSION:
                    return self.error(h, 412, "VERSION_CONFLICT", "The object was changed by someone else", rid)
            if method == "delete":
                self.headers(h, 204, rid)
                h.end_headers()
                return None
            return self.write(h, method, op, raw, rid)
        return self.error(h, 404, "NOT_FOUND", "Not found", rid)

    def get(self, h, params, query, rid, op_name):
        declared = {p["name"]: rc.flatten(p.get("schema") or {}) for p in params if p.get("in") == "query"}
        for name, values in query.items():
            s = declared.get(name)
            if s is None:
                continue
            v = values[0]
            t = (rc.types_of(s) or ["string"])[0]
            if t in ("integer", "number"):
                if not re.fullmatch(r"-?\d+", v):
                    return self.error(h, 400, "INVALID_REQUEST", f"{name} must be a number", rid)
                n = int(v)
                if n < s.get("minimum", -10 ** 9) or n > s.get("maximum", 10 ** 9):
                    return self.error(h, 400, "INVALID_REQUEST", f"{name} is out of range", rid)
            elif (s.get("pattern") and not re.search(s["pattern"], v)) or (s.get("enum") and v not in s["enum"]):
                return self.error(h, 400, "INVALID_REQUEST", f"{name} is not valid", rid)
            elif s.get("format") in ("date-time", "date") and not re.fullmatch(r"\d{4}-\d{2}-\d{2}(T[\d:.]+Z)?", v):
                return self.error(h, 400, "INVALID_REQUEST", f"{name} is not valid", rid)
        self.served.add(op_name)
        return self.send(h, 200, {"data": {}}, rid)

    def write(self, h, method, op, raw, rid):
        schema = rc.json_schema(op)
        ctype = (h.headers.get("Content-Type") or "").split(";")[0].strip()
        if schema is None:
            return self.send(h, 200, {"data": {}}, rid)
        if ctype != "application/json":
            return self.error(h, 400, "INVALID_REQUEST", "Content-Type must be application/json", rid)
        try:
            body = json.loads(raw.decode("utf-8")) if raw else None
        except (UnicodeDecodeError, json.JSONDecodeError):
            if "crash" in self.faults:
                return self.error(h, 500, "INTERNAL_ERROR", "Internal error", rid)
            return self.error(h, 400, "INVALID_REQUEST", "The body is not valid JSON", rid)
        if body is None and not op.get("requestBody", {}).get("required"):
            body = {}
        if "positional" in self.faults:
            body = self.positional(schema, body)
        if method == "put" and "put-partial" in self.faults and isinstance(body, dict):
            s = rc.flatten(schema)
            body = {**{k: rc.sample((s.get("properties") or {}).get(k, {})) for k in s.get("required") or []}, **body}
        found = problems(schema, body)
        syntax = [why for status, _, _, why in found if status == "400"]
        if syntax:
            return self.error(h, 400, "INVALID_REQUEST", syntax[0], rid)
        if found:
            return self.error(h, 422, "VALIDATION_FAILED", "; ".join(why for *_, why in found), rid,
                              [{"field": f, "issue": i} for _, f, i, _ in found])
        return self.send(h, 201 if method == "post" else 200, {"data": body}, rid)

    def positional(self, schema, value):
        """The trap of some deserializers: an array is read into an object by field position."""
        s = rc.flatten(schema)
        t = (rc.types_of(s) or [None])[0]
        if t == "object":
            props = list((s.get("properties") or {}).items())
            if isinstance(value, list):
                value = {k: v for (k, _), v in zip(props, value)}
            if isinstance(value, dict):
                return {k: self.positional(dict(props).get(k, {}), v) for k, v in value.items()}
        if t == "array" and isinstance(value, list):
            return [self.positional(s.get("items") or {}, v) for v in value]
        return value


def main(argv: list[str]) -> int:
    import resolve_spec

    if len(argv) < 2:
        print(__doc__, file=sys.stderr)
        return 2
    spec = Path(argv[0])
    svc = FakeService(resolve_spec.resolve(resolve_spec.load(spec), spec), argv[2:], int(argv[1]),
                      os.environ.get("API_STANDARDS_SESSION_COOKIE") or None,
                      os.environ.get("API_STANDARDS_BEARER_TOKEN") or None)
    print(f"serving {spec} at {svc.start()} with faults: {', '.join(argv[2:]) or 'none'}", flush=True)
    try:
        threading.Event().wait()
    except KeyboardInterrupt:
        svc.stop()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
