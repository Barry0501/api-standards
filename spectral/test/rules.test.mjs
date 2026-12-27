// Tests the ruleset without installing Spectral: runs each function directly on the $ref-resolved spec.
// Run: node --test spectral/test/
import { test } from "node:test";
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import path from "node:path";
import { RULE_FUNCTIONS, makeRuleFunctions } from "../rules.mjs";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..");
const load = (file, raw = false) =>
  JSON.parse(execFileSync("python3", ["-I", path.join(root, "scripts/resolve_spec.py"), ...(raw ? ["--raw"] : []), path.join(root, file)], { encoding: "utf8" }));

function lint(file) {
  const resolved = load(file);
  const raw = load(file, true);
  const results = [];
  for (const { id, severity, fn, resolved: useResolved, options } of RULE_FUNCTIONS) {
    for (const r of fn(useResolved ? resolved : raw, options) ?? []) results.push({ id, severity, ...r });
  }
  return results;
}

test("compliant sample specs: no Group 1 errors or Group 2 warnings", () => {
  for (const file of ["examples/orders.openapi.yaml", "examples/auth.openapi.yaml"]) {
    assert.deepEqual(lint(file).filter((r) => r.severity !== "info"), [], file);
  }
});

test("compliant sample spec: Group 3 info results (if any) are listed", () => {
  const infos = lint("examples/orders.openapi.yaml").filter((r) => r.severity === "info");
  for (const i of infos) console.log(`  info ${i.id}: ${i.message} @ ${i.path.join(" > ")}`);
});

const EXPECTED_IN_BAD = [
  "gen-002", "url-001", "url-002", "url-003", "url-004", "url-005", "url-006", "url-007",
  "mth-001", "mth-002", "mth-003", "mth-005", "mth-006", "sts-001", "sts-002",
  "res-001", "res-002", "res-004",
  "dat-001", "dat-002", "dat-003", "dat-005", "dat-006", "dat-007", "dat-008",
  "err-001", "err-002", "col-001", "col-002", "col-003", "col-004",
  "hdr-001", "hdr-002", "hdr-003", "hdr-004", "hdr-005", "hdr-008", "rel-006",
];

test("violating spec: every rule catches its planted violation", () => {
  const ids = new Set(lint("examples/bad.openapi.yaml").map((r) => r.id));
  const missing = EXPECTED_IN_BAD.filter((id) => !ids.has(id));
  assert.deepEqual(missing, [], `Rules that did not catch their violation: ${missing.join(", ")}`);
});

test("every result has a valid message and path", () => {
  for (const r of lint("examples/bad.openapi.yaml")) {
    assert.equal(typeof r.message, "string");
    assert.ok(Array.isArray(r.path) && r.path.length > 0, `${r.id} is missing path`);
  }
});

test("project config: plural_allowlist is the only list of non-plural names for URL-003 (no shared defaults)", () => {
  const doc = {
    openapi: "3.1.0",
    paths: {
      "/v1/personnel": { get: { responses: {} } },
      "/v1/staff": { get: { responses: {} } },
      "/v1/me": { get: { responses: {} } },
    },
  };
  const url003 = (config) => {
    const rule = makeRuleFunctions(config).find((r) => r.id === "url-003");
    return rule.fn(doc, rule.options).map((r) => r.message);
  };
  const flagged = (msgs, seg) => msgs.some((m) => m.includes(`"${seg}"`));
  const bare = url003({});
  for (const seg of ["personnel", "staff", "me"]) assert.ok(flagged(bare, seg), `without config, '${seg}' must be flagged`);
  const withConfig = url003({ plural_allowlist: ["personnel", "me"] });
  assert.ok(!flagged(withConfig, "personnel"), "a declared word must be accepted");
  assert.ok(!flagged(withConfig, "me"), "a declared singleton must be accepted");
  assert.ok(flagged(withConfig, "staff"), "an undeclared word must still be flagged");
});

test("COL-004: a cursor list is checked by COL-004 only, a page list by COL-001/COL-002 only", () => {
  const list = (params, pagination) => ({
    openapi: "3.1.0",
    paths: { "/v1/notifications": { get: {
      parameters: params.map((name) => ({ name, in: "query", schema: name === "page_size" ? { type: "integer", maximum: 50, default: 10 } : { type: "string" } })),
      responses: { "200": { description: "OK", content: { "application/json": { schema: {
        type: "object", required: ["data", "pagination"],
        properties: { data: { type: "array", items: { type: "object" } }, pagination },
      } } } } },
    } } },
  });
  const run = (doc) => makeRuleFunctions().flatMap((r) => (r.fn(doc, r.options) ?? []).map(() => r.id))
    .filter((id) => ["col-001", "col-002", "col-004"].includes(id));
  const cursorPg = {
    type: "object", required: ["page_size", "next_cursor", "has_more"],
    properties: { page_size: { type: "integer" }, next_cursor: { type: ["string", "null"] }, has_more: { type: "boolean" } },
  };
  assert.deepEqual(run(list(["cursor", "page_size"], cursorPg)), [], "a correct cursor list passes");
  assert.deepEqual(run(list(["cursor"], cursorPg)), ["col-004"], "missing page_size is COL-004, not COL-001");
  const nonNull = { ...cursorPg, properties: { ...cursorPg.properties, next_cursor: { type: "string" } } };
  assert.deepEqual(run(list(["cursor", "page_size"], nonNull)), ["col-004"]);
  const pagePg = { type: "object", required: ["page", "page_size"], properties: {} };
  assert.deepEqual(run(list(["page", "page_size"], pagePg)), ["col-002"], "a page list never gets COL-004");
});

