// Custom check functions for the Spectral ruleset of API Conventions v1.0.
// Each function receives the whole OpenAPI document (given: "$") and returns a list of
// { message, path }, where path is absolute from the document root.
// No external dependencies, so it runs both inside Spectral and in tests.

const HTTP_METHODS = ["get", "post", "put", "patch", "delete", "head", "options", "trace"];
const ALLOWED_METHODS = ["get", "post", "put", "patch", "delete"];
const ALLOWED_STATUS = ["200", "201", "202", "204", "400", "401", "403", "404", "409", "412", "413", "422", "429", "500", "503"];
const ALLOWED_TOP_LEVEL = ["data", "pagination", "error", "meta"];
const ALLOWED_HEADERS = [
  "x-request-id", "content-type", "cookie", "set-cookie", "origin", "idempotency-key", "etag", "if-match",
  "cache-control", "location", "retry-after", "deprecation", "sunset", "accept-language",
  // standard HTTP headers allowed by HDR-008
  "content-length", "accept-ranges", "referrer-policy",
  "content-range", "content-disposition", "content-security-policy", "range", "www-authenticate", "allow",
];
// HDR-003: a project sets its own name via session_cookie_name in api-standards config.
export const DEFAULT_SESSION_COOKIE_NAME = "session";
const TOKEN_QUERY_NAMES = ["access_token", "refresh_token", "session_token", "token", "jwt", "api_key", "apikey"];
// Compared without case and underscores, so accessToken is caught like access_token.
const TOKEN_RESPONSE_FIELDS = ["accesstoken", "refreshtoken", "sessiontoken", "bearertoken", "authtoken", "idtoken", "token", "jwt"];
const isTokenField = (name) => TOKEN_RESPONSE_FIELDS.includes(String(name).replaceAll("_", "").toLowerCase());
// HDR-003: the only token fields the body of an operation marked x-token-issuer may carry.
const ISSUED_TOKEN_FIELDS = ["access_token", "refresh_token"];
const CRUD_VERBS = ["get", "list", "create", "add", "update", "edit", "delete", "remove"];
const SNAKE_CASE = /^[a-z][a-z0-9_]*$/;
const UPPER_SNAKE = /^[A-Z][A-Z0-9_]*$/;
const MONEY_NAME = /(^|_)(amount|price|fee|cost|balance|salary|total)$/;
const JOB_STATUSES = ["PENDING", "RUNNING", "SUCCEEDED", "FAILED"];
const RESERVED_SCHEMAS = ["Id", "Timestamp", "Date", "Money", "Pagination", "CursorPagination", "ErrorDetail", "ErrorBody", "Error", "Job", "JobResponse"];

// ---------- utilities ----------

const isObj = (v) => v !== null && typeof v === "object" && !Array.isArray(v);
const res = (message, path) => ({ message, path });
const isParamSeg = (s) => /^\{.*\}$/.test(s);
const segmentsOf = (key) => key.split("/").filter(Boolean);
const isVersionSeg = (s) => /^v[0-9]+$/.test(s);

function* operations(doc) {
  for (const [key, item] of Object.entries(doc?.paths ?? {})) {
    if (!isObj(item)) continue;
    for (const method of HTTP_METHODS) {
      if (isObj(item[method])) yield { key, item, method, op: item[method], path: ["paths", key, method] };
    }
  }
}

function* responses(doc) {
  for (const o of operations(doc)) {
    for (const [code, r] of Object.entries(o.op.responses ?? {})) {
      if (isObj(r)) yield { ...o, code, response: r, rpath: [...o.path, "responses", code] };
    }
  }
}

function jsonMedia(content) {
  if (!isObj(content)) return null;
  const key = Object.keys(content).find((k) => k.split(";")[0].trim() === "application/json");
  return key ? { key, media: content[key] } : null;
}

function typesOf(schema) {
  if (!isObj(schema)) return [];
  if (Array.isArray(schema.type)) return schema.type;
  return schema.type ? [schema.type] : [];
}

// Merge allOf into one effective schema (enough for shape checks).
function eff(schema, depth = 0) {
  if (!isObj(schema) || depth > 10) return schema;
  if (!Array.isArray(schema.allOf)) return schema;
  const out = { ...schema, properties: { ...(schema.properties ?? {}) }, required: [...(schema.required ?? [])] };
  delete out.allOf;
  for (const part of schema.allOf) {
    const p = eff(part, depth + 1);
    if (!isObj(p)) continue;
    for (const [k, v] of Object.entries(p)) {
      if (k === "properties") Object.assign(out.properties, v);
      else if (k === "required") out.required.push(...v);
      else if (!(k in out)) out[k] = v;
    }
  }
  if (Object.keys(out.properties).length === 0) delete out.properties;
  if (out.required.length === 0) delete out.required;
  return out;
}

// Walk every subschema. visit(schema, path, propName, parentSchema)
// Each schema once: one that several properties share through a $ref is visited under the first name only. A check of
// property names reads schema.properties of the parent instead.
function walk(schema, path, visit, seen = new WeakSet(), propName = null, parent = null) {
  if (!isObj(schema) || seen.has(schema)) return;
  seen.add(schema);
  visit(schema, path, propName, parent);
  const e = eff(schema);
  for (const [name, sub] of Object.entries(e.properties ?? {})) {
    const p = schema.properties && name in schema.properties ? [...path, "properties", name] : path;
    walk(sub, p, visit, seen, name, e);
  }
  if (isObj(schema.items)) walk(schema.items, [...path, "items"], visit, seen, propName, schema);
  for (const comb of ["allOf", "oneOf", "anyOf"]) {
    (schema[comb] ?? []).forEach((s, i) => walk(s, [...path, comb, i], visit, seen, propName, parent));
  }
  if (isObj(schema.additionalProperties)) walk(schema.additionalProperties, [...path, "additionalProperties"], visit, seen, null, schema);
}

function responseSchemas(doc) {
  const out = [];
  for (const r of responses(doc)) {
    const m = jsonMedia(r.response.content);
    if (m && isObj(m.media.schema)) out.push({ ...r, schema: m.media.schema, spath: [...r.rpath, "content", m.key, "schema"] });
  }
  return out;
}

