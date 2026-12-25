#!/usr/bin/env python3
"""Example runtime probe: one service's scenarios, written with scripts/probe_lib.py.

This is a worked example, not a generic tool: the endpoints, the roles and the request bodies below belong to one
service (session login at /auth/login, then products, leads, orders, plans and users). To probe another service, copy
this file and keep what fits: the structure (anonymous calls, login, lists, writes, a second role) and the kinds of
hostile request (array or string where an object is documented, foreign or missing Origin, page_size over the limit,
unknown sort field, missing or stale If-Match, a reused Idempotency-Key). Change the paths, bodies and expected statuses.

Run it against a LOCAL, DISPOSABLE instance with test accounts only. It creates data and sends invalid requests.

    python3 examples/probe_example.py --port 8080 --base /api/v1 --origin http://localhost:3000 \\
        --user admin --password-file /path/to/password --out probe-result.json
    python3 scripts/runtime_report.py --probe probe-result.json --spec path/to/openapi.yaml

Every check is tied to a rule code of docs/rules.md. The report shows which rules the probe could not test.
"""
import argparse
import json
import os
import re
import secrets
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from probe_lib import Probe  # noqa: E402

ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
ap.add_argument("--host", default="127.0.0.1")
ap.add_argument("--port", type=int, required=True)
ap.add_argument("--base", default="", help="base path of the API, for example /api/v1")
ap.add_argument("--origin", required=True, help="an allowed browser Origin, sent on writes")
ap.add_argument("--user", required=True, help="username of an ADMIN-like test account")
ap.add_argument("--password-file", type=Path, required=True, help="file holding that account's password (never put it on the command line)")
ap.add_argument("--title", default="API runtime report")
ap.add_argument("--out", type=Path, default=Path("probe-result.json"))
args = ap.parse_args()

P = Probe(args.host, args.port, base=args.base, origin=args.origin, title=args.title)
ORIGIN, USER = args.origin, args.user
PW = args.password_file.read_text().strip()
P.secrets.add(PW)   # the cases below send it inside arrays and strings, where no key name marks it as a password
BASE = args.base
HOST, PORT = args.host, args.port

# ---------- 0. health, unknown route, unauthenticated ----------
st, hd, j, b = P.call("GET", "/health", use_cookie=False); P.common("GET /health", st, hd, j, b)
st, hd, j, b = P.call("GET", "/nope", use_cookie=False); P.common("GET /nope", st, hd, j, b)
P.rec("STS-002", st == 404, "GET /nope", f"status {st}")
st, hd, j, b = P.call("GET", "/auth/me", use_cookie=False); P.common("GET /auth/me (no session)", st, hd, j, b)
P.rec("STS-002", st == 401, "GET /auth/me (no session)", f"status {st}")

# ---------- 1. login: body shapes (RES-006) ----------
LOGIN = "POST /auth/login"
cases = {
    "array of values": [USER, PW],
    "array in other order": [PW, USER],
    "string": "text", "number": 7, "null": None, "empty array": [],
    "nested array in field": {"username": [USER], "password": [PW]},
}
for name, body in cases.items():
    st, hd, j, b = P.call("POST", "/auth/login", raw=json.dumps(body).encode(), headers={"Content-Type": "application/json"}, use_cookie=False)
    P.common(f"{LOGIN} [{name}]", st, hd, j, b)
    P.rec("RES-006", st == 400, f"{LOGIN} [{name}]", f"status {st}")
st, hd, j, b = P.call("POST", "/auth/login", raw=b"{broken", headers={"Content-Type": "application/json"}, use_cookie=False)
P.common(f"{LOGIN} [broken json]", st, hd, j, b); P.rec("STS-002", st == 400, f"{LOGIN} [broken json]", f"status {st}")
st, hd, j, b = P.call("POST", "/auth/login", raw=b"username=a", headers={"Content-Type": "text/plain"}, use_cookie=False)
P.common(f"{LOGIN} [wrong content-type]", st, hd, j, b); P.rec("HDR-002", st == 400, f"{LOGIN} [wrong content-type]", f"status {st} (request must be application/json else 400)")
st, hd, j, b = P.call("POST", "/auth/login", body={"username": USER, "password": PW, "x": 1}, use_cookie=False)
P.common(f"{LOGIN} [extra field]", st, hd, j, b)
st, hd, j, b = P.call("POST", "/auth/login", body={"username": USER, "password": "wrong"}, use_cookie=False)
P.common(f"{LOGIN} [wrong password]", st, hd, j, b)

