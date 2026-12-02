import json, shutil, subprocess, sys, tempfile, threading, unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

STANDARD = Path(__file__).resolve().parent.parent
PROJECT = STANDARD.parent
sys.path.insert(0, str(STANDARD / "checks"))
import api_check as c  # noqa: E402

GOOD = {"type": "about:blank", "title": "Bad Request", "status": 400, "trace_id": "abc123"}
PROBLEM = {"content-type": "application/problem+json"}
TYPE = "https://example.com/problems/validation"


def ids(found):
    return {f[0] for f in found}


def respond(status=400, headers=PROBLEM, body=GOOD, method="GET"):
    text = body if isinstance(body, str) else json.dumps(body)
    return ids(c.check_response(method, status, headers, text)[0])


class Basis(unittest.TestCase):
    def test_every_quote_is_in_its_frozen_capture(self):
        data = c.load(c.RULES_FILE)
        squash = lambda s: " ".join(s.replace("¶", " ").split())
        texts = {k: squash((PROJECT / v).read_text(encoding="utf-8")) for k, v in data["sources"].items()}
        for rule in data["rules"]:
            for b in rule["basis"]:
                with self.subTest(rule=rule["id"], quote=b["quote"]):
                    self.assertIn(squash(b["quote"]), texts[b["source"]])

    def test_external_rules_have_a_basis(self):
        for rule in c.load(c.RULES_FILE)["rules"]:
            if rule["origin"] == "external":
                self.assertTrue(rule["basis"], rule["id"])


class Contract(unittest.TestCase):
    def run_fixture(self, name):
        return ids(c.check_contract(c.load(STANDARD / "fixtures" / name))[0])

    def test_pass(self):
        self.assertEqual(self.run_fixture("openapi-pass.yaml"), set())

    def test_fail(self):
        self.assertEqual(self.run_fixture("openapi-fail.yaml"),
                         {"ERR-001", "ERR-002", "ERR-004", "ERR-006", "ERR-010", "ERR-013"})

    def test_one_bad_oneof_branch_is_caught(self):
        doc = c.load(STANDARD / "fixtures" / "openapi-pass.yaml")
        doc["components"]["responses"]["Problem"]["content"]["application/problem+json"]["schema"] = {
            "oneOf": [{"$ref": "#/components/schemas/Problem"}, {"type": "object"}]}
        self.assertIn("ERR-002", ids(c.check_contract(doc)[0]))

    def test_request_body_requires_422(self):
        doc = c.load(STANDARD / "fixtures" / "openapi-pass.yaml")
        responses = doc["paths"]["/orders"]["post"]["responses"]
        del responses["422"]
        responses["400"] = {"$ref": "#/components/responses/Problem"}  # the former bypass
        self.assertEqual(ids(c.check_contract(doc)[0]), {"ERR-006"})
        del doc["paths"]["/orders"]["post"]["requestBody"]
        self.assertEqual(ids(c.check_contract(doc)[0]), set())

    def test_openapi_31_single_item_type_list(self):
        doc = c.load(STANDARD / "fixtures" / "openapi-pass.yaml")
        props = doc["components"]["schemas"]["Problem"]["properties"]
        props["title"] = {"type": ["string"]}
        self.assertEqual(ids(c.check_contract(doc)[0]), set())
        props["title"] = {"type": ["string", "null"]}
        self.assertIn("ERR-002", ids(c.check_contract(doc)[0]))

    def test_type_is_optional_but_must_be_a_string(self):
        doc = c.load(STANDARD / "fixtures" / "openapi-pass.yaml")
        schema = doc["components"]["schemas"]["Problem"]
        schema["required"] = ["title", "status", "trace_id"]
        del schema["properties"]["type"]
        self.assertEqual(ids(c.check_contract(doc)[0]), {"ERR-006"})  # only the 422 needs a type
        del doc["paths"]["/orders"]["post"]["requestBody"]
        del doc["paths"]["/orders"]["post"]["responses"]["422"]
        doc["paths"]["/orders"]["post"]["responses"]["400"] = {"$ref": "#/components/responses/Problem"}
        self.assertEqual(ids(c.check_contract(doc)[0]), set())
        schema["properties"]["type"] = {"type": "integer"}
        self.assertIn("ERR-002", ids(c.check_contract(doc)[0]))

    def test_never_passes_what_it_cannot_check(self):
        for doc in ({}, {"swagger": "2.0"}, {"openapi": "3.1.0", "paths": {}},
                    {"openapi": "3.1.0", "paths": {"/a": {"$ref": "other.yaml#/a"}}},
                    {"openapi": "3.1.0", "paths": {"/a": {"$ref": "#/missing"}}}):
            with self.subTest(doc=doc), self.assertRaises(c.CannotCheck):
                c.check_contract(doc)