test("HDR-003: the session cookie under the configured name, or a bearer token; no other scheme", () => {
  const cookie = (name) => ({ type: "apiKey", in: "cookie", name });
  const doc = (scheme, extra = {}) => ({
    openapi: "3.1.0",
    components: { securitySchemes: { S: scheme } },
    security: [{ S: [] }],
    paths: { "/sessions": { post: { responses: { "204": { headers: { "Set-Cookie": {} } } } } } },
    ...extra,
  });
  const run = (d, id, config) => {
    const rule = makeRuleFunctions(config).find((r) => r.id === id);
    return rule.fn(d, rule.options).map((r) => r.message);
  };
  assert.deepEqual(run(doc(cookie("__Host-session")), "hdr-003"), []);
  assert.deepEqual(run(doc(cookie("__Host-session")), "hdr-008"), [], "Set-Cookie is a standard header");
  const named = { session_cookie_name: "duantet_session" };
  assert.deepEqual(run(doc(cookie("__Host-duantet_session")), "hdr-003", named), []);
  assert.ok(run(doc(cookie("__Host-session")), "hdr-003", named).length, "wrong cookie name");
  assert.ok(run(doc(cookie("session")), "hdr-003").length, "missing __Host- prefix");
  const bearer = { type: "http", scheme: "bearer", bearerFormat: "JWT" };
  assert.deepEqual(run(doc(bearer), "hdr-003"), [], "a bearer token alone (an API with no browser client)");
  assert.deepEqual(run(doc({ type: "http", scheme: "Bearer" }), "hdr-003"), [], "the scheme name is case-insensitive");
  assert.equal(run(doc({ type: "http", scheme: "basic" }), "hdr-003").length, 2, "basic: no accepted scheme, and an unknown one");
  assert.ok(run(doc({ type: "oauth2", flows: {} }), "hdr-003").length, "oauth2");
  const both = (security) => {
    const d = doc(cookie("__Host-session"), security ? { security } : {});
    d.components.securitySchemes.B = bearer;
    return d;
  };
  assert.deepEqual(run(both([{ S: [] }, { B: [] }]), "hdr-003"), [], "either channel");
  assert.deepEqual(run(both(), "hdr-003"), [], "both declared, cookie by default");
  assert.equal(run(both([{ S: [], B: [] }]), "hdr-003").length, 1, "one requirement asking for both at once");
  assert.equal(run(both([{ S: [] }, {}]), "hdr-003").length, 1, "optional authentication next to a scheme");
  const extraScheme = doc(cookie("__Host-session"));
  extraScheme.components.securitySchemes.Key = { type: "apiKey", in: "header", name: "X-Api-Key" };
  assert.equal(run(extraScheme, "hdr-003").length, 1, "a second scheme that is neither");
  extraScheme.security = [{ Key: [] }];
  assert.equal(run(extraScheme, "hdr-003").length, 2, "a requirement naming the unknown scheme");
  assert.ok(run(doc(cookie("__Host-session"), { security: [{}] }), "hdr-003").length, "optional authentication");
  const op = (post) => doc(cookie("__Host-session"), { paths: { "/sessions": { post } } });
  assert.deepEqual(run(op({ security: [], "x-public": true, responses: {} }), "hdr-003"), [], "public endpoint");
  assert.equal(run(op({ security: [], responses: {} }), "hdr-003").length, 1);
  assert.equal(run(op({ "x-public": true, responses: {} }), "hdr-003").length, 1, "x-public that inherits the session");
  assert.equal(run(op({ security: [{ S: [] }], "x-public": true, responses: {} }), "hdr-003").length, 1, "x-public that needs a session");
  for (const [place, name] of [["header", "Authorization"], ["query", "session_token"], ["query", "__Host-session"]]) {
    assert.equal(run(op({ parameters: [{ name, in: place }], responses: {} }), "hdr-003").length, 1, `${place} ${name}`);
  }
  const body = { type: "object", properties: { data: { type: "object", properties: { access_token: { type: "string" } } } } };
  const returnsToken = { responses: { "200": { content: { "application/json": { schema: body } } } } };
  assert.equal(run(op(returnsToken), "hdr-003").length, 1, "token in a response body");
  const withBearer = (item) => {
    const d = both([{ S: [] }, { B: [] }]);
    d.paths = { "/tokens": item };
    return d;
  };
  const issuer = { ...returnsToken, "x-token-issuer": true, security: [], "x-public": true };
  const returns = (prop, extra = {}) => ({
    ...extra,
    responses: { "200": { content: { "application/json": { schema: { type: "object", properties: { data: { type: "object", properties: { [prop]: { type: "string" } } } } } } } } },
  });
  for (const prop of ["token", "accessToken", "bearer_token", "auth_token", "id_token", "RefreshToken"]) {
    assert.equal(run(op(returns(prop)), "hdr-003").length, 1, `${prop} in a response body`);
    assert.equal(run(op({ parameters: [{ name: prop, in: "query" }], responses: {} }), "hdr-003").length, 1, `${prop} in the query`);
  }
  for (const prop of ["link_token", "token_id", "token_count", "page_token"]) {
    assert.deepEqual(run(op(returns(prop)), "hdr-003"), [], `${prop} is not a session token`);
  }
  // two fields that share one schema object, as a resolved $ref gives them, are both checked
  const shared = { type: "string" };
  const data = (properties) => ({ "200": { content: { "application/json": { schema: { type: "object", properties: { data: { type: "object", properties } } } } } } });
  assert.equal(run(op({ responses: data({ name: shared, access_token: shared }) }), "hdr-003").length, 1);
  assert.equal(run(withBearer({ post: { "x-token-issuer": true, security: [], "x-public": true, responses: data({ access_token: shared, refresh_token: shared }) } }), "hdr-003").length, 1, "refresh_token without a max age");
  // one field, one finding
  assert.equal(run(op({ responses: data({ token: { type: "array", items: { type: "string" } } }) }), "hdr-003").length, 1);
  assert.equal(run(op({ responses: data({ token: { oneOf: [{ type: "string" }, { type: "null" }] } }) }), "hdr-003").length, 1);
  assert.equal(run(op({ responses: { "200": { content: { "application/json": { schema: { allOf: [{ type: "object", properties: { jwt: shared } }] } } } } } }), "hdr-003").length, 1);
  const pub = { security: [], "x-public": true, "x-token-issuer": true };
  for (const age of [undefined, 0, -1, "30d", 1.5]) {
    assert.equal(run(withBearer({ post: returns("refresh_token", { ...pub, "x-refresh-token-max-age": age }) }), "hdr-003").length, 1, `max age ${age}`);
  }
  assert.deepEqual(run(withBearer({ post: returns("refresh_token", { ...pub, "x-refresh-token-max-age": 2592000 }) }), "hdr-003"), []);
  assert.deepEqual(run(withBearer({ post: issuer }), "hdr-003"), [], "a public token issuer returns access_token");
  assert.deepEqual(run(withBearer({ post: { ...issuer, security: [{ B: [] }], "x-public": undefined } }), "hdr-003"), [], "refresh, bearer only");
  assert.equal(run(withBearer({ post: { ...issuer, security: [{ S: [] }], "x-public": undefined } }), "hdr-003").length, 1, "an issuer that takes the cookie");
  assert.equal(run(withBearer({ post: { ...returnsToken, "x-token-issuer": true } }), "hdr-003").length, 1, "an issuer that inherits the cookie default");
  assert.equal(run(withBearer({ post: returnsToken }), "hdr-003").length, 1, "a bearer API, but the operation is not marked");
  assert.equal(run(withBearer({ get: issuer }), "hdr-003").length, 2, "an issuer must be a POST, and a GET returns no token");
  assert.equal(run(op(issuer), "hdr-003").length, 2, "x-token-issuer without a bearer scheme");
  const jwt = { type: "object", properties: { data: { type: "object", properties: { jwt: { type: "string" }, session_token: { type: "string" } } } } };
  const issuesJwt = { "x-token-issuer": true, security: [], "x-public": true, responses: { "200": { content: { "application/json": { schema: jwt } } } } };
  assert.equal(run(withBearer({ post: issuesJwt }), "hdr-003").length, 2, "an issuer returns only access_token and refresh_token");
});

