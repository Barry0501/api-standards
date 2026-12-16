"""Tests for the base.runtime stage: scripts/runtime_check.py against the fake service of scripts/runtime_canary.py."""
import json
import sys
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import threading
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import engine  # noqa: E402
import project_config  # noqa: E402
import resolve_spec  # noqa: E402
import runtime_canary as cn  # noqa: E402
import runtime_check as rc  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SPEC = ROOT / "examples" / "orders.openapi.yaml"


@pytest.fixture(scope="module")
def doc():
    resolve_spec._cache.clear()
    return resolve_spec.resolve(resolve_spec.load(SPEC), SPEC)


def run_against(doc, faults=(), path_params=None):
    with cn.FakeService(doc, faults) as url:
        return rc.check_spec(doc, "api", rc.Client(url, None, None, 10), path_params or {})


def rules(found):
    return {f["rule"] for f in found}


# ---------- the checks ----------

def test_a_correct_service_gets_no_finding(doc):
    found, notes = run_against(doc)
    assert found == [], [f["message"] for f in found]
    assert "RES-006 probe(s)" in notes[0]


@pytest.mark.parametrize("fault, rule", [("positional", "RES-006"), ("crash", "STS-003"), ("leak", "ERR-004"),
                                         ("trace-id", "ERR-005"), ("no-if-match", "HDR-005"), ("cache", "HDR-006"),
                                         ("put-partial", "MTH-005"), ("no-details", "ERR-006"), ("first-only", "ERR-006"),
                                         ("no-body-limit", "RES-007"), ("both-credentials", "HDR-003")])
def test_each_planted_fault_gives_exactly_its_rule(doc, fault, rule):
    found, _ = run_against(doc, [fault])
    assert rules(found) == {rule}, [f["message"] for f in found]


def test_findings_are_valid_and_point_at_the_operation(doc):
    found, _ = run_against(doc, cn.FAULTS)
    assert rules(found) == cn.CANARY_RULES
    for f in found:
        assert f["tool"] == rc.TOOL and f["spec"] == "api"
        assert f["target"].startswith("api:paths./") and f["target"].rsplit(".", 1)[-1] in rc.METHODS
        assert f["location"].split()[0] in ("GET", "POST", "PUT", "PATCH", "DELETE")
    res006 = [f for f in found if f["rule"] == "RES-006"]
    assert any("an array of the values of body where an object is documented" in f["message"] for f in res006)


def test_repeated_findings_are_merged_per_operation(doc):
    found, _ = run_against(doc, ["trace-id"])
    keys = [(f["rule"], f["tool_id"], f["target"]) for f in found]
    assert len(keys) == len(set(keys))
    assert any("more request(s) like it" in f["message"] for f in found)


def stub(status, code):
    """A service that answers every request with one error, and records the paths it was asked for."""
    seen = []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_GET(self):
            seen.append(self.path)
            n = int(self.headers.get("Content-Length") or 0)
            if n:
                self.rfile.read(n)
            body = json.dumps({"error": {"code": code, "message": "x", "details": [], "trace_id": "r1"}}).encode()
            self.send_response(status)
            self.send_header("X-Request-Id", "r1")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        do_POST = do_PATCH = do_PUT = do_DELETE = do_GET

    srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}", seen


@pytest.mark.parametrize("status, code", [(404, "NOT_FOUND"), (401, "UNAUTHENTICATED"), (400, "IF_MATCH_REQUIRED")])
def test_probes_that_stop_before_the_body_are_never_a_pass(doc, status, code):
    srv, url, seen = stub(status, code)
    try:
        found, _ = rc.check_spec(doc, "api", rc.Client(url, None, None, 5), {})
    finally:
        srv.shutdown()
        srv.server_close()
    assert seen and all(p.startswith("/v1/") for p in seen), "the path of the server URL is the request prefix"
    eng = [f for f in found if f["rule"] == "ENG-001"]
    body = [f for f in eng if "RES-006 on" in f["message"] and f["message"].startswith("not checked")]
    assert len(body) == 1 and "the tool did not fail" in body[0]["message"]
    hint = {404: "runtime.path_params", 401: "runtime.login_command", 400: "If-Match"}[status]
    assert hint in body[0]["message"]
    others = {404: "login_command", 401: "path_params", 400: "login_command"}[status]
    assert others not in body[0]["message"], "only the causes of the statuses seen are named"
    assert "POST /orders " in body[0]["message"] or status == 400
    assert "RES-006" not in rules(found)
    # GET probes refused at authentication never reached the parameters: STS-003 is not a pass either
    gets = [f for f in eng if "STS-003 on" in f["message"]]
    assert len(gets) == (1 if status == 401 else 0)
    # HDR-005 and MTH-005 probes stopped the same way are "not checked" too, never a pass
    assert all(f["message"].startswith("not checked") for f in eng)
    put = [f for f in eng if "MTH-005 on" in f["message"]]
    assert len(put) == 1 and "PUT /orders/{order_id}" in put[0]["message"]
    big = [f for f in eng if "RES-007 on" in f["message"]]
    assert len(big) == 1 and "POST /orders " in big[0]["message"] and "RES-007" not in rules(found)
    locking = [f for f in eng if "HDR-005 on" in f["message"]]
    assert len(locking) == (0 if status == 400 else 1)
    if status == 400:   # the stale If-Match got 400 IF_MATCH_REQUIRED instead of 412
        assert any("stale If-Match" in f["message"] for f in found if f["rule"] == "HDR-005")
    assert "HDR-006" in rules(found), "the stub sends no Cache-Control"