class Response(unittest.TestCase):
    """For each rule: one passing and one failing response."""

    def test_001(self):
        self.assertNotIn("ERR-001", respond())
        self.assertIn("ERR-001", respond(headers={"content-type": "application/json"}))

    def test_002(self):
        self.assertEqual(respond(), set())
        self.assertIn("ERR-002", respond(body={"message": "no"}))
        self.assertNotIn("ERR-002", respond(body={k: v for k, v in GOOD.items() if k != "type"}))
        self.assertIn("ERR-002", respond(body={**GOOD, "type": "/relative"}))
        self.assertIn("ERR-002", respond(body={**GOOD, "type": None}))
        self.assertIn("ERR-002", respond(body="<html>"))

    def test_003(self):
        self.assertIn("ERR-003", respond(body={**GOOD, "status": 500}))

    def test_004(self):
        self.assertNotIn("ERR-004", respond(body={**GOOD, "trace_id": "x"}))
        self.assertIn("ERR-004", respond(body={**GOOD, "id": "x"}))

    def test_006(self):
        body = {**GOOD, "type": TYPE, "status": 422, "errors": [{"detail": "bad", "pointer": "#/age"}]}
        self.assertNotIn("ERR-006", respond(422, body=body))
        self.assertIn("ERR-006", respond(422, body={**body, "errors": []}))
        self.assertIn("ERR-006", respond(422, body={**body, "type": "about:blank"}))
        self.assertIn("ERR-006", respond(422, body={k: v for k, v in body.items() if k != "type"}))

    def test_007(self):
        self.assertNotIn("ERR-007", respond(body={**GOOD, "detail": "age must be positive"}))
        for leak in ("thread panicked at src/main.rs:4", "SQLSTATE[42000]",
                     "Traceback (most recent call last)", "at run (/srv/app.js:3:9)"):
            with self.subTest(leak=leak):
                self.assertIn("ERR-007", respond(body={**GOOD, "detail": leak}))

    def test_007_new_clear_signatures_block(self):
        for leak in ('relation "orders" does not exist', "postgres://app:pw@10.0.0.5:5432/db",
                     "called `Option::unwrap()` on a `None` value"):
            with self.subTest(leak=leak):
                found = c.check_response("GET", 400, PROBLEM, json.dumps({**GOOD, "detail": leak}))[0]
                self.assertEqual([(r, m.startswith(c.WARNING)) for r, m in found], [("ERR-007", False)])

    SAMPLES = {
        "rust": ["thread 'main' panicked at src/main.rs:4:5"],
        "python": ["Traceback (most recent call last):", 'File "/app/x.py", line 3, in handler'],
        "java/kotlin": ["at com.acme.Svc.run(Svc.java:42)", "at java.base/java.lang.Thread.run(Thread.java:833)",
                        "at com.acme.Foo.<init>(Foo.java:12)"],
        "node": ["at run (/srv/app.js:3:9)"],
        "go": ["panic: runtime error: invalid memory address\ngoroutine 1 [running]:\nmain.main()"],
        ".net": ["System.NullReferenceException: x\n   at Acme.Svc.Run() in C:\\app\\Svc.cs:line 42"],
        "php": ["PHP Fatal error:  Uncaught Error: boom\nStack trace:\n#0 {main}"],
        "ruby": ["app/models/user.rb:12:in `save'"],
        "database": ['ERROR: relation "orders" does not exist', "You have an error in your SQL syntax near x",
                     "no such table: users", "UNIQUE constraint failed: users.email", "Incorrect syntax near 'x'",
                     "E11000 duplicate key error collection: db.users", "Duplicate entry 'a' for key 'users.email'",
                     "jdbc:postgresql://h/db?user=u&password=pw"],
    }

    def test_007_every_runtime_has_a_blocking_sample(self):
        self.assertEqual(set(self.SAMPLES), set(c.LEAK_SIGNATURES))
        for runtime, samples in self.SAMPLES.items():
            for sample in samples:
                found = c.check_response("GET", 400, PROBLEM, json.dumps({**GOOD, "detail": sample}))[0]
                with self.subTest(runtime=runtime, sample=sample):
                    self.assertEqual([(r, m.startswith(c.WARNING)) for r, m in found], [("ERR-007", False)])

    def test_007_plain_words_do_not_block(self):
        for text in ("panic is not helpful here", "The runtime was slow", "Stack trace is hidden", "System failure"):
            with self.subTest(text=text):
                self.assertNotIn("ERR-007", respond(body={**GOOD, "detail": text}))

    def test_007_paths_only_warn(self):
        for value in ("/Users/123", "/home/settings", "main.py:3"):
            with self.subTest(value=value):
                found = c.check_response("GET", 400, PROBLEM, json.dumps({**GOOD, "instance": value}))[0]
                self.assertEqual([(r, m.startswith(c.WARNING)) for r, m in found], [("ERR-007", True)])

    def test_007_canary_ignores_case_and_url_encoding(self):
        for body in ({**GOOD, "detail": "CANARY-SECRET-123"}, {**GOOD, "detail": "canary%2Dsecret%2D123"}):
            found = c.check_response("GET", 400, PROBLEM, json.dumps(body), ["canary-secret-123"])[0]
            self.assertEqual(found, [("ERR-007", "response contains canary #1")])

    def test_008_009_header_values_are_checked(self):
        self.assertIn("ERR-008", respond(401, {**PROBLEM, "www-authenticate": '"quoted"'}, {**GOOD, "status": 401}))
        self.assertIn("ERR-008", respond(405, {**PROBLEM, "allow": "GET, FOO BAR"}, {**GOOD, "status": 405}))
        self.assertIn("ERR-008", respond(405, {**PROBLEM, "allow": "GET, DELETE"}, {**GOOD, "status": 405}, "DELETE"))
        self.assertNotIn("ERR-008", respond(405, {**PROBLEM, "allow": "GET, POST"}, {**GOOD, "status": 405}, "DELETE"))
        for value, bad in (("soon", True), ("5", False), ("Wed, 21 Oct 2026 07:28:00 GMT", False)):
            with self.subTest(value=value):
                found = respond(429, {**PROBLEM, "retry-after": value}, {**GOOD, "status": 429})
                self.assertEqual("ERR-009" in found, bad)

    def test_005_code_member_only_warns(self):
        found = c.check_response("GET", 400, PROBLEM, json.dumps({**GOOD, "code": "NOT_FOUND"}))[0]
        self.assertEqual(found, [("ERR-005", c.WARNING + "body has a 'code' member; ERR-005 says use type")])

    def test_007_canary(self):
        secret = "canary/secret-123"
        for headers, body in ((PROBLEM, json.dumps({**GOOD, "detail": secret})),
                              (PROBLEM, json.dumps({**GOOD, "detail": secret}).replace("/", "\\/")),
                              ({**PROBLEM, "x-debug": secret}, json.dumps(GOOD))):
            found = c.check_response("GET", 400, headers, body, [secret])[0]
            self.assertEqual(found, [("ERR-007", "response contains canary #1")])
        self.assertEqual(c.check_response("GET", 400, PROBLEM, json.dumps(GOOD), [secret])[0], [])

    def test_008(self):
        body = {**GOOD, "status": 401}
        self.assertNotIn("ERR-008", respond(401, {**PROBLEM, "www-authenticate": "Bearer"}, body))
        self.assertIn("ERR-008", respond(401, PROBLEM, body))
        self.assertIn("ERR-008", respond(405, PROBLEM, {**GOOD, "status": 405}))

    def test_013(self):
        self.assertNotIn("ERR-013", respond())
        self.assertIn("ERR-013", respond(body={k: v for k, v in GOOD.items() if k != "trace_id"}))

    def test_009(self):
        body = {**GOOD, "status": 429}
        self.assertNotIn("ERR-009", respond(429, {**PROBLEM, "retry-after": "5"}, body))
        self.assertIn("ERR-009", respond(429, PROBLEM, body))


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        status = {"/ok-error": 400, "/swallowed": 200, "/redirect": 302}[self.path]
        self.send_response(status)
        self.send_header("Content-Type", "application/problem+json")
        if status == 302:
            self.send_header("Location", "/ok-error")
        self.end_headers()
        self.wfile.write(json.dumps(GOOD).encode())

    def log_message(self, *args):
        pass