test("HDR-008: allowed standard headers pass, custom headers do not", () => {
  const rule = makeRuleFunctions().find((r) => r.id === "hdr-008");
  const run = (header) => rule.fn({ openapi: "3.1.0", paths: { "/files": { get: { responses: { "200": { headers: { [header]: {} } } } } } } }, rule.options);
  for (const h of ["Content-Length", "Accept-Ranges", "Referrer-Policy", "Content-Range", "Content-Disposition", "Content-Security-Policy", "Range", "WWW-Authenticate", "Allow"]) assert.deepEqual(run(h), [], h);
  assert.equal(run("X-Custom").length, 1);
});

test("HDR-007: a deprecated operation returns Deprecation and Sunset; HDR-008 allows both", () => {
  const rule = RULE_FUNCTIONS.find((r) => r.id === "hdr-007");
  const custom = makeRuleFunctions().find((r) => r.id === "hdr-008");
  const doc = (deprecated, headers) => ({ openapi: "3.1.0", paths: { "/v1/orders": { get: { ...(deprecated ? { deprecated: true } : {}),
    responses: { "200": { headers }, "404": {} } } } } });
  const both = { Deprecation: {}, Sunset: {} };
  assert.deepEqual(rule.fn(doc(true, both)), [], "both headers on the 2xx");
  assert.deepEqual(rule.fn(doc(false, {})), [], "not deprecated: nothing asked");
  assert.deepEqual(rule.fn(doc(true, { Deprecation: {} })).map((r) => r.message), ["Response 200 of a deprecated operation should have the Sunset header"]);
  assert.equal(rule.fn(doc(true, {})).length, 2, "the 404 is not asked");
  assert.deepEqual(custom.fn(doc(true, both), custom.options), [], "HDR-008 allows Deprecation and Sunset");
});

test("URL-001: the major version is on every path or at the end of every server URL, not both and not neither", () => {
  const rule = RULE_FUNCTIONS.find((r) => r.id === "url-001");
  const run = (servers, paths) =>
    rule.fn({ openapi: "3.1.0", ...(servers ? { servers: servers.map((url) => ({ url })) } : {}), paths: Object.fromEntries(paths.map((p) => [p, {}])) });
  assert.equal(run(["https://api.example.internal/v1"], ["/orders"]).length, 0, "version on the server URL");
  assert.equal(run(["https://api.example.internal/v2/"], ["/orders"]).length, 0, "trailing slash after the server version");
  assert.equal(run(null, ["/v1/orders", "/v1/orders/{order_id}"]).length, 0, "version on every path");
  assert.equal(run(["https://api.example.internal"], ["/v1/orders"]).length, 0, "server without version, path with it");
  assert.deepEqual(run(null, ["/v1/orders", "/orders"]).map((r) => r.path[1]), ["/orders"], "one path without a version");
  assert.equal(run(["https://a/v1", "https://b"], ["/orders"]).length, 1, "every server URL must carry the version");
  assert.equal(run(["https://api.example.internal/v1"], ["/v1/orders"]).length, 1, "version in both places");
  assert.equal(run(null, ["/v0/orders"]).length, 1, "v0 is not a major version");
  assert.equal(run(null, ["/versions"]).length, 1, "a segment that only starts with v");
});