function requestSchemas(doc) {
  const out = [];
  for (const o of operations(doc)) {
    const m = jsonMedia(o.op.requestBody?.content);
    if (m && isObj(m.media.schema)) out.push({ ...o, schema: m.media.schema, spath: [...o.path, "requestBody", "content", m.key, "schema"] });
  }
  return out;
}

function allSchemaRoots(doc) {
  const roots = [...responseSchemas(doc), ...requestSchemas(doc)].map((r) => ({ schema: r.schema, path: r.spath }));
  for (const [name, s] of Object.entries(doc?.components?.schemas ?? {})) roots.push({ schema: s, path: ["components", "schemas", name] });
  return roots;
}

function paramsOf(o) {
  const list = [];
  (o.item.parameters ?? []).forEach((p, i) => isObj(p) && list.push({ p, path: ["paths", o.key, "parameters", i] }));
  (o.op.parameters ?? []).forEach((p, i) => isObj(p) && list.push({ p, path: [...o.path, "parameters", i] }));
  return list;
}

function is2xx(code) { return /^2\d\d$/.test(code); }

// Classify the last segment: it is an action (not a resource) when the path has only POST and the segment is
// `search`, or is not plural and follows something it acts on. Right after the version (/v1/order) it acts on nothing:
// it names what is created.
function isActionPath(key, item, allowlist) {
  const segs = segmentsOf(key);
  if (segs.length < 2) return false;
  const last = segs[segs.length - 1];
  if (isParamSeg(last)) return false;
  const methods = HTTP_METHODS.filter((m) => isObj(item?.[m]));
  const onlyPost = methods.length > 0 && methods.every((m) => m === "post");
  if (!onlyPost) return false;
  if (last === "search") return true;
  if (isVersionSeg(segs[segs.length - 2])) return false;
  return !looksPlural(last, allowlist);
}

// allowlist: the project's plural_allowlist. There is no shared list: every resource name that does not end in "s"
// (`me`, `settings`) is declared by the project in api-standards config.
function looksPlural(seg, allowlist = []) {
  const lastWord = seg.split("-").pop();
  return lastWord.endsWith("s") || allowlist.includes(seg) || allowlist.includes(lastWord);
}

// A list whose array is wrapped in an object under `data` ({ data: { items, next_cursor } }) is a list too: without
// this, wrapping the array would take an endpoint out of RES-002 and COL-001. Returns the name of the array field, or
// null when `data` is not such a wrapper. RES-002 cannot be waived, so this stays narrow: one array, and nothing next
// to it but pagination fields. A field that only a paginated result has makes it a list on any path. Anything that a
// single resource can have too (`limit`, `page`, `meta`, the name `items`) counts only on a collection path.
const CONTINUES_FIELDS = ["next_cursor", "prev_cursor", "next_page_token", "has_more", "has_next", "has_prev", "total_pages", "total_items", "total_count"];
const WEAK_PAGING_FIELDS = ["cursor", "page", "page_size", "per_page", "size", "limit", "offset", "next", "previous"];
const COUNT_FIELDS = ["total", "count"];
const PAGING_OBJECTS = ["pagination", "meta", "page_info"];
const WRAPPER_NAMES = ["items", "results", "rows", "records", "list", "data"];
const SCALAR_TYPES = ["string", "integer", "number", "boolean", "null"];
function wrappedListField(key, data) {
  const props = Object.entries(data?.properties ?? {}).map(([name, s]) => [name, eff(s)]);
  const arrays = props.filter(([, s]) => typesOf(s).includes("array"));
  if (arrays.length !== 1) return null;
  const rest = props.filter(([, s]) => !typesOf(s).includes("array"));
  const isScalar = (s) => typesOf(s).length > 0 && typesOf(s).every((t) => SCALAR_TYPES.includes(t));
  const fits = ([name, s]) => (PAGING_OBJECTS.includes(name)
    ? typesOf(s).includes("object") || isObj(s?.properties)
    : [...CONTINUES_FIELDS, ...WEAK_PAGING_FIELDS, ...COUNT_FIELDS].includes(name) && isScalar(s));
  if (!rest.every(fits)) return null;
  const [name, array] = arrays[0];
  if (rest.some(([n]) => CONTINUES_FIELDS.includes(n) || n === "pagination")) return name;
  const segs = segmentsOf(key).filter((s) => !isVersionSeg(s));
  if (segs.at(-1) === "search") segs.pop();
  const last = segs.at(-1);
  if (!last || isParamSeg(last) || !last.split("-").at(-1).endsWith("s")) return null;
  const item = eff(array.items);
  const ofObjects = typesOf(item).includes("object") || isObj(item?.properties);
  const paged = rest.some(([n]) => WEAK_PAGING_FIELDS.includes(n) || PAGING_OBJECTS.includes(n));
  const named = WRAPPER_NAMES.includes(name) || name === last.replaceAll("-", "_") || name === last.split("-").at(-1);
  return (paged && (named || ofObjects)) || (named && ofObjects) ? name : null;
}

// Only a read can be a list: GET, or POST on a `search` path.
const isListMethod = (o) => o.method === "get" || (o.method === "post" && segmentsOf(o.key).at(-1) === "search");

// Index of the segment that is a declared path prefix (`admin` in /admin/orders), or -1. A prefix is the first segment
// after the version and stands in front of a plural collection. Anywhere else (on its own, before an id, before a
// singular name or an action such as /order/search) the same word names a resource and is checked like any other.
function prefixIndex(segs, prefixes, allowlist) {
  const i = segs.findIndex((s) => !isVersionSeg(s));
  const next = segs[i + 1];
  return i >= 0 && prefixes.includes(segs[i]) && next !== undefined && !isParamSeg(next) && looksPlural(next, allowlist) ? i : -1;
}

function dataSchemaOf(schema) {
  const e = eff(schema);
  return isObj(e?.properties?.data) ? eff(e.properties.data) : null;
}

// ---------- GEN ----------

export function gen002SharedSchemas(doc, opts) {
  opts = opts ?? {};
  const reserved = opts.reserved ?? RESERVED_SCHEMAS;
  const out = [];
  for (const [name, s] of Object.entries(doc?.components?.schemas ?? {})) {
    if (reserved.includes(name) && !(isObj(s) && typeof s.$ref === "string" && Object.keys(s).length === 1)) {
      out.push(res(`Schema "${name}" must reference the shared schema via $ref, not redefine it`, ["components", "schemas", name]));
    }
  }
  return out;
}