class Blackbox(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.base = f"http://127.0.0.1:{cls.server.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def config(self, path, expect=400):
        return {"base_url": self.base,
                "cases": [{"name": path, "method": "GET", "path": path, "expect_status": expect}]}

    def test_pass(self):
        self.assertEqual(c.check_blackbox(self.config("/ok-error"))[0], [])

    def test_011_and_012(self):
        self.assertEqual(ids(c.check_blackbox(self.config("/swallowed"))[0]), {"ERR-011", "ERR-012"})
        self.assertEqual(ids(c.check_blackbox(self.config("/ok-error", 404))[0]), {"ERR-012"})

    def test_redirect_is_not_followed(self):
        self.assertIn("expected 400, got 302", c.check_blackbox(self.config("/redirect"))[0][0][2])

    def test_cannot_check(self):
        for config in ({"base_url": self.base, "cases": []},
                       {"base_url": "http://127.0.0.1:1", "cases": self.config("/x")["cases"]},
                       {"base_url": "${API_CHECK_UNSET_VAR}", "cases": []}):
            with self.subTest(config=config), self.assertRaises(c.CannotCheck):
                c.check_blackbox(config)


class Canaries(Blackbox):
    def test_short_canary_stops_the_check(self):
        with self.assertRaises(c.CannotCheck):
            c.check_blackbox({**self.config("/ok-error"), "canaries": ["abc"]})

    def test_warning_does_not_block_but_canary_does(self):
        for extra, expected in (({}, 0), ({"canaries": ["/home/settings"]}, 1)):
            with Api(broken=UNKNOWN, leak="/home/settings") as api:
                self.assertEqual(run_main(api, change=lambda cfg: cfg.update(extra))[0], expected)


class ExitCodes(unittest.TestCase):
    def test_exit_codes(self):
        import contextlib, io
        fixtures = STANDARD / "fixtures"
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(c.main(["--spec", str(fixtures / "openapi-pass.yaml")]), 2)  # black-box not run
            self.assertEqual(c.main(["--spec", str(fixtures / "openapi-fail.yaml")]), 2)
            self.assertEqual(c.main(["--spec", str(fixtures / "missing.yaml")]), 2)

class RequiredCases(Blackbox):
    def test_kinds_follow_the_spec(self):
        plain = {"openapi": "3.1.0", "paths": {"/a": {"get": {}}}}
        self.assertEqual(c.required_kinds(plain), {"unknown_route", "unsupported_method"})
        full = {"openapi": "3.1.0", "security": [{"t": []}], "paths": {"/a/{id}": {
            "parameters": [{"in": "query", "name": "q"}], "post": {"requestBody": {}}}}}
        self.assertEqual(c.required_kinds(full), set(c.CASE_KINDS))
        full["paths"]["/a/{id}"]["post"]["security"] = [{}, {"t": []}]  # anonymous allowed
        self.assertNotIn("no_credentials", c.required_kinds(full))

    def test_missing_kind_fails(self):
        import contextlib, io
        config = self.config("/ok-error")
        config["cases"][0]["kind"] = "malformed_body"
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()) as out:
            cases = Path(tmp, "cases.json")
            cases.write_text(json.dumps(config))
            code = c.main(["--spec", str(STANDARD / "fixtures/openapi-pass.yaml"),
                           "--blackbox", str(cases), "--local-only"])
        self.assertEqual(code, 1)
        self.assertIn("case: unknown_route", out.getvalue())
        self.assertIn("case: invalid_field", out.getvalue())
        self.assertNotIn("case: malformed_body", out.getvalue())

    def test_kind_fixes_the_expected_status(self):
        config = self.config("/ok-error")
        config["cases"][0]["kind"] = "invalid_field"
        with self.assertRaises(c.CannotCheck):
            c.check_blackbox(config)

    def test_local_only_refuses_other_hosts(self):
        for base in ("https://api.example.com", "http://localhost.example.com", "http://127.0.0.1@example.com"):
            with self.subTest(base=base), self.assertRaisesRegex(c.CannotCheck, "localhost"):
                c.check_blackbox({**self.config("/ok-error"), "base_url": base}, local_only=True)

    def test_example_file_has_every_kind(self):
        cases = c.load(STANDARD / "fixtures/blackbox-example.yaml")["cases"]
        self.assertEqual({case["kind"] for case in cases}, set(c.CASE_KINDS))
        for case in cases:
            self.assertIn(case["expect_status"], c.CASE_KINDS[case["kind"]], case["name"])