def test_hdr005_probes_send_no_and_a_stale_if_match_and_delete_runs_last(doc):
    seen = []

    class Recording(cn.FakeService):
        def handle(self, h, method):
            seen.append((method, h.path, h.headers.get("If-Match")))
            return super().handle(h, method)

    with Recording(doc) as url:
        found, notes = rc.check_spec(doc, "api", rc.Client(url, None, None, 10), {"order_id": "ord_1"})
    assert found == []
    order = [(m, im) for m, p, im in seen if p == "/v1/orders/ord_1" and m in ("patch", "put", "delete")]
    for m in ("patch", "put", "delete"):
        assert (m, None) in order and (m, rc.STALE_IF_MATCH) in order, m
    assert order[-2:] == [("delete", None), ("delete", rc.STALE_IF_MATCH)], "DELETE probes run last"
    assert "checked for HDR-006" in notes[0]


def test_hdr006_skips_shared_data_and_public_operations(doc):
    shared = {**doc, "paths": {"/jobs/{job_id}": {"get": {**doc["paths"]["/jobs/{job_id}"]["get"], "x-shared-data": True}}}}
    found, _ = run_against(shared, ["cache"])
    assert "HDR-006" not in rules(found)
    public = {**doc, "paths": {"/jobs/{job_id}": {"get": {**doc["paths"]["/jobs/{job_id}"]["get"], "security": []}}}}
    found, _ = run_against(public, ["cache"])
    assert "HDR-006" not in rules(found)
    assert rc.needs_session(doc, doc["paths"]["/orders"]["get"])
    assert not rc.needs_session(doc, {"security": [{}]})


def test_mth005_probes_leave_out_each_required_field(doc):
    found, _ = run_against(doc, ["put-partial"])
    msgs = [f["message"] for f in found if f["rule"] == "MTH-005"]
    assert len(msgs) == 1 and "left out" in msgs[0] and "more request(s) like it" in msgs[0]


def test_res007_sends_one_body_just_over_the_limit_per_json_operation(doc):
    assert len(rc.oversize_body()) == rc.OVERSIZE_BYTES > rc.MAX_BODY_BYTES
    assert json.loads(rc.oversize_body()).keys() == {"probe_padding"}
    found, notes = run_against(doc)
    assert found == [] and "RES-007 probe(s)" in notes[0] and "0 RES-007" not in notes[0]
    found, _ = run_against(doc, ["no-body-limit"])
    msgs = [f["message"] for f in found if f["rule"] == "RES-007"]
    assert msgs and all("expected 413 PAYLOAD_TOO_LARGE" in m for m in msgs)
    assert any(m.startswith("POST /orders read a JSON body") for m in msgs)


def test_res007_a_413_with_another_code_is_a_finding():
    srv, url, _ = stub(413, "INVALID_REQUEST")
    try:
        run = rc.Run("api", rc.Client(url, None, None, 5))
        rc.body_limit_probe(run, "post", "/v1/things", "t", "POST /things", [])
    finally:
        srv.shutdown()
        srv.server_close()
    assert [f["rule"] for f in run.findings() if f["rule"] == "RES-007"] == ["RES-007"]


def test_res007_closing_the_connection_on_the_body_is_a_refusal():
    """A server that enforces its limit may answer nothing and close while the body is still being sent."""
    import socket
    import struct

    listener = socket.socket()
    listener.bind(("127.0.0.1", 0))
    listener.listen(5)
    stop = threading.Event()

    def serve():
        listener.settimeout(0.2)
        while not stop.is_set():
            try:
                conn, _ = listener.accept()
            except OSError:
                continue
            conn.recv(4096)
            conn.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0))   # close with a reset
            conn.close()

    threading.Thread(target=serve, daemon=True).start()
    try:
        client = rc.Client(f"http://127.0.0.1:{listener.getsockname()[1]}", None, None, 5)
        run = rc.Run("api", client)
        rc.body_limit_probe(run, "post", "/v1/things", "t", "POST /things", [])
        assert run.findings() == [] and run.oversize_closed == 1 and not run.unreached_by["RES-007"]
        # the same silence on an ordinary request is still "no answer"
        r = run.call("post", "/v1/things", "t", "a small body", body=b"{}")
        assert r.status == 0 and {f["rule"] for f in run.findings()} == {"STS-003"}
    finally:
        stop.set()
        listener.close()


