"""Tests for the runtime probe library (scripts/probe_lib.py) and the report built from its result (scripts/runtime_report.py)."""
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import probe_lib
import runtime_report

SPEC = """openapi: 3.1.0
info: {title: t, version: "1"}
tags:
  - {name: orders, description: "Orders of a customer. Second sentence."}
  - {name: health}
paths:
  /health:
    get: {tags: [health], summary: Health, responses: {"200": {description: ok}}}
  /orders:
    get: {tags: [orders], summary: List orders, responses: {"200": {description: ok}}}
    post: {tags: [orders], summary: Create an order, responses: {"201": {description: ok}}}
  /orders/{order_id}:
    get: {tags: [orders], summary: Get an order, responses: {"200": {description: ok}}}
"""

FINDINGS = {"findings": [
    {"rule": "DAT-005", "status": "fail", "target": "api:paths./orders.get.responses", "location": "/x/openapi.yaml:12:5",
     "message": 'DAT-005: Money field "total" must use the Money schema (api-standards/docs/rules.md#dat-005)'},
    {"rule": "URL-003", "status": "pass", "target": "api:paths./orders", "location": "", "message": "ok"},
]}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def reply(self, code, body, headers=None):
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("X-Request-Id", "req-1")
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/api/orders":
            self.reply(200, {"data": [{"id": "1", "total": 5000, "created_at": "2026-01-01T00:00:00Z"}], "pagination": {}})
        elif self.path == "/api/boom":
            self.reply(500, {"error": {"code": "INTERNAL_ERROR", "message": "panicked at src/x.rs:1", "details": [], "trace_id": "other"}})
        else:
            self.reply(404, {"error": {"code": "NOT_FOUND", "message": "No.", "details": [], "trace_id": "req-1"}})

    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
        self.rfile.read(n)
        self.reply(403, {"error": {"code": "FORBIDDEN", "message": "No.", "details": [], "trace_id": "req-1"}})


def serve():
    srv = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def make_probe(tmp_path):
    srv = serve()
    try:
        p = probe_lib.Probe("127.0.0.1", srv.server_port, base="/api", origin="http://app.test", title="Shop API")
        st, hd, j, b = p.call("GET", "/orders")
        p.common("GET /orders", st, hd, j, b)
        p.walk(j, "GET /orders")
        st, hd, j, b = p.call("GET", "/boom")
        p.common("GET /boom", st, hd, j, b)
        st, hd, j, b = p.call("POST", "/orders", raw=json.dumps(["a", "b"]).encode(), headers={"Content-Type": "application/json"})
        p.common("POST /orders [array]", st, hd, j, b)
        p.rec("RES-006", st == 400, "POST /orders [array]", f"status {st}")
        st, hd, j, b = p.call("POST", "/orders", body={"username": "u", "password": "secret"})
        out = tmp_path / "probe-result.json"
        p.save(out)
        return p, out
    finally:
        srv.shutdown()


def rules_of(p, kind):
    return {r["rule"] for r in p.results if r["kind"] == kind}


def test_probe_records_requests_and_applies_the_checks_every_response_must_pass(tmp_path):
    p, _ = make_probe(tmp_path)
    assert len(p.log) == 4 and p.log[0]["path"] == "/orders" and p.log[0]["origin"] == "http://app.test"
    fails = rules_of(p, "fail")
    assert {"STS-003", "ERR-005", "ERR-004"} <= fails          # the 500, the trace_id that differs, the leaked source path
    assert "HDR-001" not in fails and "HDR-002" not in fails
    assert "DAT-005" in rules_of(p, "warn")                      # a bare `total` is suspected, not failed


def test_a_403_on_a_body_shape_check_is_skipped_not_passed_or_failed(tmp_path):
    p, _ = make_probe(tmp_path)
    shape = [r for r in p.results if r["rule"] == "RES-006"]
    assert [r["kind"] for r in shape] == ["skip"]


def test_passwords_are_never_kept_in_the_log(tmp_path):
    p, out = make_probe(tmp_path)
    assert "secret" not in out.read_text()
    assert '"password": "***"' in p.log[-1]["req_body"]


def build(tmp_path, *extra):
    p, probe_file = make_probe(tmp_path)
    spec, findings, out = tmp_path / "openapi.yaml", tmp_path / "findings.json", tmp_path / "out" / "report.html"
    spec.write_text(SPEC)
    findings.write_text(json.dumps(FINDINGS))
    runtime_report.main(["--probe", str(probe_file), "--spec", str(spec), "--findings", str(findings), "--out", str(out), *extra])
    return out.read_text(encoding="utf-8")


def test_the_report_is_in_english_unless_another_language_is_asked_for(tmp_path):
    page = build(tmp_path)
    assert "<html lang='en'>" in page and "What is a probe?" in page and "Shop API" in page
    assert "Quy tắc" not in page and "Tổng quan" not in page


def test_the_vietnamese_report_is_made_on_request(tmp_path):
    page = build(tmp_path, "--lang", "vi")
    assert "<html lang='vi'>" in page and "Probe là gì?" in page and "Tổng quan" in page
    assert "What is a probe?" not in page


def test_the_report_has_an_overview_and_one_page_per_module(tmp_path):
    page = build(tmp_path)
    assert page.count("class='page'") == 3                      # overview, orders, health
    assert "id='p-overview'" in page and "id='p-m-orders'" in page and "id='p-m-health'" in page
    assert "Orders of a customer." in page and "Second sentence" not in page    # first sentence of the tag description


def test_each_api_gets_a_state_and_failures_say_where_they_went_wrong(tmp_path):
    page = build(tmp_path)
    assert "<span class='path'>/orders/{order_id}</span>" in page and "The probe never called this API." in page   # never called
    assert "ERR-005" in page and "req-1" in page                 # a failed check names the rule and shows what came back
    assert "DAT-005" in page and "openapi.yaml:12" in page       # the spec finding, with its line
    assert "Failed at runtime" in page


def test_a_probe_result_in_an_unknown_format_is_refused(tmp_path):
    bad = tmp_path / "p.json"
    bad.write_text(json.dumps({"version": 2, "log": [], "results": []}))
    spec, findings = tmp_path / "s.yaml", tmp_path / "f.json"
    spec.write_text(SPEC)
    findings.write_text(json.dumps(FINDINGS))
    try:
        runtime_report.main(["--probe", str(bad), "--spec", str(spec), "--findings", str(findings), "--out", str(tmp_path / "o.html")])
    except SystemExit as e:
        assert "unknown probe result version" in str(e)
    else:
        raise AssertionError("a probe result of an unknown version was accepted")