class Api:
    """A localhost API that conforms to the rules, with one case per kind that fits openapi-pass.yaml.

    The status and the case name arrive in headers (X-Test-Status, X-Test-Case).
    broken: name of a case whose answer breaks the rules. leak: text added to that case's detail.
    foreign: name of a case that answers in a fixed foreign format (an OAuth style error)."""

    def __init__(self, broken=None, headers=None, leak=None, foreign=None):
        outer = self
        self.broken, self.extra, self.leak, self.foreign = broken, headers or [], leak, foreign

        class Reply(BaseHTTPRequestHandler):
            def answer(self):
                self.rfile.read(int(self.headers.get("Content-Length") or 0))
                status = int(self.headers["X-Test-Status"])
                name = self.headers["X-Test-Case"]
                body = {**GOOD, "status": status}
                if status == 422:
                    body["type"] = TYPE
                    body["errors"] = [{"detail": "bad", "pointer": "#/quantity"}]
                bad = name == outer.broken
                ctype = "text/html" if bad and not outer.leak else "application/problem+json"
                if name == outer.foreign:
                    body, ctype = {"error": "invalid_grant"}, "application/json"
                if bad and outer.leak:
                    body["detail"] = outer.leak
                self.send_response(status)
                self.send_header("Content-Type", ctype)
                if status == 401:
                    self.send_header("WWW-Authenticate", "Bearer")
                if status == 405:
                    self.send_header("Allow", "GET, POST")
                for header, value in outer.extra if bad else []:
                    self.send_header(header, value)
                self.end_headers()
                if self.command != "HEAD":
                    self.wfile.write(json.dumps(body).encode())

            do_GET = do_POST = do_DELETE = do_HEAD = answer

            def log_message(self, *args):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Reply)

    def __enter__(self):
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        return self

    def __exit__(self, *args):
        self.server.shutdown()
        self.server.server_close()

    def config(self):
        def case(kind, method, path, status, **extra):
            headers = {"X-Test-Status": str(status), "X-Test-Case": kind, **extra.pop("headers", {})}
            return {"name": kind, "kind": kind, "method": method, "path": path, "expect_status": status,
                    "headers": headers, **extra}
        return {"base_url": f"http://127.0.0.1:{self.server.server_port}", "cases": [
            case("unknown_route", "GET", "/no-such-route", 404),
            case("unsupported_method", "DELETE", "/orders", 405),
            case("malformed_body", "POST", "/orders", 400, body="{"),
            case("wrong_content_type", "POST", "/orders", 415, body="x", headers={"Content-Type": "text/plain"}),
            case("invalid_field", "POST", "/orders", 422, body={})]}


def run_main(api, files=(), extra=(), spec=None, change=lambda config: None):
    """Run a full verification; return (exit code, output)."""
    import contextlib, io
    with tempfile.TemporaryDirectory() as tmp:
        config = api.config()
        change(config)
        Path(tmp, "cases.json").write_text(json.dumps(config))
        Path(tmp, "api.json").write_text(json.dumps(spec or c.load(STANDARD / "fixtures/openapi-pass.yaml")))
        for name, data in files:
            Path(tmp, name).write_text(json.dumps(data))
        extra = [str(Path(tmp, x[1:])) if x.startswith("@") else x for x in extra]
        with contextlib.redirect_stdout(io.StringIO()) as out:
            code = c.main(["--spec", str(Path(tmp, "api.json")), "--blackbox", str(Path(tmp, "cases.json")),
                           "--local-only", *extra])
    return code, out.getvalue()


UNKNOWN = "unknown_route"
CANARY = 'canary-pa"ss\\word-77'


