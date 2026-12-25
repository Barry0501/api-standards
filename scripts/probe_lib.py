"""Helpers for a runtime probe: a script that sends real requests to a running API and checks each response against
docs/rules.md. Standard library only.

A probe is written per service (see examples/probe_example.py): the scenarios (which endpoints to call, with which
bodies, with which role) belong to the service, the recording and the response checks are the same everywhere and
live here. The probe writes a JSON file that scripts/runtime_report.py turns into the HTML report.

    from probe_lib import Probe
    P = Probe("127.0.0.1", 8080, base="/api/v1", origin="http://localhost:3000", title="My API")
    st, hd, j, b = P.call("GET", "/health", use_cookie=False)
    P.common("GET /health", st, hd, j, b)        # checks that hold for every response
    P.rec("STS-002", st == 200, "GET /health", f"status {st}")   # one check of your own
    P.save("probe-result.json")

A password or token must not reach the result file. A value under a key naming a password, secret or token is
hidden, and so are the probe's own session; give every other secret value (a password sent inside an array, say) to
`Probe(..., secrets=[...])`.

Only point a probe at a local or disposable instance with test data: it sends invalid and hostile requests on purpose.

Result file format (version 1):
    {"version": 1, "meta": {"title", "base_path", "generated_at"},
     "log":     [{"i", "method", "path", "origin", "session", "req_ct", "extra", "req_body", "status",
                  "resp_headers", "resp_body"}],
     "results": [{"rule", "ok", "kind", "where", "detail", "xid"}]}
`kind` is "pass", "fail", "warn" (suspected, a person decides) or "skip" (the case could not test the rule).
`xid` is the index in `log` of the exchange the check belongs to; `path` has no base path and no query separation
needed: the report matches it against the OpenAPI paths.
"""
import collections
import datetime
import http.client
import json
import re
import urllib.parse