def err006(status, details, fields=()):
    run = rc.Run("api", None)
    body = json.dumps({"error": {"code": "VALIDATION_FAILED", "message": "x", "details": details, "trace_id": "r"}})
    run.details(rc.Response(status, {}, body.encode()), "t", "POST /x", "probe", fields)
    return [f["message"] for f in run.findings()]


@pytest.mark.parametrize("details, fields, match", [
    ([], (), "a 422 must list one entry per invalid field"),
    (None, (), "a 422 must list one entry per invalid field"),
    ([{"field": "note"}], (), "an issue from the issue list"),
    ([{"field": "note", "issue": "BAD_NOTE"}], (), "an issue from the issue list"),
    ([{"field": "", "issue": "REQUIRED"}], (), "needs field"),
    ([{"field": "/note", "issue": "REQUIRED"}], (), "needs field"),
    ([{"field": "note", "issue": "TOO_LONG"}], ("items",), "not the invalid field(s) items"),
    ([{"field": "items_count", "issue": "REQUIRED"}], ("items",), "not the invalid field(s) items"),
])
def test_err006_a_422_must_name_each_invalid_field(details, fields, match):
    msgs = err006(422, details, fields)
    assert len(msgs) == 1 and match in msgs[0], msgs


@pytest.mark.parametrize("status, details, fields", [
    (422, [{"field": "items[0].quantity", "issue": "OUT_OF_RANGE"}, {"field": "note", "issue": "TOO_LONG"}],
     ("items", "note")),
    (422, [{"field": "shipping_address.city", "issue": "REQUIRED"}], ("shipping_address",)),
    (400, [], ("items",)),   # only 422 answers are graded
])
def test_err006_passes_when_every_invalid_field_is_named(status, details, fields):
    assert err006(status, details, fields) == []


def test_err006_probes_say_which_fields_they_break(doc):
    schema = rc.json_schema(doc["paths"]["/orders"]["post"])
    probes = {w: f for w, _, _, f in rc.input_probes(schema, rc.sample(schema))}
    assert probes["an empty object (required fields missing)"] == tuple(rc.flatten(schema)["required"])
    assert probes["broken JSON"] == ()
    named = {w: f for w, f in probes.items() if f and "body." in w}
    assert named and all(f == (w.rsplit("body.", 1)[1],) for w, f in named.items())


def test_err006_does_not_expect_a_field_the_schema_allows():
    schema = {"type": "object", "required": ["customer_id"], "properties": {
        "customer_id": {"type": "string"}, "note": {"type": "string"}, "count": {"type": "integer"},
        "qty": {"type": "integer", "minimum": 1, "maximum": 99}, "code": {"type": "string", "pattern": "^[A-Z]+$"},
        "name": {"type": "string", "maxLength": 80}}}
    body = {"customer_id": "c1", "note": "n", "count": 1, "qty": 1, "code": "AB", "name": "x"}
    probes = {w: f for w, _, _, f in rc.input_probes(schema, body)}
    for w in ["a 100000-character string for body.note", "a number too large for body.count",
              "a negative number for body.count"]:
        assert probes[w] == (), w
    for w, k in [("a number too large for body.qty", "qty"), ("a negative number for body.qty", "qty"),
                 ("a value that breaks the format of body.code", "code"), ("a 100000-character string for body.name", "name")]:
        assert probes[w] == (k,), w
    # a compliant service that also rejects the unknown sample ID is not flagged
    assert err006(422, [{"field": "customer_id", "issue": "NOT_ALLOWED_VALUE"}], probes["a negative number for body.count"]) == []


@pytest.mark.parametrize("text", [
    'Traceback (most recent call last):\n  File "/app/x.py", line 3', "SELECT o.id FROM orders o",
    "select orders.id from orders where 1", "psycopg2.errors.UniqueViolation", "at Object.<anonymous> (/srv/app/index.js:10:5)",
    "TypeError: x is undefined", "duplicate key value violates unique constraint", "ENOENT /home/app/data/x",
    "thread 'main' panicked at src/main.rs:4:5", "SQLSTATE[23000]",
])
def test_technical_details_are_found(text):
    assert rc.leak(text)


@pytest.mark.parametrize("text", [
    "Please select a value from the list", "Order ORD-1 was already shipped", "quantity must be positive",
    "Update the settings first", "items[0].quantity", "The value is not valid", "Version 2.1 is not supported",
])
def test_business_messages_are_not_leaks(text):
    assert not rc.leak(text)


# ---------- probes ----------