# CSRF on a write without session cookie dependence
st, hd, j, b = P.call("POST", "/auth/login", body={"username": USER, "password": PW}, origin="https://evil.example", use_cookie=False)
P.common(f"{LOGIN} [foreign Origin]", st, hd, j, b); P.rec("HDR-003", st == 403, f"{LOGIN} [foreign Origin]", f"status {st}")
st, hd, j, b = P.call("POST", "/auth/login", body={"username": USER, "password": PW}, origin=None, use_cookie=False)
P.common(f"{LOGIN} [no Origin]", st, hd, j, b); P.rec("HDR-003", st == 403, f"{LOGIN} [no Origin]", f"status {st}")

# real login
st, hd, j, b = P.call("POST", "/auth/login", body={"username": USER, "password": PW}, use_cookie=False)
P.common(f"{LOGIN} [ok]", st, hd, j, b)
sc = hd.get("set-cookie", "")
if st == 200 and sc:
    P.login_cookie(sc)
    P.rec("HDR-003", "HttpOnly" in sc and "SameSite=Lax" in sc and "Path=/" in sc and "Domain" not in sc, "login Set-Cookie", sc.split("=")[0] + "; " + "; ".join(p.strip().split("=")[0] for p in sc.split(";")[1:]))
    P.rec("HDR-003", "token" not in json.dumps(j).lower() and "session" not in json.dumps(j).lower().replace("session_", ""), "login body has no session token", str(j)[:100])
else:
    print("LOGIN FAILED", st, j); sys.exit(2)

# ---------- 2. lists ----------
LISTS = ["/products", "/leads", "/orders", "/users", "/plans"]
for p in LISTS:
    w = f"GET {p}"
    st, hd, j, b = P.call("GET", p); P.common(w, st, hd, j, b)
    if st == 200:
        P.rec("RES-002", isinstance(j.get("data"), list) and isinstance(j.get("pagination"), dict), w, str(list(j)))
        pg = j.get("pagination") or {}
        P.rec("COL-002", all(k in pg for k in ("page", "page_size", "total_items", "total_pages")), w, str(pg))
        P.rec("COL-001", pg.get("page_size") == 10, w + " default page_size", str(pg.get("page_size")))
        P.rec("HDR-006", hd.get("cache-control", "").lower() == "no-store", w, hd.get("cache-control", "(none)"))
        P.walk(j, w)
    for q, rule, label in [("page_size=51", "COL-001", "page_size over 50"), ("page_size=0", "COL-001", "page_size 0"), ("page=0", "COL-001", "page 0"),
                           ("page=abc", "STS-003", "page not a number"), ("sort=%2Bcreated_at", "COL-003", "sort with +"),
                           ("sort=nope", "COL-003", "sort unknown field"), ("sort_by=name", "COL-003", "sort_by param")]:
        st, hd, j, b = P.call("GET", f"{p}?{q}"); P.common(f"{w}?{q}", st, hd, j, b)
        if rule == "STS-003": P.rec(rule, st == 400, f"{w}?{q}", f"status {st}")
        elif q.startswith("sort_by"): P.rec("COL-005", st == 400, f"{w}?{q}", f"status {st} (an unsupported parameter should be rejected)") if False else None
        else: P.rec(rule, st == 400, f"{w}?{q}", f"status {st} ({label} must be 400)")
    st, hd, j, b = P.call("GET", p, use_cookie=False); P.common(f"{w} (no session)", st, hd, j, b); P.rec("STS-002", st == 401, f"{w} (no session)", f"status {st}")