// ---------- URL ----------

// URL-001: the major version is the first segment of the URL, either at the end of every top-level server URL
// (`https://api.example.internal/v1`) or at the start of every path (`/v1/orders`), never in both places.
const MAJOR_VERSION = /^v[1-9][0-9]*$/;
export function url001VersionPrefix(doc) {
  const servers = (doc?.servers ?? []).map((s) => String(s?.url ?? ""));
  const serverVersion = servers.length > 0 && servers.every((u) => MAJOR_VERSION.test(u.replace(/\/+$/, "").split("/").pop()));
  const out = [];
  for (const key of Object.keys(doc?.paths ?? {})) {
    const pathVersion = MAJOR_VERSION.test(segmentsOf(key)[0] ?? "");
    if (serverVersion && pathVersion) {
      out.push(res(`Path "${key}" repeats the version that the server URL already ends in; keep it in one place`, ["paths", key]));
    } else if (!serverVersion && !pathVersion) {
      out.push(res(`Path "${key}" has no major version prefix: start it with /v1, or end every server URL in /v1`, ["paths", key]));
    }
  }
  return out;
}

const URL_002 = /^(\/([a-z0-9]+(-[a-z0-9]+)*|\{[a-z][a-z0-9_]*\}))+$/;
export function url002KebabCase(doc) {
  return Object.keys(doc?.paths ?? {})
    .filter((k) => !URL_002.test(k))
    .map((k) => res(`Path "${k}" must be lowercase and hyphen-separated, with parameters as {snake_case}`, ["paths", k]));
}

export function url003PluralResources(doc, opts) {
  opts = opts ?? {};
  const allow = opts.allowlist ?? [];
  const out = [];
  for (const [key, item] of Object.entries(doc?.paths ?? {})) {
    const segs = segmentsOf(key);
    const action = isActionPath(key, item, allow);
    const prefix = prefixIndex(segs, opts.prefixes ?? [], allow);
    segs.forEach((s, i) => {
      if (isVersionSeg(s) || isParamSeg(s) || i === prefix) return;
      if (action && i === segs.length - 1) return;
      if (CRUD_VERBS.includes(s)) return; // URL-004 reports this separately
      if (!looksPlural(s, allow)) out.push(res(`Segment "${s}" in "${key}" must be a plural noun (approximate check: the segment must end in \"s\" or be in the allowlist; the real rule is in api-standards/docs/rules.md#url-003)`, ["paths", key]));
    });
  }
  return out;
}

export function url004NoCrudVerbs(doc) {
  const out = [];
  for (const key of Object.keys(doc?.paths ?? {})) {
    for (const s of segmentsOf(key)) {
      if (CRUD_VERBS.includes(s)) out.push(res(`Segment "${s}" in "${key}" is a CRUD verb; use the HTTP method instead`, ["paths", key]));
    }
  }
  return out;
}

export function url005ParamSnakeCase(doc) {
  const out = [];
  const seen = new Set();
  for (const o of operations(doc)) {
    for (const { p, path } of paramsOf(o)) {
      const id = path.join("/");
      if (seen.has(id)) continue;
      seen.add(id);
      if ((p.in === "path" || p.in === "query") && !SNAKE_CASE.test(p.name ?? "")) {
        out.push(res(`The ${p.in} parameter "${p.name}" must be snake_case`, [...path, "name"]));
      }
    }
  }
  return out;
}

export function url006NoTrailingSlash(doc) {
  return Object.keys(doc?.paths ?? {})
    .filter((k) => /\/$/.test(k) || /\.[a-zA-Z0-9]+$/.test(k))
    .map((k) => res(`Path "${k}" must not end with "/" or a format extension`, ["paths", k]));
}

export function url007ActionPost(doc, opts) {
  opts = opts ?? {};
  const allow = opts.allowlist ?? [];
  const out = [];
  for (const [key, item] of Object.entries(doc?.paths ?? {})) {
    const segs = segmentsOf(key);
    if (segs.length < 3) continue;
    const last = segs[segs.length - 1];
    const prev = segs[segs.length - 2];
    if (isParamSeg(last) || !isParamSeg(prev) || looksPlural(last, allow)) continue;
    for (const m of HTTP_METHODS) {
      if (isObj(item[m]) && m !== "post") {
        out.push(res(`"${key}" is a business action; it should use POST only, not ${m.toUpperCase()}`, ["paths", key, m]));
      }
    }
  }
  return out;
}

export function url008MaxDepth(doc, opts) {
  opts = opts ?? {};
  const max = opts.max ?? 2;
  const allow = opts.allowlist ?? [];
  const out = [];
  for (const [key, item] of Object.entries(doc?.paths ?? {})) {
    const segs = segmentsOf(key);
    let resources = segs.filter((s) => !isVersionSeg(s) && !isParamSeg(s)).length;
    if (isActionPath(key, item, allow)) resources -= 1;
    if (prefixIndex(segs, opts.prefixes ?? [], opts.pluralWords ?? []) >= 0) resources -= 1;
    if (resources > max) out.push(res(`"${key}" nests ${resources} resource levels; should be at most ${max}`, ["paths", key]));
  }
  return out;
}

// ---------- MTH ----------

export function mth001AllowedMethods(doc) {
  const out = [];
  for (const [key, item] of Object.entries(doc?.paths ?? {})) {
    for (const m of HTTP_METHODS) {
      if (isObj(item?.[m]) && !ALLOWED_METHODS.includes(m)) out.push(res(`Method ${m.toUpperCase()} must not be declared in the spec`, ["paths", key, m]));
    }
  }
  return out;
}

export function mth002GetNoBody(doc) {
  const out = [];
  for (const o of operations(doc)) {
    if (o.method === "get" && o.op.requestBody !== undefined) out.push(res("GET must not have a request body", [...o.path, "requestBody"]));
  }
  return out;
}