test("MTH-005: every field of a PUT body is required, readOnly fields aside", () => {
  const rule = RULE_FUNCTIONS.find((r) => r.id === "mth-005");
  const put = (schema) => ({ openapi: "3.1.0", paths: { "/v1/orders/{order_id}": { put: { requestBody: { content: { "application/json": { schema } } }, responses: {} } } } });
  const props = { note: { type: ["string", "null"] }, shipping_address_id: { type: "string" }, id: { type: "string", readOnly: true } };
  assert.deepEqual(rule.fn(put({ type: "object", required: ["note", "shipping_address_id"], properties: props })), []);
  const found = rule.fn(put({ type: "object", required: ["shipping_address_id"], properties: props }));
  assert.equal(found.length, 1);
  assert.match(found[0].message, /"note" must be required/);
  const patch = { openapi: "3.1.0", paths: { "/v1/orders/{order_id}": { patch: { requestBody: { content: { "application/json": { schema: { type: "object", properties: props } } } }, responses: {} } } } };
  assert.deepEqual(rule.fn(patch), [], "PATCH bodies are partial");
});

test("HDR-005: a versioned resource declares ETag, a required If-Match and 412 on its writes", () => {
  const rule = RULE_FUNCTIONS.find((r) => r.id === "hdr-005");
  const versioned = { content: { "application/json": { schema: { type: "object", properties: { data: { type: "object", properties: { version: { type: "integer" } } } } } } } };
  const ifMatch = (required) => ({ name: "If-Match", in: "header", required });
  const path = (write) => ({ openapi: "3.1.0", paths: { "/v1/orders/{order_id}": { get: { responses: { "200": { ...versioned, headers: { ETag: {} } } } }, ...write } } });
  const good = { parameters: [ifMatch(true)], responses: { "200": { headers: { ETag: {} } }, "412": {} } };
  assert.deepEqual(rule.fn(path({ patch: good, put: good, delete: { parameters: [ifMatch(true)], responses: { "204": {}, "412": {} } } })), []);
  const msgs = (write) => rule.fn(path(write)).map((r) => r.message);
  assert.match(msgs({ patch: { ...good, parameters: [ifMatch(false)] } })[0], /make If-Match required/);
  assert.match(msgs({ patch: { ...good, responses: { "200": { headers: { ETag: {} } } } } })[0], /412/);
  assert.match(msgs({ put: { ...good, responses: { "200": {}, "412": {} } } })[0], /new ETag/);
  assert.match(msgs({ delete: { responses: { "204": {}, "412": {} } } })[0], /accept the If-Match/);
  const unversioned = { openapi: "3.1.0", paths: { "/v1/tags/{tag_id}": { get: { responses: { "200": {} } }, patch: { responses: {} } } } };
  assert.deepEqual(rule.fn(unversioned), [], "no version, no locking required");
});

test("RES-002, COL-001: a list whose array is wrapped in an object under data is still a list", () => {
  const str = { type: "string" }, int = { type: "integer" }, bool = { type: "boolean" };
  const arr = { type: "array", items: { type: "object" } };
  const cursor = { type: ["string", "null"] };
  const q = (name) => ({ name, in: "query", schema: name === "page_size" ? { type: "integer", maximum: 50, default: 10 } : str });
  const run = (path, properties, { method = "get", params = [], code = "200" } = {}) => {
    const doc = { openapi: "3.1.0", paths: { [path]: { [method]: {
      parameters: params.map(q),
      responses: { [code]: { description: "OK", content: { "application/json": { schema: {
        type: "object", required: ["data"], properties: { data: { type: "object", properties } },
      } } } } },
    } } } };
    return makeRuleFunctions()
      .filter((r) => ["res-002", "col-001", "col-002", "col-004"].includes(r.id))
      .flatMap((r) => (r.fn(doc, r.options) ?? []).map(() => r.id));
  };
  const list = ["res-002", "col-001"];
  assert.deepEqual(run("/orders", { items: arr }), list, "data.items alone");
  assert.deepEqual(run("/orders", { results: arr }), list, "data.results alone");
  assert.deepEqual(run("/orders", { orders: arr }), list, "the array is named after the collection");
  assert.deepEqual(run("/orders/{order_id}/notes", { notes: arr }), list, "a nested collection");
  assert.deepEqual(run("/orders", { items: arr, total: int }), list, "with a count");
  assert.deepEqual(run("/feed", { entries: arr, next_cursor: cursor }), list, "a cursor field makes it a list, whatever the names");
  assert.deepEqual(run("/orders", { entries: arr, has_more: bool }), list, "has_more makes it a list");
  assert.deepEqual(run("/orders", { items: arr, next_cursor: cursor }, { params: ["cursor", "page_size"] }), ["res-002"], "right parameters, wrong envelope");
  assert.deepEqual(run("/orders", { items: arr, next_cursor: cursor }, { params: ["cursor"] }), ["res-002", "col-004"], "a cursor list without page_size");
  assert.deepEqual(run("/orders", { items: arr }, { params: ["page", "page_size"] }), ["res-002"], "page parameters, wrong envelope");
  assert.deepEqual(run("/orders/search", { items: arr }, { method: "post" }), list, "a search is a list");

  assert.deepEqual(run("/orders/{order_id}", { id: str, items: arr }), [], "an order that has items is one resource");
  assert.deepEqual(run("/orders/{order_id}", { items: arr }), [], "one resource whose only declared field is items");
  assert.deepEqual(run("/carts/{cart_id}", { items: arr, total: { type: "object" } }), [], "items and a Money total");
  assert.deepEqual(run("/orders", { items: arr, name: str }), [], "another field next to the array");
  assert.deepEqual(run("/orders", { items: arr, errors: arr }), [], "two arrays");
  assert.deepEqual(run("/me", { roles: arr }), [], "a singleton with one array field");
  assert.deepEqual(run("/settings", { locales: arr }), [], "a plural singleton with a field of another name");
  assert.deepEqual(run("/orders", { items: arr }, { method: "post", code: "201" }), [], "a write is not a list");
  assert.deepEqual(run("/orders/{order_id}/cancel", { items: arr }, { method: "post" }), [], "an action is not a list");
});