# ---------- 3. writes: shape, Origin, Idempotency ----------
body_p = {"name": "Probe product " + uuid.uuid4().hex[:8], "unit_price": 100000}
WP = "POST /products"
for name, body in {"array of values": ["Probe product", 100000], "array in other order": [100000, "Probe product"], "string": "x", "null": None}.items():
    st, hd, j, b = P.call("POST", "/products", raw=json.dumps(body).encode(), headers={"Content-Type": "application/json", "Idempotency-Key": str(uuid.uuid4())})
    P.common(f"{WP} [{name}]", st, hd, j, b); P.rec("RES-006", st == 400, f"{WP} [{name}]", f"status {st}")
st, hd, j, b = P.call("POST", "/products", body={"name": ["a"], "unit_price": [1]}, headers={"Idempotency-Key": str(uuid.uuid4())})
P.common(f"{WP} [array in fields]", st, hd, j, b); P.rec("RES-006", st == 400, f"{WP} [array in fields]", f"status {st}")
st, hd, j, b = P.call("POST", "/products", body=body_p, origin="https://evil.example", headers={"Idempotency-Key": str(uuid.uuid4())})
P.common(f"{WP} [foreign Origin]", st, hd, j, b); P.rec("HDR-003", st == 403, f"{WP} [foreign Origin]", f"status {st}")
st, hd, j, b = P.call("POST", "/products", body=body_p, origin=None, headers={"Idempotency-Key": str(uuid.uuid4())})
P.common(f"{WP} [no Origin]", st, hd, j, b); P.rec("HDR-003", st == 403, f"{WP} [no Origin]", f"status {st}")
st, hd, j, b = P.call("POST", "/products", body={"name": "", "unit_price": -5}, headers={"Idempotency-Key": str(uuid.uuid4())})
P.common(f"{WP} [invalid values]", st, hd, j, b); P.rec("STS-002", st == 422, f"{WP} [invalid values]", f"status {st}")
if st == 422:
    d = j["error"]["details"]; P.rec("ERR-006", isinstance(d, list) and len(d) >= 1 and all("field" in x and "issue" in x for x in d), f"{WP} [invalid values]", str(d)[:100])

key = str(uuid.uuid4())
st, hd, j, b = P.call("POST", "/products", body=body_p, headers={"Idempotency-Key": key}); P.common(f"{WP} [create]", st, hd, j, b)
P.rec("MTH-003", st == 201, f"{WP} [create]", f"status {st}")
pid = None
if st == 201:
    pid = j["data"]["id"]; P.walk(j, f"{WP} [create]")
    P.rec("HDR-007", "location" in hd, f"{WP} [create]", "Location header" if "location" in hd else "no Location on 201")
    P.rec("HDR-005", "etag" in hd, f"{WP} [create]", "ETag" if "etag" in hd else "no ETag")
    P.rec("RES-005", len(j["data"]) >= 4, f"{WP} [create]", "full object returned")
st2, hd2, j2, b2 = P.call("POST", "/products", body=body_p, headers={"Idempotency-Key": key}); P.common(f"{WP} [same key, same body]", st2, hd2, j2, b2)
P.rec("HDR-004", st2 in (200, 201) and (j2 or {}).get("data", {}).get("id") == pid, f"{WP} [same key, same body]", f"status {st2}")
st3, hd3, j3, b3 = P.call("POST", "/products", body={"name": "Other", "unit_price": 5}, headers={"Idempotency-Key": key}); P.common(f"{WP} [same key, other body]", st3, hd3, j3, b3)
P.rec("HDR-004", st3 == 409 and (j3 or {}).get("error", {}).get("code") == "IDEMPOTENCY_KEY_REUSED", f"{WP} [same key, other body]", f"status {st3} {(j3 or {}).get('error', {}).get('code')}")
st4, hd4, j4, b4 = P.call("POST", "/products", body=body_p)
P.common(f"{WP} [no Idempotency-Key]", st4, hd4, j4, b4)