export function mth003PostCreate201(doc, opts) {
  opts = opts ?? {};
  const allow = opts.allowlist ?? [];
  const out = [];
  for (const o of operations(doc)) {
    if (o.method !== "post") continue;
    const segs = segmentsOf(o.key);
    const last = segs[segs.length - 1];
    if (!last || isParamSeg(last) || last === "search" || isActionPath(o.key, o.item, allow)) continue;
    const codes = Object.keys(o.op.responses ?? {});
    if (codes.includes("202")) continue;
    if (!codes.includes("201")) out.push(res(`POST that creates a resource on "${o.key}" must return 201`, [...o.path, "responses"]));
  }
  return out;
}

export function mth005PutFullReplacement(doc) {
  const out = [];
  for (const o of operations(doc)) {
    if (o.method !== "put") continue;
    const m = jsonMedia(o.op.requestBody?.content);
    const s = eff(m?.media?.schema);
    if (!isObj(s?.properties)) continue;
    const required = s.required ?? [];
    for (const [name, prop] of Object.entries(s.properties)) {
      if (isObj(prop) && prop.readOnly) continue;
      if (!required.includes(name)) {
        out.push(res(`PUT replaces the whole resource: body field "${name}" must be required (type it nullable to send an empty value)`, [...o.path, "requestBody", "content", m.key, "schema"]));
      }
    }
  }
  return out;
}

export function mth006Delete204(doc) {
  const out = [];
  for (const o of operations(doc)) {
    if (o.method !== "delete") continue;
    const codes = Object.keys(o.op.responses ?? {});
    const other2xx = codes.filter((c) => is2xx(c) && c !== "204");
    if (!codes.includes("204") || other2xx.length) out.push(res("A successful DELETE must return 204 and no other 2xx code", [...o.path, "responses"]));
  }
  return out;
}

// ---------- STS ----------

export function sts001No2xxError(doc) {
  const out = [];
  for (const r of responseSchemas(doc)) {
    if (!is2xx(r.code)) continue;
    const props = eff(r.schema)?.properties ?? {};
    for (const flag of ["error", "success", "ok", "is_error"]) {
      if (flag in props) out.push(res(`Response ${r.code} must not contain the error flag "${flag}"`, [...r.spath, "properties", flag]));
    }
  }
  return out;
}

export function sts002AllowedCodes(doc, opts) {
  opts = opts ?? {};
  const allowed = opts.allowed ?? ALLOWED_STATUS;
  const out = [];
  for (const r of responses(doc)) {
    if (!allowed.includes(r.code)) out.push(res(`Status code ${r.code} is not in the allowed list`, r.rpath));
  }
  return out;
}

// ---------- RES ----------

export function res001DataEnvelope(doc, opts) {
  const out = [];
  const unwrapped = [];
  for (const r of responses(doc)) {
    if (!is2xx(r.code) || r.code === "204") continue;
    const m = jsonMedia(r.response.content);
    const e = eff(m?.media?.schema);
    if (!isObj(e) || !isObj(e.properties?.data) || !(e.required ?? []).includes("data")) {
      out.push(res(`Response ${r.code} must wrap its payload in the required key "data"`, r.rpath));
      unwrapped.push(r.rpath.join("/"));
    }
  }
  // Keys next to `data`. A response that is not wrapped at all is reported once above, not once per field.
  for (const f of topLevelKeyFindings(doc, opts)) {
    if (!unwrapped.some((p) => f.path.join("/").startsWith(p + "/"))) out.push(f);
  }
  return out;
}

export function res002ListPagination(doc) {
  const out = [];
  for (const r of responseSchemas(doc)) {
    if (!is2xx(r.code)) continue;
    const e = eff(r.schema);
    const data = e?.properties?.data && eff(e.properties.data);
    const wrapped = data && r.code === "200" && isListMethod(r) ? wrappedListField(r.key, data) : null;
    if (wrapped) {
      out.push(res(`List response ${r.code} must return the array itself as "data", with "pagination" next to it; here the array is data.${wrapped}`, r.spath));
      continue;
    }
    if (!data || !typesOf(data).includes("array")) continue;
    if (!isObj(e.properties.pagination) || !(e.required ?? []).includes("pagination")) {
      out.push(res(`List response ${r.code} must have the required key "pagination"`, r.spath));
    }
  }
  return out;
}

function topLevelKeyFindings(doc, opts) {
  opts = opts ?? {};
  const allowed = opts.allowed ?? ALLOWED_TOP_LEVEL;
  const out = [];
  for (const r of responseSchemas(doc)) {
    const e = eff(r.schema);
    if (typesOf(e).includes("array")) {
      out.push(res(`Response ${r.code} must not return an array at the top level`, r.spath));
      continue;
    }
    for (const k of Object.keys(e?.properties ?? {})) {
      if (!allowed.includes(k)) out.push(res(`Key "${k}" is not allowed at the top level of a response`, [...r.spath, "properties", k]));
    }
  }
  return out;
}

export function res004RequestNoEnvelope(doc) {
  return requestSchemas(doc)
    .filter((r) => isObj(eff(r.schema)?.properties?.data))
    .map((r) => res("Request body must not be wrapped in \"data\"", [...r.spath, "properties", "data"]));
}

export function res005WriteReturnsResource(doc) {
  const out = [];
  for (const o of operations(doc)) {
    if (!["post", "put", "patch"].includes(o.method)) continue;
    for (const [code, r] of Object.entries(o.op.responses ?? {})) {
      if (!["200", "201"].includes(code) || !isObj(r)) continue;
      const data = dataSchemaOf(jsonMedia(r.content)?.media?.schema);
      if (!data || Object.keys(data.properties ?? {}).length < 2) {
        out.push(res("After a write, the full object in its new state should be returned", [...o.path, "responses", code]));
      }
    }
  }
  return out;
}

// ---------- DAT ----------

export function dat001SnakeCaseProperties(doc) {
  const out = [];
  const seen = new WeakSet();
  for (const root of allSchemaRoots(doc)) {
    walk(root.schema, root.path, (s, path) => {
      for (const name of Object.keys(s.properties ?? {})) {
        if (!SNAKE_CASE.test(name)) out.push(res(`Field "${name}" must be snake_case`, [...path, "properties", name]));
      }
    }, seen);
  }
  return out;
}