def test_shape_probes_cover_every_container(doc):
    schema = rc.json_schema(doc["paths"]["/orders"]["post"])
    body = rc.sample(schema)
    assert {"items", "shipping_address_id"} <= set(body) and isinstance(body["items"][0], dict)
    whats = [w for w, _ in rc.shape_probes(schema, body)]
    assert "an array of the values of body where an object is documented" in whats
    assert "an object where the array body.items is documented" in whats
    assert "an array of the values of body.items[0] where an object is documented" in whats
    arr = dict(rc.shape_probes(schema, body))["an array of the values of body where an object is documented"]
    assert arr == list(body.values())


def test_garbage_ids_and_query_values_are_url_safe(doc):
    params = doc["paths"]["/orders"]["get"]["parameters"]
    probes = dict(rc.query_probes(params))
    assert probes["page=abc"] == {"page": "abc"}
    assert "page_size over its maximum" in probes
    assert rc.fill_path("/orders/{order_id}", [], {}, {"order_id": "a/b c"}) == "/orders/a%2Fb%20c"
    assert rc.fill_path("/orders/{order_id}", [], {"order_id": "ord_1"}) == "/orders/ord_1"


# ---------- configuration ----------

def test_only_local_hosts_unless_allowed():
    rt = {**project_config.V2_RUNTIME}
    for url in ("http://localhost:8000", "http://127.0.0.1:1", "http://[::1]:80", "http://api.localhost", "http://svc.test"):
        rc.client_from_config(rt, url, {})
    with pytest.raises(rc.RuntimeConfigError, match="not a local host"):
        rc.client_from_config(rt, "https://api.example.com", {})
    rc.client_from_config({**rt, "allow_non_local": True}, "https://api.example.com", {})
    with pytest.raises(rc.RuntimeConfigError, match="no runtime.base_url"):
        rc.client_from_config(rt, None, {})


def test_the_session_comes_from_the_named_environment_variable():
    rt = {**project_config.V2_RUNTIME, "cookie_env": "MY_COOKIE"}
    c = rc.client_from_config(rt, "http://localhost:1", {"MY_COOKIE": "__Host-session=abc"})
    assert c.cookie == "__Host-session=abc" and c.origin == "http://localhost:1"


def test_with_auth_bearer_the_session_is_a_bearer_token_sent_in_authorization():
    rt = {**project_config.V2_RUNTIME, "auth": "bearer"}
    c = rc.client_from_config(rt, "http://localhost:1", {"API_STANDARDS_BEARER_TOKEN": "tok", "API_STANDARDS_SESSION_COOKIE": "a=b"})
    assert c.bearer == "tok" and c.cookie == "a=b" and c.credential() == "bearer", "both are held, runtime.auth is sent"
    seen = {}

    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            seen.update(self.headers)
            self.send_response(204)
            self.end_headers()

        def log_message(self, *a):
            pass
    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        c = rc.client_from_config(rt, f"http://127.0.0.1:{srv.server_port}", {"API_STANDARDS_BEARER_TOKEN": "tok"})
        c.send("GET", "/x")
    finally:
        srv.shutdown()
    assert seen.get("Authorization") == "Bearer tok" and "Cookie" not in seen


def test_login_command_gives_the_session_from_its_last_line(tmp_path):
    rt = {**project_config.V2_RUNTIME, "auth": "bearer",
          "login_command": f"{sys.executable} -c \"import os; print('noise'); print(os.environ['API_STANDARDS_BASE_URL'] + '-tok')\""}
    c = rc.client_from_config(rt, "http://localhost:4/v1", {})
    rc.login(c, rt, tmp_path, {})
    assert c.bearer == "http://localhost:4/v1-tok"
    cookie = {**project_config.V2_RUNTIME, "login_command": "echo __Host-session=abc"}
    c = rc.client_from_config(cookie, "http://localhost:4", {})
    rc.login(c, cookie, tmp_path, {})
    assert c.cookie == "__Host-session=abc" and c.bearer is None


@pytest.mark.parametrize("cmd, match", [("exit 3", "exited with 3"), ("true", "printed nothing")])
def test_a_login_command_that_gives_no_session_stops_the_stage(tmp_path, cmd, match):
    rt = {**project_config.V2_RUNTIME, "login_command": cmd}
    with pytest.raises(rc.RuntimeConfigError, match=match):
        rc.login(rc.client_from_config(rt, "http://localhost:4", {}), rt, tmp_path, {})


def test_preflight_fails_when_nothing_listens():
    c = rc.Client("http://127.0.0.1:9", None, None, 1)
    with pytest.raises(rc.RuntimeConfigError, match="cannot connect"):
        rc.preflight(c)