if pid:
    w = f"GET /products/{{id}}"
    st, hd, j, b = P.call("GET", f"/products/{pid}"); P.common(w, st, hd, j, b); P.walk(j, w)
    P.rec("HDR-005", "etag" in hd, w, "ETag" if "etag" in hd else "no ETag on GET")
    etag = hd.get("etag")
    ver = j["data"].get("version")
    wp = "PATCH /products/{id}"
    st, hd, j, b = P.call("PATCH", f"/products/{pid}", body={"description": "x"}); P.common(wp + " [no If-Match]", st, hd, j, b)
    P.rec("HDR-005", st == 400 and (j or {}).get("error", {}).get("code") == "IF_MATCH_REQUIRED", wp + " [no If-Match]", f"status {st} {(j or {}).get('error', {}).get('code')}")
    st, hd, j, b = P.call("PATCH", f"/products/{pid}", body={"description": "x"}, headers={"If-Match": '"999"'}); P.common(wp + " [stale If-Match]", st, hd, j, b)
    P.rec("HDR-005", st == 412, wp + " [stale If-Match]", f"status {st}")
    st, hd, j, b = P.call("PATCH", f"/products/{pid}", raw=json.dumps(["x"]).encode(), headers={"If-Match": etag or '"1"', "Content-Type": "application/json"}); P.common(wp + " [array body]", st, hd, j, b)
    P.rec("RES-006", st == 400, wp + " [array body]", f"status {st}")
    st, hd, j, b = P.call("PATCH", f"/products/{pid}", body={"description": "changed"}, headers={"If-Match": etag or '"1"'}); P.common(wp + " [ok]", st, hd, j, b)
    P.rec("RES-005", st == 200, wp + " [ok]", f"status {st}")
    P.rec("HDR-005", st == 200 and "etag" in hd and (j["data"].get("version") == (ver or 0) + 1), wp + " [ok] version", f"{ver} -> {(j or {}).get('data', {}).get('version')}")
    st, hd, j, b = P.call("PUT", f"/products/{pid}", body=body_p); P.common("PUT /products/{id}", st, hd, j, b)
    st, hd, j, b = P.call("DELETE", f"/products/{pid}"); P.common("DELETE /products/{id}", st, hd, j, b)
    st, hd, j, b = P.call("GET", f"/products/{uuid.uuid4()}"); P.common("GET /products/{random uuid}", st, hd, j, b); P.rec("STS-002", st == 404, "GET /products/{random uuid}", f"status {st}")
    st, hd, j, b = P.call("GET", "/products/not-an-id"); P.common("GET /products/not-an-id", st, hd, j, b)
    st, hd, j, b = P.call("GET", f"/products/{pid}/pause"); P.common("GET /products/{id}/pause", st, hd, j, b)
    P.rec("MTH-002", st in (404, 405), "GET on an action URL", f"status {st}")
    st, hd, j, b = P.call("POST", f"/products/{pid}/pause", headers={"If-Match": '"1"'}); P.common("POST /products/{id}/pause [stale]", st, hd, j, b)
    st, hd, j, b = P.call("GET", f"/products/{pid}", use_cookie=False); P.common("GET /products/{id} (no session)", st, hd, j, b)

# method not supported
st, hd, j, b = P.call("PUT", "/products"); P.common("PUT /products (collection)", st, hd, j, b)
P.rec("STS-002", st in (404, 405), "PUT /products", f"status {st}")
P.rec("STS-002", st != 405, "PUT /products returns 405", "405 is not in the status table") if st == 405 else None

# order form & lead create with array bodies and a few more reads
for path in ["/leads", "/orders", "/users", "/plans"]:
    st, hd, j, b = P.call("POST", path, raw=json.dumps(["a", "b", "c"]).encode(), headers={"Content-Type": "application/json", "Idempotency-Key": str(uuid.uuid4())})
    P.common(f"POST {path} [array body]", st, hd, j, b); P.rec("RES-006", st == 400, f"POST {path} [array body]", f"status {st}")