test("URL-003: a declared path prefix is not a collection name, but only as a prefix", () => {
  const url003 = (config, paths) => {
    const rule = makeRuleFunctions(config).find((r) => r.id === "url-003");
    return rule.fn({ openapi: "3.1.0", paths: Object.fromEntries(paths.map((p) => [p, { get: { responses: {} } }])) }, rule.options)
      .map((r) => `${r.message.match(/Segment "([^"]+)"/)[1]} ${r.path[1]}`);
  };
  const admin = { path_prefixes: ["admin"] };
  assert.deepEqual(url003({}, ["/admin/orders"]), ["admin /admin/orders"], "not declared: flagged");
  assert.deepEqual(url003(admin, ["/admin/orders", "/admin/orders/{order_id}", "/v1/admin/orders"]), [], "declared, in front of a collection");
  assert.deepEqual(url003(admin, ["/admin/{admin_id}"]), ["admin /admin/{admin_id}"], "followed by an id it names a collection");
  assert.deepEqual(url003(admin, ["/admin"]), ["admin /admin"], "on its own it names a resource");
  assert.deepEqual(url003(admin, ["/orders/{order_id}/admin/notes"]), ["admin /orders/{order_id}/admin/notes"], "only the first segment is a prefix");
  assert.deepEqual(url003(admin, ["/admin/order/{order_id}"]), ["admin /admin/order/{order_id}", "order /admin/order/{order_id}"], "in front of a singular name it is not a prefix");
  assert.deepEqual(url003(admin, ["/staff/orders"]), ["staff /staff/orders"], "another word is still flagged");
});

test("URL-008: a declared path prefix is not a nesting level", () => {
  const url008 = (config, path) => {
    const rule = makeRuleFunctions(config).find((r) => r.id === "url-008");
    return rule.fn({ openapi: "3.1.0", paths: { [path]: { get: { responses: {} } } } }, rule.options).length;
  };
  const path = "/admin/orders/{order_id}/notes";
  assert.equal(url008({}, path), 1);
  assert.equal(url008({ path_prefixes: ["admin"] }, path), 0);
  assert.equal(url008({ path_prefixes: ["admin"] }, "/admin/orders/{order_id}/notes/{note_id}/files"), 1);
});

test("RES-002, COL-001: which wrappers count as a list, and which objects do not", () => {
  const str = { type: "string" }, int = { type: "integer" }, obj = { type: "object" };
  const arr = { type: "array", items: obj };
  const strings = { type: "array", items: str };
  const link = { type: ["string", "null"] };
  const run = (path, properties) => {
    const doc = { openapi: "3.1.0", paths: { [path]: { get: { responses: { "200": { description: "OK", content: { "application/json": { schema: {
      type: "object", required: ["data"], properties: { data: { type: "object", properties } },
    } } } } } } } } };
    return makeRuleFunctions()
      .filter((r) => ["res-002", "col-001"].includes(r.id))
      .flatMap((r) => (r.fn(doc, r.options) ?? []).map(() => r.id));
  };
  const list = ["res-002", "col-001"];
  const lists = [
    ["/invoices", { results: arr, count: int, next: link, previous: link }],
    ["/orders", { items: arr, pagination: obj }],
    ["/orders", { items: arr, meta: obj }],
    ["/orders", { items: arr, page_info: obj }],
    ["/orders", { items: arr, next_cursor: link, prev_cursor: link }],
    ["/orders", { items: arr, next_page_token: link }],
    ["/orders", { items: arr, page: int, size: int, total: int }],
    ["/orders", { data: arr }],
    ["/orders", { list: arr }],
    ["/orders", { entries: arr, limit: int, offset: int }],
    ["/feed", { entries: arr, has_more: { type: "boolean" } }],
    ["/feed", { entries: arr, pagination: obj }],
  ];
  for (const [path, props] of lists) assert.deepEqual(run(path, props), list, `${path} ${Object.keys(props)}`);
  const notLists = [
    ["/plans/{plan_id}", { limit: int, features: strings }],
    ["/me/upload-policy", { limit: int, allowed_types: strings }],
    ["/books/{book_id}/pages/{page_id}", { page: int, blocks: arr }],
    ["/videos/{video_id}/caption", { offset: int, languages: strings }],
    ["/drafts/{draft_id}/state", { cursor: str, selections: arr }],
    ["/me/permissions", { permissions: strings }],
    ["/carts/{cart_id}", { items: arr, meta: obj }],
    ["/orders", { items: arr, total: { oneOf: [obj, { type: "null" }] } }],
    ["/orders", { items: arr, summary: obj }],
  ];
  for (const [path, props] of notLists) assert.deepEqual(run(path, props), [], `${path} ${Object.keys(props)}`);
});