class Verify(unittest.TestCase):
    def test_pass(self):
        with Api() as api:
            code, out = run_main(api)
        self.assertEqual(code, 0, out)
        self.assertIn("result: PASS", out)

    def test_fail_lists_violations_rule_and_reason(self):
        with Api(broken=UNKNOWN) as api:
            code, out = run_main(api)
        self.assertEqual(code, 1, out)
        for text in ("FAIL ERR-001 [MUST]  unknown_route: content-type", "violated rules:", "why:", "result: FAIL"):
            self.assertIn(text, out)

    def test_should_rule_fails_unless_excepted(self):
        spec = c.load(STANDARD / "fixtures/openapi-pass.yaml")
        spec["components"]["schemas"]["Problem"]["properties"]["id"] = {"type": "string"}
        with Api() as api:
            code, out = run_main(api, spec=spec)
            self.assertEqual(code, 1, out)
            self.assertIn("FAIL ERR-004 [SHOULD]", out)
            entries = [{"rule": "ERR-004", "where": line.split("  ", 1)[1].split(": extension")[0],
                        "reason": "r", "approved_by": "lead"}
                       for line in out.splitlines() if line.startswith("FAIL ERR-004")]
            code, out = run_main(api, [("ex.json", entries)], ["--exceptions", "@ex.json"], spec=spec)
        self.assertEqual(code, 0, out)

    def test_violation_is_listed_even_when_blackbox_cannot_run(self):
        import contextlib, io
        with contextlib.redirect_stdout(io.StringIO()) as out:
            code = c.main(["--spec", str(STANDARD / "fixtures/openapi-fail.yaml")])
        self.assertEqual(code, 2)
        self.assertIn("FAIL ERR-001", out.getvalue())

    def test_canary_cannot_be_excused_or_baselined(self):
        entry = {"rule": "ERR-007", "where": "unknown_route", "reason": "r", "approved_by": "lead"}
        baseline = {"approved_by": "lead", "reason": "r", "expires": "2999-01-01",
                    "violations": [["ERR-007", "unknown_route", "response contains canary #1"]]}
        with Api(broken=UNKNOWN, leak=CANARY) as api:
            add = lambda config: config.update(canaries=[CANARY])
            code, out = run_main(api, [("ex.json", [entry]), ("base.json", baseline)],
                                 ["--exceptions", "@ex.json", "--baseline", "@base.json"], change=add)
            self.assertEqual(code, 1, out)
            self.assertIn("canary #1", out)
            code, out = run_main(api, extra=["--write-baseline", "@new.json"], change=add)
        self.assertEqual(code, 2, out)
        self.assertIn("baseline not written", out)

    def test_canary_in_repeated_header_or_header_name(self):
        for headers in ([("X-Debug", "canary-secret-1234"), ("X-Debug", "clean")],
                        [("X-Canary-Secret-1234", "1")]):
            with self.subTest(headers=headers), Api(broken=UNKNOWN, headers=headers, leak="x") as api:
                code, out = run_main(api, change=lambda cfg: cfg.update(canaries=["canary-secret-1234"]))
                self.assertEqual(code, 1, out)

    def test_head_cannot_stand_in_for_a_kind(self):
        def to_head(config):
            for case in config["cases"]:
                case["method"] = "HEAD"
        with Api() as api:
            code, out = run_main(api, change=to_head)
        self.assertEqual(code, 2, out)

    def test_duplicate_case_names(self):
        with Api() as api:
            code, out = run_main(api, change=lambda cfg: cfg["cases"].append(dict(cfg["cases"][0])))
        self.assertEqual(code, 2, out)
        self.assertIn("unique", out)

    def test_baseline_needs_approval_and_expiry(self):
        with Api(broken=UNKNOWN) as api, tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp, "base.json")
            code, out = run_main(api, extra=["--write-baseline", str(base)])
            self.assertEqual(code, 2, out)  # recording is not a verification
            self.assertEqual(run_main(api, extra=["--baseline", str(base)])[0], 2)  # nobody approved it yet
            data = json.loads(base.read_text())
            data.update(approved_by="lead", reason="legacy", expires="2999-01-01")
            base.write_text(json.dumps(data))
            code, out = run_main(api, extra=["--baseline", str(base)])
            self.assertEqual(code, 0, out)
            self.assertIn("approved by lead", out)
            spec = c.load(STANDARD / "fixtures/openapi-pass.yaml")
            spec["paths"]["/new"] = {"get": {"responses": {"200": {"description": "OK"}}}}
            self.assertEqual(run_main(api, extra=["--baseline", str(base)], spec=spec)[0], 1)
            base.write_text(json.dumps({**data, "expires": "2000-01-01"}))
            code, out = run_main(api, extra=["--baseline", str(base)])
            self.assertEqual(code, 2, out)
            self.assertIn("expired", out)

    def test_exception_for_a_foreign_format_covers_its_body_rules(self):
        entry = {"rule": "ERR-001", "where": "malformed_body", "reason": "fixed by an external standard",
                 "approved_by": "lead"}
        with Api(foreign="malformed_body") as api:
            code, out = run_main(api)
            self.assertEqual(code, 1, out)
            self.assertIn("ERR-002", out)
            code, out = run_main(api, [("ex.json", [entry])], ["--exceptions", "@ex.json"])
        self.assertEqual(code, 0, out)

    def test_a_case_must_fit_the_spec(self):
        moves = {"unknown_route": "/orders", "unsupported_method": "/nowhere", "malformed_body": "/nowhere",
                 "invalid_field": "/nowhere"}
        for kind, path in moves.items():
            def move(config, kind=kind, path=path):
                for case in config["cases"]:
                    if case["kind"] == kind:
                        case["path"] = path
            with self.subTest(kind=kind), Api() as api:
                code, out = run_main(api, change=move)
                self.assertEqual(code, 1, out)
                self.assertIn(f"ERR-014 [MUST]  case: {kind}", out)

    def test_case_kinds_follow_security_templates_and_queries(self):
        spec = {"openapi": "3.1.0", "servers": [{"url": "/api/v1"}], "security": [{"t": []}],
                "components": {"securitySchemes": {"t": {"type": "http", "scheme": "bearer"}}},
                "paths": {"/items/{id}": {"get": {"parameters": [{"in": "query", "name": "page"}]}}}}
        def fits(kind, path, headers=None, method="GET"):
            config = {"base_url": "http://127.0.0.1:1", "cases": [
                {"name": "x", "kind": kind, "method": method, "path": path, "headers": headers or {}}]}
            return c.check_case_links(spec, config) == []
        self.assertTrue(fits("unknown_resource", "/api/v1/items/7"))
        self.assertTrue(fits("no_credentials", "/api/v1/items/7"))
        self.assertFalse(fits("no_credentials", "/api/v1/items/7", {"Authorization": "Bearer x"}))
        self.assertTrue(fits("other_users_resource", "/api/v1/items/7", {"Cookie": "s=1"}))
        self.assertFalse(fits("other_users_resource", "/api/v1/items/7"))
        self.assertTrue(fits("invalid_query", "/api/v1/items/7?page=abc"))
        self.assertFalse(fits("invalid_query", "/api/v1/items/7?other=abc"))
        self.assertTrue(fits("unsupported_method", "/api/v1/items/7", method="DELETE"))
        self.assertTrue(fits("unknown_route", "/api/v1/nothing"))
        self.assertFalse(fits("unknown_route", "/api/v1/items/7"))

    def test_exceptions_match_exact_location_and_allowed_rules(self):
        spec = c.load(STANDARD / "fixtures/openapi-pass.yaml")
        responses = spec["paths"]["/orders"]["post"]["responses"]
        del responses["422"]
        responses["400"] = {"$ref": "#/components/responses/Problem"}
        good = {"rule": "ERR-006", "where": "POST /orders", "reason": "r", "approved_by": "lead"}
        with Api() as api:
            for entry, expected in ((good, 0), ({**good, "where": "POST /other"}, 1),
                                    ({**good, "approved_by": ""}, 2), ({**good, "rule": "ERR-010"}, 2)):
                with self.subTest(entry=entry):
                    self.assertEqual(run_main(api, [("ex.json", [entry])], ["--exceptions", "@ex.json"],
                                              spec=spec)[0], expected)

    def test_config_paths_are_relative_to_the_config_file(self):
        import contextlib, io
        with Api() as api, tempfile.TemporaryDirectory() as tmp:
            shutil.copy(STANDARD / "fixtures/openapi-pass.yaml", Path(tmp, "openapi.yaml"))
            Path(tmp, "cases.json").write_text(json.dumps(api.config()))
            config = Path(tmp, "check.json")
            for data, expected in (({"spec": "openapi.yaml", "blackbox": "cases.json"}, 0),
                                   ({"spec": "openapi.yaml", "blackbox": "cases.json", "skip": "x"}, 2),
                                   ({"spec": "openapi.yaml"}, 2)):
                config.write_text(json.dumps(data))
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(c.main(["--config", str(config), "--local-only"]), expected)

    def test_crash_is_cannot_verify(self):
        spec = c.load(STANDARD / "fixtures/openapi-pass.yaml")
        spec["paths"]["/orders"]["post"]["responses"]["400"] = None
        with Api() as api:
            self.assertEqual(run_main(api, spec=spec)[0], 2)