for path in ["/auth/me", "/settings", "/leads/summary", "/orders/summary"]:
    st, hd, j, b = P.call("GET", path); P.common(f"GET {path}", st, hd, j, b)
    if st == 200: P.walk(j, f"GET {path}"); P.rec("HDR-006", hd.get("cache-control", "").lower() == "no-store", f"GET {path}", hd.get("cache-control", "(none)"))
st, hd, j, b = P.call("POST", "/auth/logout"); P.common("POST /auth/logout", st, hd, j, b)
st, hd, j, b = P.call("GET", "/auth/me"); P.common("GET /auth/me (after logout)", st, hd, j, b)
P.rec("HDR-003", st == 401, "session invalid after logout", f"status {st}")


# ---------- 4. as a STUDENT: the endpoints an admin may not write ----------
import secrets
SPW = secrets.token_urlsafe(14) + "aA1!"
P.cookie = None
st, hd, j, b = P.call("POST", "/auth/login", body={"username": USER, "password": PW}, use_cookie=False)
P.login_cookie(hd["set-cookie"])
sname = "probe" + secrets.token_hex(3)
st, hd, j, b = P.call("POST", "/users", body={"username": sname, "full_name": "Probe Student", "role": "STUDENT", "password": SPW}, headers={"Idempotency-Key": str(uuid.uuid4())})
P.common("POST /users [create student]", st, hd, j, b)
print("create student:", st, (j or {}).get("error"))
st, hd, j, b = P.call("POST", "/auth/logout"); P.cookie = None
st, hd, j, b = P.call("POST", "/auth/login", body={"username": sname, "password": SPW}, use_cookie=False)
print("student login:", st)
if st == 200:
    P.login_cookie(hd["set-cookie"])
    for path in ["/leads", "/orders", "/plans", "/products"]:
        for name, body in {"array of values": ["a", "b", "c"], "array of 6": [1, 2, 3, 4, 5, 6], "string": "x", "null": None}.items():
            st, hd, j, b = P.call("POST", path, raw=json.dumps(body).encode(), headers={"Content-Type": "application/json", "Idempotency-Key": str(uuid.uuid4())})
            P.common(f"STUDENT POST {path} [{name}]", st, hd, j, b)
            P.rec("RES-006", st == 400, f"STUDENT POST {path} [{name}]", f"status {st}")
    # leads: array of values in the declared field order
    st, hd, j, b = P.call("POST", "/leads", raw=json.dumps(["Probe lead", "0901234567", "", "", "", "", "", ""]).encode(), headers={"Content-Type": "application/json", "Idempotency-Key": str(uuid.uuid4())})
    P.common("STUDENT POST /leads [array in field order]", st, hd, j, b); P.rec("RES-006", st == 400, "STUDENT POST /leads [array in field order]", f"status {st}")
    st, hd, j, b = P.call("POST", "/plans", raw=json.dumps([1000000, 5, 2]).encode(), headers={"Content-Type": "application/json", "Idempotency-Key": str(uuid.uuid4())})
    P.common("STUDENT POST /plans [array in field order]", st, hd, j, b); P.rec("RES-006", st == 400, "STUDENT POST /plans [array in field order]", f"status {st}")
    st, hd, j, b = P.call("POST", "/plans", body={"revenue_target": 1000000, "consultations_target": 5, "orders_target": 2}, headers={"Idempotency-Key": str(uuid.uuid4())})
    P.common("STUDENT POST /plans [create]", st, hd, j, b); print("plan create:", st)
    if st == 201: P.walk(j, "STUDENT POST /plans [create]")
    st, hd, j, b = P.call("POST", "/leads", body={"name": "Probe lead", "phone": "0901234567"}, headers={"Idempotency-Key": str(uuid.uuid4())})
    P.common("STUDENT POST /leads [create]", st, hd, j, b); print("lead create:", st, (j or {}).get("error"))
    lid = (j or {}).get("data", {}).get("id") if st == 201 else None
    if lid:
        P.walk(j, "STUDENT POST /leads [create]")
        st, hd, j, b = P.call("POST", "/orders", raw=json.dumps({"lead_id": [lid], "items": {"quantity": 1}}).encode(), headers={"Content-Type": "application/json", "Idempotency-Key": str(uuid.uuid4())})
        P.common("STUDENT POST /orders [wrong nested types]", st, hd, j, b); P.rec("RES-006", st == 400, "STUDENT POST /orders [wrong nested types]", f"status {st}")
        st, hd, j, b = P.call("POST", "/orders", raw=json.dumps({"lead_id": lid, "items": [[1, "p"]], "delivery_method": "X", "delivery_address": "a", "sales_phone": "0901234567", "payment_method": "COD"}).encode(), headers={"Content-Type": "application/json", "Idempotency-Key": str(uuid.uuid4())})
        P.common("STUDENT POST /orders [array item]", st, hd, j, b); P.rec("RES-006", st == 400, "STUDENT POST /orders [array item in items]", f"status {st}")
        # another user's object: lead of student A read by nobody else; admin sees; tenant n/a
    for path in LISTS + ["/leads/summary", "/orders/summary"]:
        st, hd, j, b = P.call("GET", path); P.common(f"STUDENT GET {path}", st, hd, j, b)
        if st == 200: P.walk(j, f"STUDENT GET {path}")
    st, hd, j, b = P.call("GET", "/users"); P.common("STUDENT GET /users", st, hd, j, b); P.rec("STS-002", st == 403, "STUDENT GET /users", f"status {st}")