UPPER = re.compile(r"^[A-Z][A-Z0-9_]*$")
SNAKE = re.compile(r"^[a-z][a-z0-9_]*$")
TECH = re.compile(r"(stack backtrace|panicked at|sqlx|SELECT |INSERT |postgres|\.rs:\d+|/Users/|thread '|SQLSTATE|Traceback)", re.I)
ISO_Z = re.compile(r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(\.\d+)?Z$")
DATE_ONLY = re.compile(r"^\d{4}-\d\d-\d\d$")
MONEY = re.compile(r"(amount|price|fee|cost|balance|salary)$|(^|_)total$")
ALLOWED_STATUS = {200, 201, 202, 204, 400, 401, 403, 404, 409, 412, 413, 422, 429, 500, 503}
ERROR_STATUS = {400, 401, 403, 404, 409, 412, 413, 422, 429, 500, 503}


SENSITIVE_KEY = re.compile(r"token|secret|password", re.I)
FORM_SECRET = re.compile(r"((?:token|secret|password)[\w-]*=)[^&\s]+", re.I)


def mask(text: str, secrets=()) -> str:
    """text with every secret value replaced, also as JSON or a form writes it."""
    for s in sorted(secrets, key=len, reverse=True):
        for form in (s, json.dumps(s)[1:-1], json.dumps(s, ensure_ascii=False)[1:-1],
                     urllib.parse.quote(s, safe=""), urllib.parse.quote_plus(s)):
            text = text.replace(form, "***")
    return text


def hide(v, secrets=()):
    """A parsed JSON value with secrets hidden at every depth: by key name, and by value."""
    if isinstance(v, dict):
        return {mask(k, secrets): ("***" if SENSITIVE_KEY.search(k) else hide(x, secrets)) for k, x in v.items()}
    if isinstance(v, list):
        return [hide(x, secrets) for x in v]
    if isinstance(v, str):
        return mask(v, secrets)
    if isinstance(v, (int, float)) and not isinstance(v, bool) and str(v) in secrets:
        return "***"
    return v


class Probe:
    def __init__(self, host, port, base="", origin=None, title="API runtime report", timeout=15, secrets=()):
        self.secrets = {str(s) for s in secrets if s}
        self.host, self.port, self.base, self.origin, self.title, self.timeout = host, port, base, origin, title, timeout
        self.cookie = None          # "name=value" of the session cookie; set it after login
        self.bearer = None          # or the bearer token of a client that is not a browser (HDR-003); set the one the operations accept
        self.log = []
        self.results = []

    def _secrets(self) -> set:
        session = (self.bearer, (self.cookie or "").partition("=")[2])
        return self.secrets | {v for v in session if v}

    # ---------------------------------------------------------------- sending
    def call(self, method, path, body=None, raw=None, headers=None, origin="default", use_cookie=True):
        """Send one request. `body` is sent as JSON; `raw` is sent as given (bytes). Returns (status, headers, json, bytes).
        `origin="default"` sends the probe's Origin, `origin=None` sends none, any other string is sent as is."""
        org = self.origin if origin == "default" else origin
        h = {"Accept": "application/json"}
        if org:
            h["Origin"] = org
        if use_cookie and self.cookie:
            h["Cookie"] = self.cookie
        if use_cookie and self.bearer:
            h["Authorization"] = f"Bearer {self.bearer}"
        data = raw
        if data is None and body is not None:
            data = json.dumps(body).encode()
            h["Content-Type"] = "application/json"
        if raw is not None and isinstance(raw, str):
            data = raw.encode()
        if headers:
            h.update(headers)
        conn = http.client.HTTPConnection(self.host, self.port, timeout=self.timeout)
        conn.request(method, self.base + path, body=data, headers=h)
        r = conn.getresponse()
        b = r.read()
        conn.close()
        try:
            j = json.loads(b) if b else None
        except ValueError:
            j = None
        hdrs = {k.lower(): v for k, v in r.getheaders()}
        secrets = self._secrets()
        self.log.append({
            "i": len(self.log), "method": method, "path": mask(path, secrets), "origin": org, "session": bool(use_cookie and (self.cookie or self.bearer)),
            "req_ct": h.get("Content-Type"),
            "extra": {k: mask(v, secrets) for k, v in (headers or {}).items() if k.lower() in ("if-match", "idempotency-key")},
            "req_body": self._show_request(data, secrets), "status": r.status,
            "resp_headers": {k: mask(v, secrets) for k, v in self._show_headers(hdrs).items()},
            "resp_body": self._show_response(j, b, secrets),
        })
        return r.status, hdrs, j, b

    @staticmethod
    def _show_request(data, secrets=()):
        if data is None:
            return None
        try:
            x = json.loads(data)
        except ValueError:
            return mask(FORM_SECRET.sub(r"\1***", data.decode("utf-8", "replace")), secrets)[:400]
        return json.dumps(hide(x, secrets), ensure_ascii=False)[:400]

    @staticmethod
    def _show_response(j, b, secrets=()):
        """The response body as recorded: a token, secret or password anywhere in it is hidden."""
        if not b:
            return ""
        if j is None:
            return mask(b.decode("utf-8", "replace"), secrets)[:600]
        return json.dumps(hide(j, secrets), ensure_ascii=False)[:600]

    @staticmethod
    def _show_headers(hdrs):
        shown = {k: hdrs[k] for k in ("x-request-id", "content-type", "cache-control", "etag", "location", "retry-after") if k in hdrs}
        if "set-cookie" in hdrs:   # never keep a session value in a report
            c = hdrs["set-cookie"]
            shown["set-cookie"] = c.split("=")[0] + "=<hidden>; " + ";".join(c.split(";")[1:]).strip()
        return shown

    def login_cookie(self, set_cookie_header):
        """Keep the `name=value` part of a Set-Cookie header as the session."""
        self.cookie = set_cookie_header.split(";")[0]

    # ---------------------------------------------------------------- recording
    def rec(self, rule, ok, where, detail="", kind=None):
        """Record one check of `rule` for the exchange just made. kind: None (derived from ok), "warn" or "skip".
        A RES-006 check whose detail is exactly "status 403" is recorded as skipped: the permission is checked before
        the body is read, so that case says nothing about the body."""
        if rule == "RES-006" and detail == "status 403":   # permission is checked before the body is read: the case tests nothing
            kind, detail = "skip", "status 403: permission checked before the body"
        k = kind or ("pass" if ok else "fail")
        secrets = self._secrets()
        self.results.append({"rule": rule, "ok": bool(ok) or k in ("skip",), "kind": k, "where": mask(where, secrets),
                             "detail": mask(detail, secrets),
                             "xid": len(self.log) - 1})

    # ---------------------------------------------------------------- checks that hold for every response
    def common(self, where, st, hd, j, b):
        ok = "x-request-id" in hd
        self.rec("HDR-001", ok, where, "" if ok else "missing X-Request-Id")
        if b:
            ct = hd.get("content-type", "")
            self.rec("HDR-002", ct.lower().replace(" ", "") == "application/json;charset=utf-8", where, ct)
        self.rec("STS-003", st < 500, where, f"status {st}")
        if st >= 400:
            e = j.get("error") if isinstance(j, dict) else None
            good = isinstance(e, dict) and all(k in e for k in ("code", "message", "details", "trace_id")) and isinstance(e.get("details"), list)
            self.rec("ERR-001", good, where, "" if good else f"body={str(hide(j, self._secrets()))[:90]}")
            if isinstance(e, dict):
                self.rec("ERR-002", isinstance(e.get("code"), str) and bool(UPPER.match(e["code"])), where, str(e.get("code")))
                self.rec("ERR-005", e.get("trace_id") == hd.get("x-request-id"), where, f"{e.get('trace_id')} vs {hd.get('x-request-id')}")
                self.rec("ERR-004", not TECH.search(json.dumps(e)), where, str(hide(e.get("message", ""), self._secrets()))[:80])
                self.rec("RES-001", set(j) <= {"error"}, where, f"top-level keys {sorted(j)}")
            self.rec("STS-002", st in ERROR_STATUS, where, f"status {st} is not in the status table")
        elif st != 204 and isinstance(j, dict):
            self.rec("RES-001", set(j) <= {"data", "pagination", "meta"} and "data" in j, where, f"top-level keys {sorted(j)}")

    def walk(self, body, where):
        """Data format checks on a success body: field names, IDs, timestamps, dates, money."""
        bad, warn = collections.defaultdict(list), collections.defaultdict(list)

        def go(v, path):
            if isinstance(v, dict):
                for k, x in v.items():
                    if not SNAKE.match(k):
                        bad["DAT-001"].append(f"key {path}.{k} is not snake_case")
                    if (k == "id" or k.endswith("_id")) and x is not None and not isinstance(x, str):
                        bad["DAT-006"].append(f"{path}.{k} = {x!r} is not a string")
                    if k.endswith("_at") and isinstance(x, str) and not ISO_Z.match(x):
                        bad["DAT-002"].append(f"{path}.{k} = {x}")
                    if k.endswith("_date") and isinstance(x, str) and not DATE_ONLY.match(x):
                        bad["DAT-003"].append(f"{path}.{k} = {x}")
                    if MONEY.search(k) and isinstance(x, (int, float)) and not isinstance(x, bool):
                        # a bare `total` is often a count: let a person decide
                        (warn if k == "total" else bad)["DAT-005"].append(f"{path}.{k} = {x} is a bare number")
                    go(x, f"{path}.{k}")
            elif isinstance(v, list):
                for x in v:
                    go(x, path + "[]")

        go(body, "")
        for rule in ("DAT-001", "DAT-002", "DAT-003", "DAT-005", "DAT-006"):
            if bad[rule]:
                self.rec(rule, False, where, "; ".join(sorted(set(bad[rule]))[:5]))
            elif warn[rule]:
                self.rec(rule, False, where, "; ".join(sorted(set(warn[rule]))[:5]), kind="warn")
            else:
                self.rec(rule, True, where, "")

    # ---------------------------------------------------------------- output
    def save(self, path, append=False):
        """Write the result file. With append=True, add to the file another probe wrote (one probe per module, one
        file for the report): its log and results are kept, this probe's come after them."""
        log, results = list(self.log), list(self.results)
        title = self.title
        if append:
            try:
                with open(path, encoding="utf-8") as f:
                    old = json.load(f)
            except (OSError, ValueError):
                old = None
            if isinstance(old, dict) and old.get("version") == 1:
                n = len(old["log"])
                log = old["log"] + [{**e, "i": e["i"] + n} for e in log]
                results = old["results"] + [{**r, "xid": r["xid"] + n} for r in results]
                if old.get("meta", {}).get("title") and old["meta"]["title"] != title:
                    title = f'{old["meta"]["title"]} + {title}'
        data = {"version": 1, "meta": {"title": title, "base_path": self.base,
                                       "generated_at": datetime.datetime.now().isoformat(timespec="seconds")},
                "log": log, "results": results}
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
        return data

    def summary(self):
        by = collections.defaultdict(lambda: collections.Counter())
        for r in self.results:
            by[r["rule"]][r["kind"]] += 1
        lines = [f"checks: {len(self.results)}  failed: {sum(1 for r in self.results if r['kind'] == 'fail')}"]
        for rule in sorted(by):
            c = by[rule]
            lines.append(f"{'FAIL' if c['fail'] else 'ok  '} {rule}: {c['pass']} passed, {c['fail']} failed"
                         + (f", {c['warn']} suspected" if c["warn"] else "") + (f", {c['skip']} skipped" if c["skip"] else ""))
        return "\n".join(lines)