test("URL-003: a path prefix is skipped only in front of a plural collection", () => {
  const url003 = (config, path, method = "post") => {
    const rule = makeRuleFunctions(config).find((r) => r.id === "url-003");
    return rule.fn({ openapi: "3.1.0", paths: { [path]: { [method]: { responses: {} } } } }, rule.options)
      .map((r) => r.message.match(/Segment "([^"]+)"/)[1]);
  };
  const admin = { path_prefixes: ["admin"] };
  assert.deepEqual(url003(admin, "/admin/order"), ["admin"], "a singular create behind the prefix must not pass");
  for (const p of ["/order/search", "/order/export", "/order/cancel"]) {
    assert.deepEqual(url003({ path_prefixes: ["order"] }, p), ["order"], p);
  }
  assert.deepEqual(url003(admin, "/admin/orders"), []);
  assert.deepEqual(url003({ ...admin, plural_allowlist: ["personnel"] }, "/admin/personnel", "get"), [], "a declared uncountable collection counts as plural");
});

test("DAT-005: a money field may be null, and only that way", () => {
  const fn = RULE_FUNCTIONS.find((r) => r.id === "dat-005").fn;
  const money = { type: "object", properties: { amount: { type: "integer" }, currency: { type: "string" } } };
  const count = (price) => fn({ components: { schemas: { A: { type: "object", properties: { price } } } } }).length;
  assert.equal(count({ anyOf: [money, { type: "null" }] }), 0);
  assert.equal(count({ oneOf: [money, { type: "null" }] }), 1);
  assert.equal(count({ anyOf: [money, { type: "number" }] }), 1);
  assert.equal(count({ anyOf: [{ type: "number" }, { type: "null" }] }), 1);
});

// one rule over one schema, as a component: the messages
function onSchema(id, properties) {
  const rule = RULE_FUNCTIONS.find((r) => r.id === id);
  return rule.fn({ openapi: "3.1.0", components: { schemas: { A: { type: "object", properties } } } }, rule.options).map((r) => r.message);
}

test("DAT-002: a field named *_at is a timestamp in UTC", () => {
  const stamp = { type: "string", format: "date-time", pattern: "Z$" };
  const bad = {
    integer: { type: "integer" }, "plain string": { type: "string" }, date: { type: "string", format: "date" },
    "nullable string": { type: ["string", "null"] }, untyped: {}, "array of integers": { type: "array", items: { type: "integer" } },
    "string or number": { anyOf: [stamp, { type: "number" }] }, "no Z$": { type: "string", format: "date-time" },
  };
  for (const [label, schema] of Object.entries(bad)) assert.equal(onSchema("dat-002", { created_at: schema }).length, 1, label);
  const good = {
    timestamp: stamp, "nullable timestamp": { ...stamp, type: ["string", "null"] }, "anyOf null": { anyOf: [stamp, { type: "null" }] },
    "allOf timestamp": { allOf: [stamp] }, "array of timestamps": { type: "array", items: stamp }, flag: { type: "boolean" },
  };
  for (const [label, schema] of Object.entries(good)) assert.deepEqual(onSchema("dat-002", { created_at: schema }), [], label);
  assert.deepEqual(onSchema("dat-002", { format: { type: "string" }, seat: { type: "integer" } }), [], "other names");
});

test("DAT-007: the enum of a query parameter is checked, sort aside", () => {
  const rule = RULE_FUNCTIONS.find((r) => r.id === "dat-007");
  const run = (parameters, shared = []) => rule.fn({ openapi: "3.1.0", paths: { "/v1/orders": { parameters: shared, get: { parameters, responses: {} } } } });
  const q = (name, schema, place = "query") => ({ name, in: place, schema });
  const lower = { type: "string", enum: ["pending", "paid"] };
  assert.deepEqual(run([q("status", lower)]).map((r) => r.path.join("/")), ["paths//v1/orders/get/parameters/0/schema/enum"]);
  assert.equal(run([q("status", { type: "array", items: lower })]).length, 1, "several values");
  assert.equal(run([q("priority", { type: "integer", enum: [1, 2] })]).length, 1, "numbers");
  assert.equal(run([], [q("status", lower)]).length, 1, "a parameter of the path item");
  assert.deepEqual(run([q("status", { type: "string", enum: ["PENDING", "PAID"] })]), []);
  assert.deepEqual(run([q("sort", { type: "string", enum: ["created_at", "-created_at"] })]), [], "sort names fields");
  assert.deepEqual(run([q("Accept-Language", { type: "string", enum: ["vi"] }, "header")]), [], "not a filter");
});