class SchemaShapes(unittest.TestCase):
    PROBLEM = {"type": "object", "required": ["title", "status", "trace_id"],
               "properties": {"title": {"type": "string"}, "status": {"type": "integer"},
                              "trace_id": {"type": "string"}}}

    def check(self, schema, version="3.1.0", extra=None):
        body = {"content": {"application/problem+json": {"schema": schema}}}
        doc = {"openapi": version, "components": {"schemas": {"P": self.PROBLEM, "S": {"type": "string"}}},
               "paths": {"/a": {"get": {"responses": {"400": body, "500": body}}}, **(extra or {})}}
        return ids(c.check_contract(doc)[0])

    def test_conforming_refinements_pass(self):
        with_title = lambda title: {**self.PROBLEM, "properties": {**self.PROBLEM["properties"], "title": title}}
        for schema in ({"allOf": [self.PROBLEM, {"properties": {"status": {"minimum": 400},
                                                               "title": {"maxLength": 80}}}]},
                       with_title({"allOf": [{"$ref": "#/components/schemas/S"}]}),
                       with_title({"const": "Bad"}),
                       {"$ref": "#/components/schemas/P", "required": ["trace_id"]}):
            with self.subTest(schema=schema):
                self.assertEqual(self.check(schema), set())

    def test_conflicts_and_siblings_are_seen(self):
        for schema in ({"allOf": [{"properties": {"title": {"type": "integer"}}}, self.PROBLEM]},
                       {"$ref": "#/components/schemas/P", "properties": {"title": {"type": "integer"}}},
                       {**self.PROBLEM, "type": "array"}):
            with self.subTest(schema=schema):
                self.assertIn("ERR-002", self.check(schema))

    def test_siblings_of_a_named_ref_are_merged(self):
        named = {"V": {"$ref": "#/components/schemas/P", "properties": {"title": {"type": "integer"}}},
                 "W": {"$ref": "#/components/schemas/P", "required": ["status", "type"]}}
        def run(name):
            body = {"content": {"application/problem+json": {"schema": {"$ref": f"#/components/schemas/{name}"}}}}
            doc = {"openapi": "3.1.0", "components": {"schemas": {"P": self.PROBLEM, **named}},
                   "paths": {"/a": {"get": {"responses": {"400": body, "500": body}}}}}
            return ids(c.check_contract(doc)[0])
        self.assertIn("ERR-002", run("V"))
        self.assertEqual(run("W"), set())

    def test_status_pinned_by_enum_or_oneof(self):
        def run(status, code):
            schema = {**self.PROBLEM, "properties": {**self.PROBLEM["properties"], "status": status}}
            body = {"content": {"application/problem+json": {"schema": schema}}}
            doc = {"openapi": "3.1.0", "paths": {"/a": {"get": {"responses": {code: body, "500": body}}}}}
            return {w.split(" -> ")[1] for r, w, m in c.check_contract(doc)[0] if r == "ERR-003"}
        self.assertEqual(run({"type": "integer", "enum": [400, 404]}, "404"), {"500"})
        self.assertEqual(run({"type": "integer", "oneOf": [{"const": 500}]}, "404"), {"404"})
        self.assertEqual(run({"type": "integer"}, "404"), set())

    def test_422_items(self):
        items = {"type": "object", "required": ["detail", "pointer"]}
        for errors, bad in (({"type": ["array"], "items": items}, False),
                            ({"allOf": [{"type": "array", "items": items}]}, False),
                            ({"type": "array", "items": {**items, "properties": {"detail": {"type": "integer"}}}}, True),
                            ({"type": "array", "items": {**items, "type": "string"}}, True)):
            schema = {**self.PROBLEM, "required": ["type", "title", "status", "trace_id", "errors"],
                      "properties": {**self.PROBLEM["properties"], "type": {"type": "string"}, "errors": errors}}
            body = {"content": {"application/problem+json": {"schema": schema}}}
            doc = {"openapi": "3.1.0", "paths": {"/a": {"post": {"requestBody": {},
                   "responses": {"422": body, "500": body}}}}}
            with self.subTest(errors=errors):
                self.assertEqual("ERR-006" in ids(c.check_contract(doc)[0]), bad)

    def test_headers_a_status_requires_must_be_declared(self):
        doc = c.load(STANDARD / "fixtures" / "openapi-pass.yaml")
        problem = doc["components"]["responses"]["Problem"]
        doc["paths"]["/orders"]["post"]["responses"].update({"401": problem, "405": problem, "429": problem})
        found = {(r, w.split(" -> ")[1]) for r, w, m in c.check_contract(doc)[0] if "header" in m}
        self.assertEqual(found, {("ERR-008", "401"), ("ERR-008", "405"), ("ERR-009", "429")})
        for code, name in (("401", "WWW-Authenticate"), ("405", "allow"), ("429", "Retry-After")):
            doc["components"]["responses"]["Problem"] = {**problem, "headers": {name: {"schema": {"type": "string"}}}}
            doc["paths"]["/orders"]["post"]["responses"][code] = doc["components"]["responses"]["Problem"]
        left = {(r, w.split(" -> ")[1]) for r, w, m in c.check_contract(doc)[0] if "header" in m}
        self.assertEqual(left, set())

    def test_fixed_status_must_equal_the_response_code(self):
        doc = c.load(STANDARD / "fixtures" / "openapi-pass.yaml")
        schema = doc["components"]["schemas"]["Problem"]
        schema["properties"]["status"] = {"type": "integer", "const": 500}
        self.assertIn("ERR-003", ids(c.check_contract(doc)[0]))  # 422 declared, status pinned to 500
        schema["properties"]["status"] = {"type": "integer", "enum": [400, 404]}
        self.assertIn("ERR-003", ids(c.check_contract(doc)[0]))  # the declared 422 is not among the values
        schema["properties"]["status"] = {"type": "integer", "enum": [400, 422]}
        self.assertNotIn("ERR-003", ids(c.check_contract(doc)[0]))  # shared schema, the code is allowed
        schema["properties"]["status"] = {"type": "integer"}
        self.assertNotIn("ERR-003", ids(c.check_contract(doc)[0]))

    def test_trace_id_must_be_required_string(self):
        doc = c.load(STANDARD / "fixtures" / "openapi-pass.yaml")
        schema = doc["components"]["schemas"]["Problem"]
        schema["required"].remove("trace_id")
        self.assertEqual(ids(c.check_contract(doc)[0]), {"ERR-013"})
        schema["required"].append("trace_id")
        schema["properties"]["trace_id"] = {"type": "integer"}
        self.assertEqual(ids(c.check_contract(doc)[0]), {"ERR-013"})

    def test_422_type_cannot_be_blank_or_optional(self):
        base = c.load(STANDARD / "fixtures" / "openapi-pass.yaml")
        for change in (lambda p: p["required"].remove("type"),
                       lambda p: p["properties"].update(type={"const": "about:blank"})):
            doc = json.loads(json.dumps(base))
            change(doc["components"]["schemas"]["Problem"])
            with self.subTest():
                self.assertIn("ERR-006", ids(c.check_contract(doc)[0]))

    def test_operations_next_to_a_path_ref_are_checked(self):
        doc = {"openapi": "3.1.0", "components": {"pathItems": {"A": {"get": {"responses": {}}}}},
               "paths": {"/a": {"$ref": "#/components/pathItems/A", "post": {"responses": {}}}}}
        self.assertEqual(c.check_contract(doc)[1], 2)

    def test_unsupported_constructs_stop_the_check(self):
        with self.assertRaises(c.CannotCheck):
            self.check(self.PROBLEM, version="3.2.0")