# ---------- 5. more endpoints, as the student ----------
if P.cookie:
    st, hd, j, b = P.call("GET", "/products?page_size=5"); prod = (j or {}).get("data", [{}])[0].get("id")
    st, hd, j, b = P.call("GET", "/leads?page_size=5"); lid = ((j or {}).get("data") or [{}])[0].get("id")
    st, hd, j, b = P.call("GET", "/plans?page_size=5"); plid = ((j or {}).get("data") or [{}])[0].get("id")
    if prod and lid:
        ob = {"lead_id": lid, "items": [{"product_id": prod, "quantity": 2}], "delivery_method": "DELIVERY", "delivery_address": "1 Test Street",
              "sales_phone": "0901234567", "payment_method": "CASH"}
        st, hd, j, b = P.call("POST", "/orders", body=ob, headers={"Idempotency-Key": str(uuid.uuid4())}); P.common("POST /orders [create]", st, hd, j, b)
        P.rec("MTH-003", st == 201, "POST /orders [create]", f"status {st}")
        oid = (j or {}).get("data", {}).get("id") if st == 201 else None
        if oid:
            P.walk(j, "POST /orders [create]"); P.rec("HDR-007", "location" in hd, "POST /orders [create]", "Location" if "location" in hd else "no Location on 201")
            st, hd, j, b = P.call("GET", f"/orders/{oid}"); P.common("GET /orders/{id}", st, hd, j, b); P.walk(j, "GET /orders/{id}")
            P.rec("HDR-006", hd.get("cache-control", "").lower() == "no-store", "GET /orders/{id}", hd.get("cache-control", "(none)"))
            P.rec("HDR-005", "etag" in hd, "GET /orders/{id}", "ETag" if "etag" in hd else "no ETag")
            st, hd, j, b = P.call("PATCH", f"/orders/{oid}", body={"note": "x"}); P.common("PATCH /orders/{id} [no If-Match]", st, hd, j, b)
            P.rec("HDR-005", st == 400 and (j or {}).get("error", {}).get("code") == "IF_MATCH_REQUIRED", "PATCH /orders/{id} [no If-Match]", f"status {st}")
            st, hd, j, b = P.call("PATCH", f"/orders/{oid}", raw=b'["x"]', headers={"If-Match": '"1"', "Content-Type": "application/json"}); P.common("PATCH /orders/{id} [array body]", st, hd, j, b)
            P.rec("RES-006", st == 400, "PATCH /orders/{id} [array body]", f"status {st}")
            st, hd, j, b = P.call("POST", f"/orders/{oid}/cancel", raw=b'["x"]', headers={"If-Match": '"1"', "Content-Type": "application/json"}); P.common("POST /orders/{id}/cancel [array body]", st, hd, j, b)
            P.rec("RES-006", st == 400, "POST /orders/{id}/cancel [array body]", f"status {st}")
            st, hd, j, b = P.call("POST", f"/orders/{oid}/deliver", headers={"If-Match": '"1"'}); P.common("POST /orders/{id}/deliver [student]", st, hd, j, b)
            P.rec("STS-002", st == 403, "POST /orders/{id}/deliver [student]", f"status {st}")
            st, hd, j, b = P.call("GET", f"/orders/{oid}", use_cookie=False); P.common("GET /orders/{id} (no session)", st, hd, j, b); P.rec("STS-002", st == 401, "GET /orders/{id} (no session)", f"status {st}")
        st, hd, j, b = P.call("GET", f"/orders/{uuid.uuid4()}"); P.common("GET /orders/{random}", st, hd, j, b); P.rec("STS-002", st == 404, "GET /orders/{random}", f"status {st}")
        st, hd, j, b = P.call("GET", "/orders?page_size=5"); P.common("GET /orders [with data]", st, hd, j, b); P.walk(j, "GET /orders [with data]")
        st, hd, j, b = P.call("GET", f"/leads/{lid}"); P.common("GET /leads/{id}", st, hd, j, b); P.walk(j, "GET /leads/{id}")
        st, hd, j, b = P.call("POST", f"/leads/{lid}/contacts", raw=b'["a","b"]', headers={"Content-Type": "application/json", "Idempotency-Key": str(uuid.uuid4())}); P.common("POST /leads/{id}/contacts [array body]", st, hd, j, b)
        P.rec("RES-006", st == 400, "POST /leads/{id}/contacts [array body]", f"status {st}")
        st, hd, j, b = P.call("PATCH", f"/leads/{lid}", raw=b'["a"]', headers={"Content-Type": "application/json", "If-Match": '"1"'}); P.common("PATCH /leads/{id} [array body]", st, hd, j, b)
        P.rec("RES-006", st == 400, "PATCH /leads/{id} [array body]", f"status {st}")
    if plid:
        st, hd, j, b = P.call("GET", f"/plans/{plid}"); P.common("GET /plans/{id}", st, hd, j, b); P.walk(j, "GET /plans/{id}")
    st, hd, j, b = P.call("GET", "/leads/summary?from=2026-01-01"); P.common("GET /leads/summary?from", st, hd, j, b)
    st, hd, j, b = P.call("GET", "/public/feedback/" + uuid.uuid4().hex, use_cookie=False); P.common("GET /public/feedback/{token} [random]", st, hd, j, b)
    P.rec("STS-002", st == 404, "GET /public/feedback/{token} [random]", f"status {st}")
    st, hd, j, b = P.call("POST", "/public/feedback/" + uuid.uuid4().hex, raw=b'["a","b","c"]', headers={"Content-Type": "application/json"}, use_cookie=False, origin=ORIGIN); P.common("POST /public/feedback/{token} [array body]", st, hd, j, b)
    P.rec("RES-006", st == 400 if st != 404 else True, "POST /public/feedback/{token} [array body]", f"status {st}" + (" (404 first: token unknown)" if st == 404 else ""))
    st, hd, j, b = P.call("GET", "/orders/summary?from=bad"); P.common("GET /orders/summary?from=bad", st, hd, j, b)
    st, hd, j, b = P.call("POST", "/auth/change-password", raw=b'["a","b"]', headers={"Content-Type": "application/json"}); P.common("POST /auth/change-password [array body]", st, hd, j, b)
    P.rec("RES-006", st == 400, "POST /auth/change-password [array body]", f"status {st}")


P.save(args.out)
print(P.summary())
print(f"\nwrote {args.out}: {len(P.log)} requests, {len(P.results)} checks")