test("URL-003, MTH-003: an the segment right after the version is no action", () => {
  const run = (id, paths, config) => {
    const rule = makeRuleFunctions(config).find((r) => r.id === id);
    const doc = { openapi: "3.1.0", paths: Object.fromEntries(paths.map((p) => [p, { post: { responses: { "200": {} } } }])) };
    return rule.fn(doc, rule.options).map((r) => r.path[1]);
  };
  for (const id of ["url-003", "mth-003"]) {
    assert.deepEqual(run(id, ["/v1/order"]), ["/v1/order"], `${id}: the version is no resource, so this creates one`);
    const actions = ["/v1/orders/{order_id}/cancel", "/v1/orders/search", "/v1/orders/export"];
    assert.deepEqual(run(id, actions), [], `${id}: actions on an item and on a collection`);
  }
  assert.deepEqual(run("url-003", ["/v1/me/logout"], { plural_allowlist: ["me"] }), [], "an action on a declared name");
});

test("MTH-003, URL-008: a name in plural_allowlist is a resource, not an action", () => {
  const run = (id, path, config) => {
    const rule = makeRuleFunctions(config).find((r) => r.id === id);
    return rule.fn({ openapi: "3.1.0", paths: { [path]: { post: { responses: { "200": {} } } } } }, rule.options).length;
  };
  const config = { plural_allowlist: ["feedback"] };
  assert.equal(run("mth-003", "/v1/orders/{order_id}/feedback", config), 1, "POST creates feedback: 201");
  assert.equal(run("mth-003", "/v1/orders/{order_id}/feedback", {}), 0, "not declared: an action");
  assert.equal(run("url-008", "/v1/orders/{order_id}/items/{item_id}/feedback", config), 1, "a third level");
  assert.equal(run("url-008", "/v1/orders/{order_id}/items/{item_id}/approve", config), 0, "an action is no level");
});

test("URL-004: a CRUD verb is a whole segment", () => {
  const rule = RULE_FUNCTIONS.find((r) => r.id === "url-004");
  const run = (path) => rule.fn({ openapi: "3.1.0", paths: { [path]: {} } }).length;
  for (const p of ["/v1/add", "/v1/orders/update", "/v1/orders/{order_id}/delete", "/v1/list"]) assert.equal(run(p), 1, p);
  for (const p of ["/v1/add-ons", "/v1/update-logs", "/v1/addresses", "/v1/editors"]) assert.equal(run(p), 0, p);
});

test("DAT-003, DAT-005: a boolean is no date, and a money word is a whole word", () => {
  assert.equal(onSchema("dat-003", { ship_date: { type: "string" } }).length, 1);
  assert.equal(onSchema("dat-003", { ship_date: { type: "integer" } }).length, 1);
  for (const type of ["boolean", ["boolean", "null"]]) assert.deepEqual(onSchema("dat-003", { is_up_to_date: { type } }), [], String(type));
  for (const name of ["fee", "total_fee", "unit_price", "total", "grand_total", "base_salary", "cost"]) {
    assert.equal(onSchema("dat-005", { [name]: { type: "integer" } }).length, 1, name);
  }
  for (const name of ["coffee", "toffee", "subtotal", "committee_balances"]) {
    assert.deepEqual(onSchema("dat-005", { [name]: { type: "string" } }), [], name);
  }
});

// ---------- every finding a rule can give beyond its first ----------
// The tests above and the canary only ask that each rule code fires at least once, so a lost branch of a code went
// unnoticed: one violating and one valid case for each, with the exact path and message.
const findingsOf = (id, doc) => {
  const rule = makeRuleFunctions().find((r) => r.id === id);
  return rule.fn({ openapi: "3.1.0", ...doc }, rule.options).map((r) => [r.path.join("/"), r.message]);
};

const json = (schema) => ({ content: { "application/json": { schema } } });
const obj = (properties, required = Object.keys(properties)) => ({ type: "object", required, properties });
const str = { type: "string" };
const q = (name, schema = str) => ({ name, in: "query", schema });
const paths = (path, item) => ({ paths: { [path]: item } });
const get = (op, path = "/v1/orders") => paths(path, { get: { responses: {}, ...op } });
const response = (code, r, extra = {}) => get({ responses: { [code]: r }, ...extra });
const component = (properties) => ({ components: { schemas: { A: obj(properties) } } });

const PAGE_SIZE = { type: "integer", maximum: 50, default: 10 };
const list = (params, pagination = obj({ page_size: str, next_cursor: { type: ["string", "null"] }, has_more: str })) =>
  get({ parameters: params, responses: { "200": json(obj({ data: { type: "array", items: { type: "object" } }, pagination })) } });
const paged = (size) => list([q("page"), q("page_size", size)], obj({ page: str }));

const LIST_200 = "paths//v1/orders/get/responses/200";
const SCHEMA_200 = `${LIST_200}/content/application/json/schema`;
const PARAM = "paths//v1/orders/get/parameters";

const money = (amount) => component({ paid: obj({ amount: { type: amount }, currency: str }) });
const bearer = { components: { securitySchemes: { B: { type: "http", scheme: "bearer" } } } };
const secured = (security, extra = {}) => ({ ...bearer, security: [{ B: [] }], ...get({ security }), ...extra });
const versioned = (headers) => paths("/v1/orders/{order_id}", { get: { responses: { "200": { headers, ...json(obj({ data: obj({ version: str }) })) } } } });
const body = (media) => paths("/v1/orders", { post: { requestBody: { content: { [media]: {} } }, responses: {} } });