// A field that holds points in time: a date-time string, one of those or null, or an array of them. A boolean named
// *_at (is_open_at) says something about a time and holds none.
function holdsTimestamps(e) {
  const options = e?.anyOf ?? e?.oneOf;
  if (Array.isArray(options)) {
    const values = options.filter((o) => !(isObj(o) && o.type === "null"));
    return values.length > 0 && values.every((o) => holdsTimestamps(eff(o)));
  }
  const types = typesOf(e).filter((t) => t !== "null");
  if (types.length !== 1) return false;
  if (types[0] === "array") return holdsTimestamps(eff(e.items));
  return types[0] === "boolean" || (types[0] === "string" && e.format === "date-time");
}

export function dat002Timestamp(doc) {
  const out = [];
  const seen = new WeakSet();
  for (const root of allSchemaRoots(doc)) {
    walk(root.schema, root.path, (s, path, name) => {
      if (s.format === "date-time" && s.pattern !== "Z$") {
        out.push(res(`Timestamp${name ? ` "${name}"` : ""} must use the Timestamp schema (RFC 3339 UTC, ending in Z)`, path));
      }
    }, seen);
  }
  // By name, as DAT-003 does for *_date: an integer or a plain string named created_at is a timestamp written wrong.
  forEachProperty(doc, allSchemaRoots(doc), (name, e, path) => {
    if (/_at$/.test(name) && !holdsTimestamps(e)) {
      out.push(res(`Field "${name}" is a point in time, so it must use the Timestamp schema (a string with format date-time, RFC 3339 UTC, ending in Z)`, path));
    }
  });
  return dedupe(out);
}

// Checks based on field names walk at the parent object level, so that shared schemas
// (e.g. Timestamp) are checked under every field name that points to them.
function forEachProperty(doc, roots, fn) {
  const seen = new WeakSet();
  for (const root of roots) {
    walk(root.schema, root.path, (s, path) => {
      const e = eff(s);
      for (const [name, sub] of Object.entries(e?.properties ?? {})) {
        const ppath = s.properties && name in s.properties ? [...path, "properties", name] : path;
        fn(name, eff(sub), ppath, e);
      }
    }, seen);
  }
}

export function dat003DateFields(doc) {
  const out = [];
  forEachProperty(doc, allSchemaRoots(doc), (name, e, path) => {
    if (!/_date$/.test(name)) return;
    if (typesOf(e).includes("boolean") && typesOf(e).every((t) => t === "boolean" || t === "null")) return; // is_up_to_date
    if (!(typesOf(e).includes("string") && e.format === "date")) {
      out.push(res(`Field "${name}" is a date, so it must be a string with format date (YYYY-MM-DD)`, path));
    }
  });
  return dedupe(out);
}

export function dat004TimeFieldNaming(doc) {
  const out = [];
  forEachProperty(doc, allSchemaRoots(doc), (name, e, path) => {
    if (e?.format === "date-time" && !/_at$/.test(name)) out.push(res(`Timestamp "${name}" should have the suffix _at`, path));
    if (e?.format === "date" && !/_date$/.test(name)) out.push(res(`Date "${name}" should have the suffix _date`, path));
  });
  return dedupe(out);
}

function isMoneyShape(e) {
  const p = e?.properties ?? {};
  return isObj(p.amount) && isObj(p.currency)
    && typesOf(eff(p.amount)).includes("integer")
    && typesOf(eff(p.currency)).includes("string");
}

// A money field that may be null: anyOf of one money shape and { type: "null" }, nothing else (DAT-008).
function isNullableMoney(e) {
  const options = e?.anyOf;
  if (!Array.isArray(options) || options.length !== 2) return false;
  const isNull = (o) => isObj(o) && o.type === "null" && Object.keys(o).length === 1;
  return options.some(isNull) && options.some((o) => !isNull(o) && isMoneyShape(eff(o)));
}

export function dat005Money(doc) {
  const out = [];
  const roots = allSchemaRoots(doc);
  const seen = new WeakSet();
  for (const root of roots) {
    walk(root.schema, root.path, (s, path) => {
      const e = eff(s);
      if (isObj(e?.properties?.amount) && isObj(e?.properties?.currency) && !isMoneyShape(e)) {
        out.push(res("Money must have an integer amount and a string currency", path));
      }
    }, seen);
  }
  forEachProperty(doc, roots, (name, e, path, parent) => {
    if (name === "amount" && isObj(parent?.properties?.currency)) return; // field inside Money
    if (MONEY_NAME.test(name) && !isMoneyShape(e) && !isNullableMoney(e)) {
      out.push(res(`Money field "${name}" must use the Money schema { amount: integer, currency }`, path));
    }
  });
  return dedupe(out);
}

export function dat006IdString(doc) {
  const out = [];
  forEachProperty(doc, allSchemaRoots(doc), (name, e, path) => {
    if (!/(^id|_id)$/.test(name)) return;
    const t = typesOf(e);
    if (!t.includes("string") || t.some((x) => !["string", "null"].includes(x))) out.push(res(`ID "${name}" must be a string`, path));
  });
  for (const o of operations(doc)) {
    for (const { p, path } of paramsOf(o)) {
      if (/(^id|_id)$/.test(p.name ?? "") && isObj(p.schema) && !typesOf(eff(p.schema)).includes("string")) {
        out.push(res(`ID parameter "${p.name}" must be a string`, [...path, "schema"]));
      }
    }
  }
  return dedupe(out);
}

export function dat007EnumUpperSnake(doc) {
  const out = [];
  const seen = new WeakSet();
  const check = (s, path) => {
    if (!Array.isArray(s.enum)) return;
    const bad = s.enum.filter((v) => v !== null && !(typeof v === "string" && UPPER_SNAKE.test(v)));
    if (bad.length) out.push(res(`Enum values must be UPPER_SNAKE_CASE strings: ${bad.join(", ")}`, [...path, "enum"]));
  };
  for (const root of allSchemaRoots(doc)) walk(root.schema, root.path, check, seen);
  // A filter is a query parameter. The values of sort are field names, not enum values.
  for (const o of operations(doc)) {
    for (const { p, path } of paramsOf(o)) {
      if (p.in === "query" && p.name !== "sort") walk(p.schema, [...path, "schema"], check, seen);
    }
  }
  return out;
}