@pytest.mark.parametrize("bad, match", [
    ({"base_url": "localhost:8000"}, "http"), ({"cookie_env": "lower"}, "environment variable"),
    ({"path_params": ["x"]}, "path_params"), ({"allow_non_local": "yes"}, "true or false"),
    ({"timeout_seconds": 0}, "positive"), ({"unknown": 1}, "unknown key"),
    ({"auth": "basic"}, "cookie or bearer"), ({"bearer_env": "x-y"}, "environment variable"),
    ({"login_command": " "}, "shell command"),
])
def test_runtime_config_is_validated(bad, match):
    with pytest.raises(project_config.ConfigError, match=match):
        project_config.validate_v2({"version": 2, "standards_version": "v1.3.0", "runtime": bad})


def test_engine_failure_shape():
    f = engine.engine_failure(rc.TOOL, "x")
    assert f["rule"] == "ENG-001" and f["tool"] == rc.TOOL


def test_stop_hints_name_only_the_causes_of_the_statuses_seen():
    h = rc.stop_hint([("GET /a", {403}), ("POST /b", {404})])
    assert "permission" in h and "route coverage" in h
    assert "session" not in h and "If-Match" not in h
    assert rc.stop_list([("GET /a", {403, 401})]) == "GET /a (got 401, 403)"


# ---------- HDR-003: one credential per request, the one the operation accepts ----------

SCHEMES = {"C": {"type": "apiKey", "in": "cookie", "name": "__Host-session"}, "B": {"type": "http", "scheme": "bearer"},
           "K": {"type": "apiKey", "in": "header", "name": "X-Api-Key"}}


@pytest.mark.parametrize("default, own, want", [
    ([{"C": []}], None, {"cookie"}),
    ([{"C": []}], [{"B": []}], {"bearer"}),
    ([{"C": []}], [{"C": []}, {"B": []}], {"cookie", "bearer"}),
    ([{"C": []}], [], None),                       # public
    ([{"K": []}], None, None),                     # a scheme the conventions do not know
    (None, None, None),
    ([{"C": []}, {"B": []}], {"x-token-issuer": True}, {"bearer"}),       # an issuer never takes the cookie
    ([{"C": []}], {"x-token-issuer": True, "security": []}, set()),      # a public issuer takes nothing
])
def test_the_schemes_an_operation_accepts_come_from_its_security(default, own, want):
    doc = {"components": {"securitySchemes": SCHEMES}}
    if default is not None:
        doc["security"] = default
    op = {} if own is None else own if isinstance(own, dict) else {"security": own}
    assert rc.accepted_schemes(doc, op) == want


@pytest.mark.parametrize("doc", [
    {"components": [1], "security": [{"C": []}]}, {"components": "x", "security": [{"C": []}]},
    {"components": {"securitySchemes": [1]}, "security": [{"C": []}]}, {"security": "C"}, {"security": [None, "C", ["C"]]},
])
def test_a_malformed_spec_does_not_break_the_choice_of_credential(doc):
    assert rc.accepted_schemes(doc, {}) is None


@pytest.mark.parametrize("prefer, accept, cookie, bearer, want", [
    ("cookie", None, "a=b", "tok", "cookie"),
    ("bearer", None, "a=b", "tok", "bearer"),
    ("cookie", {"bearer"}, "a=b", "tok", "bearer"),
    ("bearer", {"cookie"}, "a=b", "tok", "cookie"),
    ("cookie", {"cookie", "bearer"}, None, "tok", "bearer"),
    ("cookie", {"bearer"}, "a=b", None, None),      # never the wrong one
    ("bearer", None, "a=b", None, "cookie"),
    ("cookie", None, None, None, None),
    ("cookie", set(), "a=b", "tok", None),          # a public token issuer
])
def test_a_request_carries_one_credential_the_operation_accepts(prefer, accept, cookie, bearer, want):
    c = rc.Client("http://localhost:1", None, cookie, 1, bearer)
    c.prefer, c.accept = prefer, accept
    assert c.credential() == want