// [label, rule, violating document, its path, its message, valid document]
const CASES = [
  ["a top level array", "res-001",
    response("400", json({ type: "array" })), "paths//v1/orders/get/responses/400/content/application/json/schema",
    "Response 400 must not return an array at the top level", response("400", json(obj({ error: str })))],
  ["a key next to data", "res-001",
    response("200", json(obj({ data: str, extra: str }))), `${SCHEMA_200}/properties/extra`,
    "Key \"extra\" is not allowed at the top level of a response", response("200", json(obj({ data: str, meta: str })))],
  ["a date without _date", "dat-004",
    component({ birthday: { type: "string", format: "date" } }), "components/schemas/A/properties/birthday",
    "Date \"birthday\" should have the suffix _date", component({ birth_date: { type: "string", format: "date" } })],
  ["money of the wrong types", "dat-005",
    money("number"), "components/schemas/A/properties/paid",
    "Money must have an integer amount and a string currency", money("integer")],
  ["a numeric ID parameter", "dat-006",
    get({ parameters: [q("owner_id", { type: "integer" })] }), `${PARAM}/0/schema`,
    "ID parameter \"owner_id\" must be a string", get({ parameters: [q("owner_id")] })],
  ["a nullable list", "dat-008",
    response("200", json(obj({ data: { type: ["array", "null"] } }))), `${SCHEMA_200}/properties/data`,
    "List \"data\" must not be null; use []", response("200", json(obj({ data: { type: "array" } })))],
  ["page_size without maximum", "col-001",
    paged({ type: "integer", default: 10 }), `${PARAM}/1/schema`,
    "page_size must declare a maximum of no more than 50", paged(PAGE_SIZE)],
  ["page_size above 50", "col-001",
    paged({ ...PAGE_SIZE, maximum: 100 }), `${PARAM}/1/schema`,
    "page_size must declare a maximum of no more than 50", paged({ ...PAGE_SIZE, maximum: 20 })],
  ["page_size without default", "col-001",
    paged({ type: "integer", maximum: 50 }), `${PARAM}/1/schema`, "page_size must have default: 10", paged(PAGE_SIZE)],
  ["page on a cursor list", "col-004",
    list([q("cursor"), q("page_size", PAGE_SIZE), q("page")]), `${PARAM}/2/name`,
    "A cursor-paginated list must not also take page", list([q("cursor"), q("page_size", PAGE_SIZE)])],
  ["cursor pagination without has_more", "col-004",
    list([q("cursor"), q("page_size", PAGE_SIZE)], obj({ page_size: str, next_cursor: { type: ["string", "null"] } })), LIST_200,
    "Cursor pagination must include page_size, next_cursor, has_more (missing: has_more); use $ref CursorPagination",
    list([q("cursor"), q("page_size", PAGE_SIZE)])],
  ["sort without a whitelist", "col-003",
    get({ parameters: [q("sort")] }), `${PARAM}/0/schema`, "The sort parameter must declare a whitelist via pattern or enum",
    get({ parameters: [q("sort", { type: "string", pattern: "^-?name$" })] })],
  ["a sort pattern that allows +", "col-003",
    get({ parameters: [q("sort", { type: "string", pattern: "^[+-]?name$" })] }), `${PARAM}/0/schema/pattern`,
    "The sort parameter must not allow \"+\"", get({ parameters: [q("sort", { type: "string", pattern: "^-?name$" })] })],
  ["a sort enum with +", "col-003",
    get({ parameters: [q("sort", { type: "string", enum: ["+name"] })] }), `${PARAM}/0/schema`,
    "The sort parameter must not allow \"+\"", get({ parameters: [q("sort", { type: "string", enum: ["-name"] })] })],
  ["a form request body", "hdr-002",
    body("application/x-www-form-urlencoded"), "paths//v1/orders/post/requestBody/content/application/x-www-form-urlencoded",
    "Request bodies must use application/json (or multipart/form-data for file uploads), not \"application/x-www-form-urlencoded\"",
    body("multipart/form-data")],
  ["no default security", "hdr-003",
    { ...bearer, paths: {} }, "security", "A default security requirement must be declared for the whole API",
    { ...bearer, security: [{ B: [] }], paths: {} }],
  ["an operation that asks for an unknown scheme", "hdr-003",
    secured([{ Other: [] }]), "paths//v1/orders/get/security",
    "Each security requirement must name exactly one scheme, the session cookie or the bearer token; list both to accept either",
    secured([{ B: [] }])],
  ["a versioned GET without ETag", "hdr-005",
    versioned({}), "paths//v1/orders/{order_id}/get/responses/200", "Resources with a version must return the ETag header on GET",
    versioned({ ETag: {} })],
  ["201 without Location", "hdr-007",
    response("201", {}), "paths//v1/orders/get/responses/201", "Response 201 should have the Location header",
    response("201", { headers: { Location: {} } })],
  ["429 without Retry-After", "hdr-007",
    response("429", {}), "paths//v1/orders/get/responses/429", "Response 429 should have the Retry-After header",
    response("429", { headers: { "Retry-After": {} } })],
  ["503 without Retry-After", "hdr-007",
    response("503", {}), "paths//v1/orders/get/responses/503", "Response 503 should have the Retry-After header",
    response("503", { headers: { "Retry-After": {} } })],
  ["a custom request header", "hdr-008",
    get({ parameters: [{ name: "X-Tenant", in: "header", schema: str }] }), `${PARAM}/0/name`,
    "Header \"X-Tenant\" is not part of the conventions", get({ parameters: [{ name: "If-Match", in: "header", schema: str }] })],
];

for (const [label, id, bad, path, message, good] of CASES) {
  test(`${id.toUpperCase()}: ${label}`, () => {
    assert.deepEqual(findingsOf(id, bad), [[path, message]]);
    assert.deepEqual(findingsOf(id, good), []);
  });
}
