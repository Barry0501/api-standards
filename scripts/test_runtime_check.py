"""Tests for the base.runtime stage: scripts/runtime_check.py against the fake service of scripts/runtime_canary.py."""
import json
import sys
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
                                         ("trace-id", "ERR-005")])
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
    assert len(eng) == 1 and "runtime.path_params" in eng[0]["message"]
    assert "POST /orders " in eng[0]["message"] or status == 400
    assert "RES-006" not in rules(found)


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


def test_preflight_fails_when_nothing_listens():
    c = rc.Client("http://127.0.0.1:9", None, None, 1)
    with pytest.raises(rc.RuntimeConfigError, match="cannot connect"):
        rc.preflight(c)


@pytest.mark.parametrize("bad, match", [
    ({"base_url": "localhost:8000"}, "http"), ({"cookie_env": "lower"}, "environment variable"),
    ({"path_params": ["x"]}, "path_params"), ({"allow_non_local": "yes"}, "true or false"),
    ({"timeout_seconds": 0}, "positive"), ({"unknown": 1}, "unknown key"),
])
def test_runtime_config_is_validated(bad, match):
    with pytest.raises(project_config.ConfigError, match=match):
        project_config.validate_v2({"version": 2, "standards_version": "v1.3.0", "runtime": bad})


def test_engine_failure_shape():
    f = engine.engine_failure(rc.TOOL, "x")
    assert f["rule"] == "ENG-001" and f["tool"] == rc.TOOL