def test_each_operation_is_probed_with_the_credential_its_security_names():
    """A cookie-only operation next to a bearer-only one: with both credentials the run reaches both."""
    seen = {}

    class H(BaseHTTPRequestHandler):
        def answer(self):
            n = int(self.headers.get("Content-Length") or 0)
            self.rfile.read(n)
            seen.setdefault(self.path.split("?")[0], set()).add(
                ("cookie" if self.headers.get("Cookie") else "") + ("bearer" if self.headers.get("Authorization") else ""))
            self.send_response(404)
            self.send_header("Content-Length", "0")
            self.end_headers()
        do_GET = do_POST = do_DELETE = answer

        def log_message(self, *a):
            pass
    doc = {"components": {"securitySchemes": SCHEMES}, "security": [{"C": []}],
           "paths": {"/web": {"get": {"responses": {}}},
                     "/machine": {"get": {"security": [{"B": []}], "responses": {}},
                                  "post": {"security": [{"B": []}], "responses": {}, "requestBody": {"content": {
                                      "application/json": {"schema": {"type": "object", "properties": {"n": {"type": "integer"}}}}}}},
                                  "delete": {"security": [{"B": []}], "responses": {},
                                             "parameters": [{"name": "If-Match", "in": "header", "required": True}]}},
                     "/maybe": {"get": {"security": [{}, {"B": []}], "responses": {}}},
                     "/tokens": {"post": {"security": [], "x-public": True, "x-token-issuer": True, "responses": {},
                                          "requestBody": {"content": {"application/json": {"schema": {"type": "object"}}}}}},
                     "/open": {"get": {"security": [], "x-public": True, "responses": {}}}}}
    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        base = f"http://127.0.0.1:{srv.server_port}"
        both = rc.Client(base, None, "a=b", 5, "tok")
        _, notes = rc.check_spec(doc, "api", both, {})
        # "cookiebearer" is the HDR-003 probe, on each GET that needs a session
        assert seen == {"/web": {"cookie", "cookiebearer"}, "/machine": {"bearer", "cookiebearer"},
                        "/maybe": {"bearer", "cookiebearer"}, "/tokens": {""}, "/open": {"cookie"}}
        assert not any("no such credential" in n for n in notes)
        seen.clear()
        _, notes = rc.check_spec(doc, "api", rc.Client(base, None, "a=b", 5), {})
        assert seen["/machine"] == {"", "cookiebearer"}, "a cookie is never sent to a bearer-only operation"
        note = next(n for n in notes if "accept only the bearer scheme" in n)
        assert "GET /machine" in note and "DELETE /machine" in note and "/maybe" not in note and "a=b" not in note
        seen.clear()
        _, notes = rc.check_spec(doc, "api", rc.Client(base, None, None, 5), {})
        assert not any("no such credential" in n for n in notes), "no credential at all is the caller's one note"
    finally:
        srv.shutdown()


# ---------- HDR-003 and HDR-006 on a service that checks credentials (examples/auth.openapi.yaml) ----------

COOKIE, TOKEN = "__Host-session=s1", "t1"


@pytest.fixture(scope="module")
def auth_doc():
    spec = ROOT / "examples" / "auth.openapi.yaml"
    resolve_spec._cache.clear()
    return resolve_spec.resolve(resolve_spec.load(spec), spec)


def run_auth(doc, cookie=COOKIE, bearer=TOKEN, faults=()):
    with cn.FakeService(doc, faults, cookie=COOKIE, bearer=TOKEN) as url:
        return rc.check_spec(doc, "api", rc.Client(url, None, cookie, 10, bearer), {})


def test_a_service_that_checks_credentials_passes_when_the_run_holds_both(auth_doc):
    found, _ = run_auth(auth_doc)
    assert found == [], [f["message"] for f in found]


@pytest.mark.parametrize("cookie, bearer, blocked", [(COOKIE, None, "GET /tokens/{token_id}"), (None, TOKEN, "GET /sessions/{session_id}"),
                                                     ("__Host-session=old", TOKEN, "GET /sessions/{session_id}")])
def test_a_missing_or_stale_credential_is_not_a_pass(auth_doc, cookie, bearer, blocked):
    found, _ = run_auth(auth_doc, cookie, bearer)
    assert rules(found) == {"ENG-001"}
    assert any(blocked in f["message"] and "401" in f["message"] for f in found)


def test_a_service_that_picks_one_of_two_credentials_fails_hdr_003(auth_doc):
    found, _ = run_auth(auth_doc, faults=["both-credentials"])
    assert rules(found) == {"HDR-003"} and len(found) == 2
    # the probe needs no credential of its own: a 401 says the server looked at one of the values
    found, _ = run_auth(auth_doc, None, None, faults=["both-credentials"])
    assert any(f["rule"] == "HDR-003" and "got 401" in f["message"] for f in found)


def test_the_both_credentials_probe_only_runs_when_the_spec_declares_both_schemes(auth_doc):
    one = {**auth_doc, "components": {**auth_doc["components"], "securitySchemes": {
        "SessionCookie": auth_doc["components"]["securitySchemes"]["SessionCookie"]}}}
    found, _ = run_auth(one, faults=["both-credentials"])
    assert "HDR-003" not in rules(found)


def test_every_response_of_a_token_issuer_needs_no_store(auth_doc):
    found, _ = run_auth(auth_doc, faults=["cache"])
    assert {f["target"] for f in found if f["rule"] == "HDR-006"} >= {"api:paths./tokens.post", "api:paths./token-refreshes.post"}
    assert not any(f["target"] == "api:paths./sessions.post" for f in found), "a public login that issues no token"
    assert rc.is_private({}, {"x-token-issuer": True, "x-shared-data": True, "security": []}), "never shared data"


def test_the_stage_canary_notices_a_run_that_sends_the_wrong_credential(monkeypatch):
    import check
    assert check.runtime_canary_check() == []
    monkeypatch.setattr(rc.Client, "credential", lambda self: "cookie" if self.cookie else None)
    assert [f["rule"] for f in check.runtime_canary_check()] == ["ENG-001"]