export function dat008AllFieldsPresent(doc) {
  const out = [];
  const seen = new WeakSet();
  for (const r of responseSchemas(doc)) {
    walk(r.schema, r.spath, (s, path) => {
      const e = eff(s);
      const props = Object.keys(e?.properties ?? {});
      const req = e?.required ?? [];
      for (const p of props) {
        // A list response without `pagination` is reported once, by RES-002.
        const topLevel = path.join("/") === r.spath.join("/");
        if (!req.includes(p) && !(topLevel && p === "pagination")) out.push(res(`Field "${p}" must always be present in the response (list it in required; use null when empty)`, [...path, "properties", p]));
        const ps = eff(e.properties[p]);
        const t = typesOf(ps);
        if (t.includes("array") && t.includes("null")) out.push(res(`List "${p}" must not be null; use []`, [...path, "properties", p]));
      }
    }, seen);
  }
  return dedupe(out);
}

// ---------- ERR ----------

export function err001ErrorFormat(doc) {
  const out = [];
  for (const r of responses(doc)) {
    if (!/^[45]\d\d$/.test(r.code)) continue;
    const m = jsonMedia(r.response.content);
    const body = eff(eff(m?.media?.schema)?.properties?.error);
    const req = body?.required ?? [];
    const ok = ["code", "message", "details", "trace_id"].every((k) => req.includes(k) && isObj(body?.properties?.[k]));
    if (!ok) out.push(res(`Response ${r.code} must follow the error format { error: { code, message, details, trace_id } }`, r.rpath));
  }
  return out;
}

export function err002ErrorCodePattern(doc) {
  const out = [];
  for (const r of responses(doc)) {
    const codes = r.response["x-error-codes"];
    if (!Array.isArray(codes)) continue;
    codes.forEach((c, i) => {
      if (typeof c !== "string" || !UPPER_SNAKE.test(c)) out.push(res(`Error code "${c}" must be UPPER_SNAKE_CASE`, [...r.rpath, "x-error-codes", i]));
    });
  }
  return out;
}

// ---------- COL ----------

function listOperations(doc) {
  const out = [];
  for (const o of operations(doc)) {
    if (!isListMethod(o)) continue;
    const ok = o.op.responses?.["200"];
    const e = eff(jsonMedia(ok?.content)?.media?.schema);
    const data = e?.properties?.data && eff(e.properties.data);
    if (data && (typesOf(data).includes("array") || wrappedListField(o.key, data))) out.push({ ...o, listSchema: e, listPath: [...o.path, "responses", "200"] });
  }
  return out;
}

function queryParams(o) {
  return Object.fromEntries(paramsOf(o).filter(({ p }) => p.in === "query").map(({ p, path }) => [p.name, { p, path }]));
}

// A list uses a cursor (COL-004) when it has a "cursor" query parameter or its pagination carries cursor fields.
// Such lists are checked by COL-004 only; COL-001 and COL-002 check page-based lists, so each problem has one rule.
const CURSOR_FIELDS = ["next_cursor", "has_more", "cursor"];
function usesCursor(o) {
  if (queryParams(o).cursor) return true;
  const pg = eff(o.listSchema.properties?.pagination);
  return isObj(pg) && CURSOR_FIELDS.some((k) => k in (pg.properties ?? {}) || (pg.required ?? []).includes(k));
}

export function col001Pagination(doc, opts) {
  opts = opts ?? {};
  const max = opts.max ?? 50;
  const out = [];
  for (const o of listOperations(doc)) {
    const names = queryParams(o);
    const cursor = usesCursor(o);
    if (!cursor && !(names.page && names.page_size)) {
      out.push(res("List endpoints must have the parameters page + page_size (or cursor + page_size, COL-004)", o.path));
      continue;
    }
    if (!names.page_size) continue; // a cursor list without page_size is reported by COL-004
    const ps = eff(names.page_size.p.schema);
    if (typeof ps?.maximum !== "number" || ps.maximum > max) {
      out.push(res(`page_size must declare a maximum of no more than ${max}`, [...names.page_size.path, "schema"]));
    }
  }
  return [...out, ...pageSizeDefaultFindings(doc, opts)];
}

export function col002PaginationShape(doc) {
  const PAGE = ["page", "page_size", "total_items", "total_pages"];
  const out = [];
  for (const o of listOperations(doc)) {
    if (usesCursor(o)) continue; // COL-004
    const pg = eff(o.listSchema.properties?.pagination);
    if (!isObj(pg)) continue; // RES-002 reports missing pagination
    const req = pg.required ?? [];
    if (!PAGE.every((k) => req.includes(k))) out.push(res(`pagination must include ${PAGE.join(", ")}`, o.listPath));
  }
  return out;
}

export function col004CursorPagination(doc) {
  const CURSOR = ["page_size", "next_cursor", "has_more"];
  const out = [];
  for (const o of listOperations(doc)) {
    if (!usesCursor(o)) continue;
    const names = queryParams(o);
    const missing = ["cursor", "page_size"].filter((n) => !names[n]);
    if (missing.length) out.push(res(`A cursor-paginated list must have the query parameters cursor + page_size (missing: ${missing.join(", ")})`, o.path));
    if (names.page) out.push(res("A cursor-paginated list must not also take page", [...names.page.path, "name"]));
    const pg = eff(o.listSchema.properties?.pagination);
    if (!isObj(pg)) continue; // RES-002 reports missing pagination
    const req = pg.required ?? [];
    const absent = CURSOR.filter((k) => !req.includes(k));
    if (absent.length) out.push(res(`Cursor pagination must include ${CURSOR.join(", ")} (missing: ${absent.join(", ")}); use $ref CursorPagination`, o.listPath));
    const next = pg.properties?.next_cursor && eff(pg.properties.next_cursor);
    if (isObj(next) && !typesOf(next).includes("null")) out.push(res("next_cursor must allow null (null at the end of the list)", o.listPath));
  }
  return out;
}

