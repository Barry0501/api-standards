"""Tests for the runtime probe library (scripts/probe_lib.py) and the report built from its result (scripts/runtime_report.py)."""
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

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


def test_tokens_in_a_response_are_never_kept_and_a_bearer_counts_as_a_session():
    log = probe_lib.Probe._show_response({"data": {"access_token": "eyJ.x.y", "items": [{"refresh_token": "r"}], "name": "n"}}, b"{}")
    assert "eyJ" not in log and '"r"' not in log and '"name": "n"' in log
    p = probe_lib.Probe("127.0.0.1", 1)
    p.bearer = "t"
    try:
        p.call("GET", "/x")
    except OSError:
        pass                     # nothing listens: only the header building matters here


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
    assert '<html lang="en">' in page and "What is a probe?" in page and "Shop API" in page
    assert "Quy tắc" not in page and "Tổng quan" not in page


def test_the_vietnamese_report_is_made_on_request(tmp_path):
    page = build(tmp_path, "--lang", "vi")
    assert '<html lang="vi">' in page and "Probe là gì?" in page and "Tổng quan" in page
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
    assert "<span class='pill bad'>Failed</span>" in page
    assert "<script" not in page                                 # pages switch by URL fragment (CSS), no script
    assert "href='#p-m-orders'" in page


def test_a_report_without_a_probe_shows_the_spec_by_module(tmp_path):
    import yaml
    model = runtime_report.Model(None, yaml.safe_load(SPEC), FINDINGS["findings"], {}, {}, "en")
    s = runtime_report.sections(model, merged=True)
    assert set(model.modules) == {"orders", "health"} and model.status["GET /orders"] == "bad"   # a spec finding fails
    assert model.status["GET /health"] == "untested"
    assert "Runtime checks" not in s["overview"] and "No probe result in this run" in s["pages"]


def test_a_review_attaches_to_the_apis_it_names_and_fails_them(tmp_path):
    import yaml
    review = {"version": 1, "verdict": "FAIL",
              "endpoints": [{"method": "GET", "path": "/api/v1/health", "cells": {"GEN": "pass", "ERR": "pass"}},
                            {"method": "GET", "path": "/v1/orders/{order_id}", "cells": {"STS": "fail"}}],
              "violations": [{"rule": "STS-003", "kind": "local", "what": "page*limit overflows into a 500",
                              "where": ["internal/orders.go:95"], "endpoints": ["GET /v1/orders/{order_id}"]}]}
    model = runtime_report.Model(None, yaml.safe_load(SPEC), [], {}, {}, "en", review=review)
    assert model.status["GET /orders/{order_id}"] == "bad" and model.status["GET /health"] == "ok"
    pages = runtime_report.sections(model, merged=True)["pages"]
    assert "page*limit overflows into a 500" in pages and "internal/orders.go:95" in pages
    assert "Chapters graded FAIL: STS." in pages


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


def test_a_second_probe_appends_to_the_same_result_file(tmp_path):
    p, out = make_probe(tmp_path)
    first = json.loads(out.read_text())
    q = probe_lib.Probe("127.0.0.1", 1, title="Second")
    q.log.append({**first["log"][0], "i": 0})
    q.rec("STS-002", True, "GET /x", "ok")
    data = q.save(out, append=True)
    assert len(data["log"]) == len(first["log"]) + 1 and data["log"][-1]["i"] == len(first["log"])
    assert data["results"][-1]["xid"] == len(first["log"]) and data["meta"]["title"] == "Shop API + Second"


class Echo(BaseHTTPRequestHandler):
    """Sends the request body back inside an error message, as a careless API would."""
    def log_message(self, *args):
        pass

    def do_POST(self):
        sent = self.rfile.read(int(self.headers.get("Content-Length", 0))).decode()
        body = json.dumps({"error": {"code": "INVALID_REQUEST", "message": sent, "details": []}}).encode()
        self.send_response(400)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


PW = 'FAKE-"pass word"-123'
SHAPES = {
    "array of values": json.dumps(["admin", PW]),
    "string": json.dumps(PW),
    "not JSON": f"username=admin&pw={PW}",
    "form encoded": "username=admin&pw=FAKE-%22pass+word%22-123",
    "broken JSON": '{"pw": ' + json.dumps(PW),
}


@pytest.mark.parametrize("shape", SHAPES)
def test_a_declared_secret_is_hidden_in_every_shape(tmp_path, shape):
    srv = HTTPServer(("127.0.0.1", 0), Echo)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        p = probe_lib.Probe("127.0.0.1", srv.server_port, secrets=[PW])
        st, hd, j, b = p.call("POST", "/login", raw=SHAPES[shape].encode())
        p.common("POST /login", st, hd, j, b)
        p.save(tmp_path / "r.json")
    finally:
        srv.shutdown()
    saved = (tmp_path / "r.json").read_text()
    assert "pass word" not in saved and "pass+word" not in saved
    assert "***" in p.log[-1]["req_body"]


@pytest.mark.parametrize("raw", [
    json.dumps({"user": {"password": "FAKE-123", "name": "n"}}),
    json.dumps([{"client_secret": "FAKE-123", "name": "n"}]),
    "name=n&password=FAKE-123",
])
def test_a_nested_or_form_password_is_hidden_without_being_declared(raw):
    shown = probe_lib.Probe._show_request(raw.encode())
    assert "FAKE-123" not in shown and "n" in shown


def test_the_session_of_the_probe_is_hidden_and_ordinary_values_stay():
    p = probe_lib.Probe("127.0.0.1", 1, secrets=["", None])
    p.cookie, p.bearer = "__Host-s=FAKE-cookie-value", "FAKE-bearer-value"
    shown = p._show_request(json.dumps(["FAKE-cookie-value", "FAKE-bearer-value", "order"]).encode(), p._secrets())
    assert "FAKE" not in shown and "order" in shown