class OneAnswer:
    """A service whose answer to any request is what answer(handler) returns: (status, body)."""

    def __init__(self, answer):
        self.answer = answer

    def __enter__(self):
        svc = self

        class H(BaseHTTPRequestHandler):
            def reply(self):
                status, body = svc.answer(self)
                raw = body if isinstance(body, bytes) else json.dumps(body).encode()
                self.send_response(status)
                for k, v in (("X-Request-Id", "r1"), ("Cache-Control", "no-store"), ("Content-Length", str(len(raw)))):
                    self.send_header(k, v)
                self.end_headers()
                self.wfile.write(raw)
            do_GET = do_POST = do_DELETE = reply

            def log_message(self, *a):
                pass
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        return f"http://127.0.0.1:{self.srv.server_port}"

    def __exit__(self, *exc):
        self.srv.shutdown()
        self.srv.server_close()


def refusal(status, code, message):
    return status, {"error": {"code": code, "message": message, "details": [], "trace_id": "r1"}}


def one_get(params=()):
    return {"components": {"securitySchemes": {"C": {"type": "apiKey", "in": "cookie", "name": "__Host-session"},
                                               "B": {"type": "http", "scheme": "bearer"}}},
            "security": [{"C": []}, {"B": []}], "paths": {"/a": {"get": {"parameters": list(params), "responses": {}}}}}


def test_a_made_up_cookie_also_uses_the_name_of_local_http_development():
    def answer(h):
        if "session_dev=" in (h.headers.get("Cookie") or "") and h.headers.get("Authorization"):
            return refusal(400, "INVALID_REQUEST", "Send one credential")
        return 200, {"data": {}}
    with OneAnswer(answer) as url:
        found, _ = rc.check_spec(one_get(), "api", rc.Client(url, None, None, 5, "token-123456"), {})
    assert found == [], [f["message"] for f in found]


@pytest.mark.parametrize("cookie, bearer, form", [
    ("__Host-session=cookie\"secret/1", "bearer-secret/2", str),
    ("__Host-session=s%3Asecret%2Fcookie", "bearer-secret", urllib.parse.unquote),
    ("__Host-session=cookie-secret/1", "bearer-secret/2", None),   # None: "/" written as "\\/" in the JSON
])
def test_no_finding_carries_a_credential_the_service_echoes(cookie, bearer, form):
    def answer(h):
        sent = f"{h.headers.get('Cookie')} {h.headers.get('Authorization')}"
        sent = form(sent) if form else sent
        status, body = refusal(401 if h.headers.get("Cookie") and h.headers.get("Authorization") else 500, "X", sent + " " + "y" * 120 + sent)
        return status, body if form else json.dumps(body).replace("/", "\\/").encode()
    with OneAnswer(answer) as url:
        found, notes = rc.check_spec(one_get(), "api", rc.Client(url, None, cookie, 5, bearer), {})
    text = json.dumps([found, notes], ensure_ascii=False)
    assert "HDR-003" in rules(found) and "[credential]" in text
    assert "secret" not in text


def test_a_credential_is_trimmed_and_a_bad_one_is_not_quoted():
    rt = {"cookie_env": "C", "bearer_env": "B"}
    client = rc.client_from_config(rt, "http://localhost:1", {"C": "a=b\n", "B": " tok\n"})
    assert (client.cookie, client.bearer) == ("a=b", "tok")
    with pytest.raises(rc.RuntimeConfigError) as e:
        rc.client_from_config(rt, "http://localhost:1", {"B": "sec\nret"})
    assert "$B" in str(e.value) and "sec" not in str(e.value)


def test_a_required_query_parameter_does_not_hide_a_service_that_picks_a_credential():
    def answer(h):
        return (200, {"data": {}}) if "q=" in h.path else refusal(400, "INVALID_REQUEST", "q is required")
    with OneAnswer(answer) as url:
        client = rc.Client(url, None, "a=b", 5, "t")
        found, _ = rc.check_spec(one_get([{"name": "q", "in": "query", "required": True, "schema": {"type": "string"}}]), "api", client, {})
        assert "HDR-003" in rules(found)
        # the spec does not say q is required: the two answers are the same, so nothing is proved, and a note says so
        found, notes = rc.check_spec(one_get(), "api", client, {})
    assert "HDR-003" not in rules(found)
    assert any("HDR-003 not shown" in n and "GET /a" in n for n in notes)


@pytest.mark.parametrize("name, broken", [
    ("accepted_schemes", lambda doc, op: {"cookie", "bearer"}),
    ("is_private", lambda doc, op: rc.needs_session(doc, op)),
    ("declared_schemes", lambda doc: {}),
])
def test_the_stage_canary_notices_a_broken_choice(monkeypatch, name, broken):
    import check
    monkeypatch.setattr(rc, name, broken)
    assert [f["rule"] for f in check.runtime_canary_check()] == ["ENG-001"]