export function col003Sort(doc) {
  const out = [];
  const seen = new Set();
  for (const o of operations(doc)) {
    for (const { p, path } of paramsOf(o)) {
      const id = path.join("/");
      if (seen.has(id) || p.in !== "query") continue;
      seen.add(id);
      if (["sort_by", "order_by", "order", "sort_order", "direction", "sort_direction"].includes(p.name)) {
        out.push(res(`Use the "sort" parameter with "-" for descending order, not "${p.name}"`, [...path, "name"]));
        continue;
      }
      if (p.name !== "sort") continue;
      const s = eff(p.schema) ?? {};
      const enumVals = s.enum ?? s.items?.enum;
      if (!s.pattern && !enumVals) {
        out.push(res("The sort parameter must declare a whitelist via pattern or enum", [...path, "schema"]));
        continue;
      }
      if (s.pattern && (/\\\+/.test(s.pattern) || /\[[^\]]*\+[^\]]*\]/.test(s.pattern))) {
        out.push(res("The sort parameter must not allow \"+\"", [...path, "schema", "pattern"]));
      }
      if (enumVals?.some((v) => String(v).startsWith("+"))) {
        out.push(res("The sort parameter must not allow \"+\"", [...path, "schema"]));
      }
    }
  }
  return out;
}

export function col005FilterNaming(doc) {
  const out = [];
  const seen = new Set();
  for (const o of operations(doc)) {
    for (const { p, path } of paramsOf(o)) {
      const id = path.join("/");
      if (seen.has(id) || p.in !== "query") continue;
      seen.add(id);
      const n = p.name ?? "";
      if (["filter", "filters", "from", "to", "start", "end", "start_date", "end_date"].includes(n) || /_(start|end|min|max|gte|lte|gt|lt)$/.test(n)) {
        out.push(res(`Filter parameter "${n}" should match the field name; ranges use the suffixes _from / _to`, [...path, "name"]));
      }
    }
  }
  return out;
}

function pageSizeDefaultFindings(doc, opts) {
  opts = opts ?? {};
  const def = opts.default ?? 10;
  const out = [];
  for (const o of listOperations(doc)) {
    const ps = paramsOf(o).find(({ p }) => p.in === "query" && p.name === "page_size");
    if (ps && eff(ps.p.schema)?.default !== def) out.push(res(`page_size must have default: ${def}`, [...ps.path, "schema"]));
  }
  return out;
}

// ---------- HDR ----------

function headerNames(obj) {
  return Object.keys(obj ?? {}).map((h) => h.toLowerCase());
}

export function hdr001RequestId(doc) {
  const out = [];
  for (const r of responses(doc)) {
    if (!headerNames(r.response.headers).includes("x-request-id")) out.push(res(`Response ${r.code} must declare the X-Request-Id header`, r.rpath));
  }
  return out;
}

export function hdr002ContentType(doc) {
  const out = [];
  for (const r of responses(doc)) {
    for (const media of Object.keys(r.response.content ?? {})) {
      if (media.split(";")[0].trim() !== "application/json") out.push(res(`Responses must use application/json only, not "${media}"`, [...r.rpath, "content", media]));
    }
  }
  for (const o of operations(doc)) {
    for (const media of Object.keys(o.op.requestBody?.content ?? {})) {
      const base = media.split(";")[0].trim();
      if (base !== "application/json" && base !== "multipart/form-data") {
        out.push(res(`Request bodies must use application/json (or multipart/form-data for file uploads), not "${media}"`, [...o.path, "requestBody", "content", media]));
      }
    }
  }
  return out;
}

export function hdr003SessionCookie(doc, opts) {
  const name = opts?.cookieName ?? DEFAULT_SESSION_COOKIE_NAME;
  const expected = `__Host-${name}`;
  const out = [];
  const schemes = Object.entries(doc?.components?.securitySchemes ?? {});
  const isSession = (s) => s?.type === "apiKey" && s.in === "cookie" && s.name === expected;
  const isBearer = (s) => s?.type === "http" && String(s.scheme).toLowerCase() === "bearer";
  const authKeys = schemes.filter(([, s]) => isSession(s) || isBearer(s)).map(([key]) => key);
  const sessionKeys = schemes.filter(([, s]) => isSession(s)).map(([key]) => key);
  const hasBearer = schemes.some(([, s]) => isBearer(s));
  if (!authKeys.length) {
    out.push(res(`There must be a securityScheme for the session cookie (type: apiKey, in: cookie, name: ${expected}) or, for clients that are not browsers, a bearer token (type: http, scheme: bearer)`, ["components", "securitySchemes"]));
  }
  for (const [key, s] of schemes) {
    if (!isSession(s) && !isBearer(s)) out.push(res(`securityScheme "${key}" is neither the session cookie "${expected}" nor a bearer token (type: http, scheme: bearer)`, ["components", "securitySchemes", key]));
  }
  // one requirement = one channel: {} is optional authentication, two schemes in one requirement asks for both at once
  const oneChannel = (requirement) => {
    const keys = Object.keys(requirement ?? {});
    return keys.length === 1 && authKeys.includes(keys[0]);
  };
  const REQUIREMENT = "must name exactly one scheme, the session cookie or the bearer token; list both to accept either";
  if (!Array.isArray(doc?.security) || doc.security.length === 0) out.push(res("A default security requirement must be declared for the whole API", ["security"]));
  else if (authKeys.length && !doc.security.every(oneChannel)) out.push(res(`Each default security requirement ${REQUIREMENT}`, ["security"]));
  for (const o of operations(doc)) {
    const security = o.op.security;
    if (Array.isArray(security) && o.op["x-public"] !== true) {
      if (security.length === 0) out.push(res("Endpoints without authentication must be explicitly marked x-public: true", [...o.path, "security"]));
      else if (authKeys.length && !security.every(oneChannel)) out.push(res(`Each security requirement ${REQUIREMENT}`, [...o.path, "security"]));
    }
    if (o.op["x-public"] === true && !(Array.isArray(security) && security.length === 0)) {
      out.push(res("x-public: true goes with security: [] on the same operation; without it the operation still requires a session", [...o.path, "x-public"]));
    }
    if (o.op["x-token-issuer"] === true) {
      if (!hasBearer) out.push(res("x-token-issuer needs a bearer securityScheme (type: http, scheme: bearer): without one the API issues no token", [...o.path, "x-token-issuer"]));
      if (o.method !== "post") out.push(res("An operation that issues a token (x-token-issuer) must be a POST", [...o.path, "x-token-issuer"]));
      const effective = Array.isArray(security) ? security : (Array.isArray(doc?.security) ? doc.security : []);
      if (effective.some((requirement) => sessionKeys.some((key) => key in (requirement ?? {})))) {
        out.push(res("An operation that issues a token (x-token-issuer) must not accept the session cookie: a browser client never gets a bearer token. Give it security: [] with x-public: true, or the bearer scheme", [...o.path, "x-token-issuer"]));
      }
    }
    for (const { p, path } of paramsOf(o)) {
      if (p.in === "query" && (isTokenField(p.name) || [...TOKEN_QUERY_NAMES, name, expected].includes(p.name))) {
        out.push(res(`The session or a token must not be passed in the query ("${p.name}")`, [...path, "name"]));
      }
      if (p.in === "header" && String(p.name).toLowerCase() === "authorization") {
        out.push(res("Authorization must not be declared as a header parameter: the session is a cookie, and a bearer token is declared as a securityScheme", [...path, "name"]));
      }
    }
  }
  for (const r of responseSchemas(doc)) {
    const issuer = hasBearer && r.op["x-token-issuer"] === true && r.method === "post";
    walk(r.schema, r.spath, (schema, path) => {
      for (const prop of Object.keys(schema.properties ?? {})) {
        if (!isTokenField(prop)) continue;
        if (issuer && prop === "refresh_token" && !(Number.isInteger(r.op["x-refresh-token-max-age"]) && r.op["x-refresh-token-max-age"] > 0)) {
          out.push(res("An operation that returns refresh_token must declare its total lifetime in seconds, counted from the login: x-refresh-token-max-age: <positive integer>", ["paths", r.key, r.method]));
        }
        if (issuer && ISSUED_TOKEN_FIELDS.includes(prop)) continue;
        out.push(res(`A response body must not carry a session or token ("${prop}"); only a POST marked x-token-issuer: true returns ${ISSUED_TOKEN_FIELDS.join(" or ")}`, [...path, "properties", prop]));
      }
    });
  }
  return dedupe(out);
}

