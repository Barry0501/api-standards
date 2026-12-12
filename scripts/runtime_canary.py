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

Run on its own (a demo of the runtime stage, or a stand-in service in tests):
    python3 scripts/runtime_canary.py examples/orders.openapi.yaml 8000 [fault ...]
"""
import json
import re
import sys
import threading
from pathlib import Path
import urllib.parse
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import runtime_check as rc

FAULTS = ("positional", "crash", "leak", "trace-id", "no-if-match", "cache", "put-partial")
CANARY_RULES = {"RES-006", "STS-003", "ERR-004", "ERR-005", "HDR-005", "HDR-006", "MTH-005"}
CURRENT_VERSION = '"1"'   # the ETag of every object of the fake service
LEAK = 'Traceback (most recent call last):\n  File "/app/orders/views.py", line 42, in create\npsycopg2.errors.DataError'


def problem(schema, value, path="body"):
    """None when value fits schema; else ('400', why) for a wrong JSON type, ('422', why) for a broken constraint."""
    s = rc.flatten(schema)
    if value is None:
        return None if rc.nullable(s) or not rc.types_of(s) else ("400", f"{path} is null")
    t = (rc.types_of(s) or [None])[0]
    ok = {"object": isinstance(value, dict), "array": isinstance(value, list), "string": isinstance(value, str),
          "boolean": isinstance(value, bool), "integer": isinstance(value, int) and not isinstance(value, bool),
          "number": isinstance(value, (int, float)) and not isinstance(value, bool)}.get(t, True)
    if not ok:
        return ("400", f"{path} must be {t}")
    if t == "object":
        for k in s.get("required") or []:
            if k not in value:
                return ("422", f"{path}.{k} is required")
        for k, sub in (s.get("properties") or {}).items():
            if k in value:
                p = problem(sub, value[k], f"{path}.{k}")
                if p:
                    return p
    if t == "array":
        for i, item in enumerate(value):
            p = problem(s.get("items") or {}, item, f"{path}[{i}]")
            if p:
                return p
    if t == "string":
        if "maxLength" in s and len(value) > s["maxLength"]:
            return ("422", f"{path} is too long")
        if s.get("enum") and value not in s["enum"]:
            return ("422", f"{path} is not an allowed value")
        if s.get("pattern") and not re.search(s["pattern"], value):
            return ("422", f"{path} has the wrong format")
    if t in ("integer", "number"):
        if "minimum" in s and value < s["minimum"]:
            return ("422", f"{path} is too small")
        if "maximum" in s and value > s["maximum"]:
            return ("422", f"{path} is too large")
    return None


class FakeService:
    def __init__(self, doc: dict, faults=(), port: int = 0):
        self.doc, self.faults, self.port = doc, set(faults), port
        unknown = self.faults - set(FAULTS)
        if unknown:
            raise ValueError(f"unknown fault(s): {sorted(unknown)}")
        self.prefix = rc.server_prefix(doc)
        self.routes = []
        for path, item in (doc.get("paths") or {}).items():
            names = re.findall(r"\{([^}]+)\}", path)
            rx = re.compile("^" + re.sub(r"\\\{[^}]+\\\}", "([^/]+)", re.escape(path)) + "$")
            self.routes.append((rx, names, item))
        self.server = None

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

    def error(self, h, status, code, message, rid):
        if "leak" in self.faults:
            message = f"{message}: {LEAK}"
        trace = str(uuid.uuid4()) if "trace-id" in self.faults else rid
        self.send(h, status, {"error": {"code": code, "message": message, "details": [], "trace_id": trace}}, rid)

    def handle(self, h, method):
        rid = str(uuid.uuid4())
        url = urllib.parse.urlsplit(h.path)
        path = url.path
        if self.prefix and path.startswith(self.prefix):
            path = path[len(self.prefix):]
        length = int(h.headers.get("Content-Length") or 0)
        raw = h.rfile.read(length) if length else b""
        for rx, names, item in self.routes:
            m = rx.match(path)
            if not m:
                continue
            op = item.get(method)
            if not isinstance(op, dict):
                return self.error(h, 405, "INVALID_REQUEST", "Method not allowed", rid)
            ids = [urllib.parse.unquote(v) for v in m.groups()]
            if any(not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", i) or i.startswith("-") for i in ids):
                if "crash" in self.faults:
                    return self.error(h, 500, "INTERNAL_ERROR", "Internal error", rid)
                return self.error(h, 404, "NOT_FOUND", "Not found", rid)
            params = (item.get("parameters") or []) + (op.get("parameters") or [])
            if method == "get":
                return self.get(h, params, urllib.parse.parse_qs(url.query), rid)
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

    def get(self, h, params, query, rid):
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
        p = problem(schema, body)
        if p:
            status, why = p
            if status == "400":
                return self.error(h, 400, "INVALID_REQUEST", why, rid)
            return self.error(h, 422, "VALIDATION_FAILED", why, rid)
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
    svc = FakeService(resolve_spec.resolve(resolve_spec.load(spec), spec), argv[2:], int(argv[1]))
    print(f"serving {spec} at {svc.start()} with faults: {', '.join(argv[2:]) or 'none'}", flush=True)
    try:
        threading.Event().wait()
    except KeyboardInterrupt:
        svc.stop()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