def test_the_stage_canary_notices_requests_that_always_carry_both(monkeypatch):
    import check
    send = rc.Client.send
    monkeypatch.setattr(rc.Client, "send", lambda self, *a, both=None, **kw: send(
        self, *a, both=both or ((self.cookie, self.bearer) if self.cookie and self.bearer else None), **kw))
    assert "ENG-001" in rules(check.runtime_canary_check())


@pytest.mark.parametrize("word", ["password", "refresh_token", "INVALID_REQUEST", "UNAUTHENTICATED"])
def test_hiding_a_credential_never_changes_a_verdict(auth_doc, word):
    with cn.FakeService(auth_doc, cookie=COOKIE, bearer=word) as url:
        found, _ = rc.check_spec(auth_doc, "api", rc.Client(url, None, COOKIE, 10, word), {})
    assert found == [], [f["message"] for f in found]


def test_a_crash_without_a_required_query_parameter_is_found():
    params = [{"name": "from", "in": "query", "required": True, "schema": {"type": "string", "format": "date"}},
              {"name": "page", "in": "query", "schema": {"type": "integer"}}]

    def answer(h):
        if h.headers.get("Cookie") and h.headers.get("Authorization"):
            return refusal(400, "INVALID_REQUEST", "Send one credential")
        return (200, {"data": {}}) if "from=" in h.path else refusal(500, "INTERNAL_ERROR", "Internal error")
    with OneAnswer(answer) as url:
        found, _ = rc.check_spec(one_get(params), "api", rc.Client(url, None, "a=b", 5), {})
    assert rules(found) == {"STS-003"} and "without the required from" in found[0]["message"]


def test_the_fake_service_knows_the_cookie_name_of_the_spec(auth_doc):
    text = json.dumps(auth_doc).replace("__Host-session", "__Host-shop_session")
    for cookie in (None, "__Host-shop_session=s1"):
        with cn.FakeService(json.loads(text)) as url:
            found, _ = rc.check_spec(json.loads(text), "api", rc.Client(url, None, cookie, 10), {})
        assert found == [], [f["message"] for f in found]


def test_the_stage_canary_notices_a_401_taken_for_a_stopped_probe(monkeypatch):
    import check
    monkeypatch.setattr(rc, "BOTH_NOT_REACHED", rc.BOTH_NOT_REACHED | {401, 403})
    assert [f["rule"] for f in check.runtime_canary_check()] == ["ENG-001"]


def test_a_failed_login_command_does_not_print_the_credential():
    token = "realTestToken123456"
    client = rc.Client("http://localhost:1", None, None, 2, token)
    with pytest.raises(rc.RuntimeConfigError) as e:
        rc.login(client, {"login_command": 'echo "Bearer $T -> 500" >&2; exit 1'}, ROOT, {"T": token, "PATH": "/usr/bin:/bin"})
    assert "Bearer [credential] -> 500" in str(e.value) and token not in str(e.value)


def test_a_service_that_dies_on_start_does_not_print_the_credential(tmp_path):
    import types
    import check
    token = "realTestToken123456"
    ctx = types.SimpleNamespace(work=tmp_path, root=tmp_path, cfg={"runtime": {
        "start_command": f'echo "bad token {token}"; exit 3', "start_timeout_seconds": 5}})
    with pytest.raises(rc.RuntimeConfigError) as e:
        check.start_service(ctx, rc.Client("http://127.0.0.1:1", None, None, 1, token))
    assert "bad token [credential]" in str(e.value) and token not in str(e.value)


def test_a_quoted_cookie_value_is_hidden_without_its_quotes():
    value = "Zm9vYmFyYmF6cXV4MTIz"
    assert rc.hide(f"bad session {value}", rc.secret_values(f'session="{value}"', None)) == "bad session [credential]"


def test_the_quoted_leak_of_err_004_holds_no_part_of_a_credential():
    jwt = "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJ1c2VyXzEyMzQ1In0.c2lnbmF0dXJl"
    run = rc.Run("api", rc.Client("http://localhost:1", None, None, 2, jwt))
    body = json.dumps({"error": {"message": f"SELECT {jwt} failed", "trace_id": "r1"}}).encode()
    run.observe(rc.Response(500, {"x-request-id": "r1"}, body, secrets=run.secrets), "t", "GET /", "probe")
    found = run.findings()
    assert rules(found) == {"ERR-004"} and "eyJ" not in found[0]["message"]


def test_the_fake_service_answers_when_security_names_an_undeclared_scheme():
    doc = {"paths": {"/things": {"get": {"security": [{"session": []}], "responses": {}}}}}
    with cn.FakeService(doc) as url:
        assert rc.Client(url, None, None, 3).send("get", "/things").status == 200