class ResponseEdges(unittest.TestCase):
    def test_invalid_values_are_violations(self):
        for bad in ('{"title":"x","status":400,"trace_id":"t","n":NaN}',
                    {**GOOD, "type": "localhost:80/a b"}, {**GOOD, "type": "http://[x"}):
            with self.subTest(body=bad):
                self.assertIn("ERR-002", respond(body=bad))
        for item in ({"detail": "", "pointer": "#/a"}, {"detail": "d", "pointer": "#/a~9"},
                     {"detail": "d", "pointer": "#/a b"}):
            with self.subTest(item=item):
                self.assertIn("ERR-006", respond(422, body={**GOOD, "status": 422, "errors": [item]}))

    def test_signatures(self):
        for leak in ("postgres://app:pa/ss@db:5432/x", "postgresql+asyncpg://app:pw@db/x",
                     'null value violates not-null constraint', 'violates unique constraint "users_pkey"'):
            with self.subTest(leak=leak):
                self.assertIn("ERR-007", respond(body={**GOOD, "detail": leak}))
        self.assertNotIn("ERR-007", respond(body={**GOOD, "detail": "This violates uniqueness constraint: name taken"}))


class Gate(unittest.TestCase):
    """The hook script shared by Claude Code and Cursor, run inside a throwaway project."""

    def run_gate(self, tool, fixture, event, config=True):
        with tempfile.TemporaryDirectory() as tmp, Api() as api:
            shutil.copytree(STANDARD, Path(tmp, "standard"))
            if config:
                shutil.copy(STANDARD / "fixtures" / fixture, Path(tmp, "openapi.yaml"))
                Path(tmp, "cases.json").write_text(json.dumps(api.config()))
                Path(tmp, ".api-check.json").write_text('{"spec": "openapi.yaml", "blackbox": "cases.json"}')
            return subprocess.run(
                [sys.executable, str(Path(tmp, "standard/integrations/gate.py")), tool],
                input=json.dumps(event), capture_output=True, text=True)

    def test_passing_project_is_silent(self):
        for tool in ("claude", "cursor"):
            done = self.run_gate(tool, "openapi-pass.yaml", {"status": "completed"})
            self.assertEqual((done.returncode, done.stdout.strip()), (0, ""), done.stderr)

    def test_spec_only_config_cannot_pass(self):
        with tempfile.TemporaryDirectory() as tmp:
            shutil.copytree(STANDARD, Path(tmp, "standard"))
            shutil.copy(STANDARD / "fixtures/openapi-pass.yaml", Path(tmp, "openapi.yaml"))
            Path(tmp, ".api-check.json").write_text('{"spec": "openapi.yaml"}')
            done = subprocess.run([sys.executable, str(Path(tmp, "standard/integrations/gate.py")), "claude"],
                                  input="{}", capture_output=True, text=True)
        self.assertEqual(done.returncode, 2)
        self.assertIn("CANNOT VERIFY", done.stderr)

    def test_claude_blocks_once_then_warns(self):
        first = self.run_gate("claude", "openapi-fail.yaml", {"stop_hook_active": False})
        self.assertEqual(first.returncode, 2)
        self.assertIn("ERR-001", first.stderr)
        again = self.run_gate("claude", "openapi-fail.yaml", {"stop_hook_active": True})
        self.assertEqual(again.returncode, 0)
        self.assertIn("still failing", json.loads(again.stdout)["systemMessage"])

    def test_cursor_sends_followup_only_when_completed(self):
        done = self.run_gate("cursor", "openapi-fail.yaml", {"status": "completed"})
        self.assertIn("ERR-001", json.loads(done.stdout)["followup_message"])
        aborted = self.run_gate("cursor", "openapi-fail.yaml", {"status": "aborted"})
        self.assertEqual(aborted.stdout.strip(), "")

    def test_hook_never_sends_cases_to_another_host(self):
        with tempfile.TemporaryDirectory() as tmp:
            shutil.copytree(STANDARD, Path(tmp, "standard"))
            shutil.copy(STANDARD / "fixtures/openapi-pass.yaml", Path(tmp, "openapi.yaml"))
            Path(tmp, "cases.json").write_text(json.dumps({"base_url": "https://api.example.com", "cases": []}))
            Path(tmp, ".api-check.json").write_text('{"spec": "openapi.yaml", "blackbox": "cases.json"}')
            done = subprocess.run([sys.executable, str(Path(tmp, "standard/integrations/gate.py")), "claude"],
                                  input="{}", capture_output=True, text=True)
        self.assertEqual(done.returncode, 2)
        self.assertIn("localhost", done.stderr)

    def test_missing_config_does_not_pass(self):
        done = self.run_gate("claude", None, {}, config=False)
        self.assertEqual(done.returncode, 2)
        self.assertIn(".api-check.json", done.stderr)


if __name__ == "__main__":
    unittest.main()