export function hdr004IdempotencyKey(doc) {
  const out = [];
  for (const o of operations(doc)) {
    if (o.op["x-critical-write"] !== true) continue;
    const has = paramsOf(o).some(({ p }) => p.in === "header" && String(p.name).toLowerCase() === "idempotency-key");
    if (!has) out.push(res("Critical writes (x-critical-write) must accept the Idempotency-Key header", o.path));
  }
  return out;
}

export function hdr005EtagIfMatch(doc) {
  const out = [];
  for (const [key, item] of Object.entries(doc?.paths ?? {})) {
    const get200 = item?.get?.responses?.["200"];
    const data = dataSchemaOf(jsonMedia(get200?.content)?.media?.schema);
    if (!data || !isObj(data.properties?.version)) continue;
    if (!headerNames(get200.headers).includes("etag")) out.push(res("Resources with a version must return the ETag header on GET", ["paths", key, "get", "responses", "200"]));
    for (const m of ["patch", "put", "delete"]) {
      if (!isObj(item[m])) continue;
      const where = ["paths", key, m];
      const ifMatch = paramsOf({ key, item, op: item[m], path: where }).find(({ p }) => p.in === "header" && String(p.name).toLowerCase() === "if-match");
      if (!ifMatch) out.push(res(`${m.toUpperCase()} on a resource with a version must accept the If-Match header`, where));
      else if (ifMatch.p.required !== true) out.push(res(`${m.toUpperCase()} on a resource with a version must make If-Match required`, ifMatch.path));
      if (!isObj(item[m].responses?.["412"])) out.push(res(`${m.toUpperCase()} on a resource with a version must declare the 412 response (VERSION_CONFLICT)`, [...where, "responses"]));
      const ok200 = item[m].responses?.["200"];
      if (m !== "delete" && isObj(ok200) && !headerNames(ok200.headers).includes("etag")) {
        out.push(res(`${m.toUpperCase()} on a resource with a version must return the new ETag header`, [...where, "responses", "200"]));
      }
    }
  }
  return out;
}

export function hdr007LocationRetryAfter(doc) {
  const out = [];
  for (const r of responses(doc)) {
    const h = headerNames(r.response.headers);
    if (r.code === "201" && !h.includes("location")) out.push(res("Response 201 should have the Location header", r.rpath));
    if ((r.code === "429" || r.code === "503") && !h.includes("retry-after")) out.push(res(`Response ${r.code} should have the Retry-After header`, r.rpath));
    if (r.op.deprecated === true && /^2\d\d$/.test(r.code)) {
      for (const [name, key] of [["Deprecation", "deprecation"], ["Sunset", "sunset"]]) {
        if (!h.includes(key)) out.push(res(`Response ${r.code} of a deprecated operation should have the ${name} header`, r.rpath));
      }
    }
  }
  return out;
}

export function hdr008CustomHeaders(doc, opts) {
  opts = opts ?? {};
  const allowed = (opts.allowed ?? ALLOWED_HEADERS).map((h) => h.toLowerCase());
  const out = [];
  for (const r of responses(doc)) {
    for (const h of Object.keys(r.response.headers ?? {})) {
      if (!allowed.includes(h.toLowerCase())) out.push(res(`Header "${h}" is not part of the conventions`, [...r.rpath, "headers", h]));
    }
  }
  const seen = new Set();
  for (const o of operations(doc)) {
    for (const { p, path } of paramsOf(o)) {
      const id = path.join("/");
      if (seen.has(id) || p.in !== "header") continue;
      seen.add(id);
      if (!allowed.includes(String(p.name).toLowerCase())) out.push(res(`Header "${p.name}" is not part of the conventions`, [...path, "name"]));
    }
  }
  return out;
}

// ---------- REL ----------

export function rel006AsyncJob(doc) {
  const out = [];
  for (const r of responses(doc)) {
    if (r.code !== "202") continue;
    const data = dataSchemaOf(jsonMedia(r.response.content)?.media?.schema);
    const req = data?.required ?? [];
    const status = eff(data?.properties?.status);
    const ok = ["id", "status", "created_at", "result_url", "error"].every((k) => req.includes(k))
      && Array.isArray(status?.enum) && status.enum.every((v) => JOB_STATUSES.includes(v));
    if (!ok) out.push(res("Response 202 should return the Job schema (id, status, created_at, result_url, error)", r.rpath));
  }
  return out;
}

function dedupe(list) {
  const seen = new Set();
  return list.filter((r) => {
    const k = r.message + "|" + r.path.join("/");
    if (seen.has(k)) return false;
    seen.add(k);
    return true;
  });
}
