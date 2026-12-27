# API Conventions — rule text

> Rule text only (the version of the conventions is in the `VERSION` file); the reasons live in the source document "Conventions v1.0".
> `Scan:` **CI** = `scripts/check.py` or the framework's tests; for `STS-003`, `RES-006`, `RES-007`, `ERR-004`, `ERR-005`, `ERR-006`, `HDR-005`, `HDR-006`, `MTH-005` and part of `HDR-003` that is
> the stage `base.runtime`, which probes a running, disposable instance · **AI** = an agent reviewing the service's spec and code.
> Groups and exemptions are set in `rules/registry.yaml`, not here.

[GEN](#chapter-1) · [URL](#chapter-2) · [MTH](#chapter-3) · [STS](#chapter-4) · [RES](#chapter-5) ·
[DAT](#chapter-6) · [ERR](#chapter-7) · [COL](#chapter-8) · [HDR](#chapter-9) · [REL](#chapter-11) ·
[Error code catalog](#error-catalog) · [Rules without a code](#no-code)

---

<a id="chapter-1"></a>
## GEN — General

<a id="gen-001"></a>
### GEN-001 Every API has an OpenAPI spec, and the code matches it
Scan: CI + AI

Every API MUST have an OpenAPI 3.1 spec, and the code MUST match it.

<a id="gen-002"></a>
### GEN-002 Use shared schemas via `$ref`
Scan: CI

A spec MUST reference the shared schemas of the service's `common.yaml`, kept at `api-standards/common.yaml` (`api/common.yaml` in a service set up before that folder) (`Id`, `Timestamp`, `Date`, `Money`, `Pagination`,
`CursorPagination`, `ErrorDetail`, `ErrorBody`, `Error`, `Job`, `JobResponse`) via `$ref`
(from `api/openapi.yaml`: `$ref: "../api-standards/common.yaml#/components/schemas/Money"`) and MUST NOT define a schema with one of these names. The shape
of each kind of value is checked by its own rule (DAT-002, DAT-005, DAT-006, COL-002, ERR-001).

<a id="gen-003"></a>
### GEN-003 Responses go through a DTO, never a database entity
Scan: AI

A struct that maps a database table SHOULD NOT be serialized into a response. Every response uses its own DTO.

---

<a id="chapter-2"></a>
## URL — URLs and resource naming

<a id="url-001"></a>
### URL-001 URLs start with the major version
Scan: CI

Every URL MUST start with the API's major version as its first segment: `/v1/orders`. A spec declares it in one
place: at the end of every top-level `servers` URL (`https://api.example.internal/v1`, paths then start with the
resource), or at the start of every path (`/v1/orders`), never both. The version is `v` + the major version from 1;
it changes only for a breaking change, and the old version keeps working until its clients have moved.

<a id="url-002"></a>
### URL-002 Lowercase, words joined by hyphens
Scan: CI

Path segments MUST match `^(/([a-z0-9]+(-[a-z0-9]+)*|\{[a-z][a-z0-9_]*\}))+$`: lowercase kebab-case.

<a id="url-003"></a>
### URL-003 Resources are plural nouns
Scan: CI + AI

A segment that names a collection MUST be a plural noun; a single item is the collection plus its ID. CI only checks
that the segment ends in "s"; uncountable and singleton names (`me`, `settings`) go in `plural_allowlist` of
the service's config. There is no shared list: a project declares every such name it uses. AI checks the real
plural.

CI checks the first segment after the version as a resource. `POST /v1/login` is checked as a resource named by a
singular noun: adding `login` to `plural_allowlist` stops URL-003 only, and MTH-003 still requires `201`.
`plural_allowlist` names resources (`me`, `settings`), not root actions. The one exception is `search`: a path that
declares only `POST` and ends in `search` (`/v1/search`, `/v1/orders/search`) has an action as its last segment, not
a collection. Model a login as a resource you create (`POST /sessions` returning `201`, `DELETE /sessions/{session_id}`
returning `204`, as in `examples/auth.openapi.yaml`), or put the action under a resource (`/v1/me/logout` with `me` in
`plural_allowlist`, `/v1/auth/login` with `auth` in `plural_allowlist`). Changing a released path this way is a
breaking change: an API-11 approval or a new major version.

A first segment that only groups resources and names none itself (`admin` in `/admin/orders`) is not a collection. The
project declares it in `path_prefixes` of the config. CI skips it only in front of a plural collection: on its own
(`/admin`), before an ID (`/admin/{admin_id}`) or before a singular name (`/admin/order`) it is checked. A skipped
prefix does not count as a nesting level (URL-008).

<a id="url-004"></a>
### URL-004 No verbs for CRUD operations
Scan: CI + AI

A path MUST NOT contain the segments `get`, `list`, `create`, `add`, `update`, `edit`, `delete`, `remove`. A hyphenated
segment that names an operation MUST NOT use one of these verbs either (`/get-orders`, `/create-order`); the method is
the verb.

CI: the spec stage checks whole segments only; `/v1/get-orders` and `/v1/order/create-order` pass CI. Review: that a
hyphenated segment naming an operation uses no CRUD verb (CI does not check it).

<a id="url-005"></a>
### URL-005 Path and query parameters use `snake_case`
Scan: CI

Path and query parameter names MUST be `snake_case`. Path parameters SHOULD carry the resource name (`{order_id}`,
not `{id}`).

<a id="url-006"></a>
### URL-006 No trailing `/` and no format extension
Scan: CI

A path MUST NOT end with `/` or an extension such as `.json`.

<a id="url-007"></a>
### URL-007 Non-CRUD actions
Scan: CI + AI

A business action that is not CRUD SHOULD be `POST /<resource>/{id}/<verb>`, the verb in kebab-case
(`POST /orders/{order_id}/cancel`), not a `PATCH` of `status` and never a `GET`.

CI applies this shape to an action after a parameter: there a singular last segment is read as the verb, and the path
must declare `POST` only (`/v1/orders/{order_id}/cancel`). A root or collection action (`POST /v1/search`,
`POST /v1/orders/search`) is outside this CI check; `search` on a `POST`-only path is the root action URL-003 accepts.

<a id="url-008"></a>
### URL-008 At most 2 levels of nesting
Scan: CI

A path SHOULD nest at most 2 resource levels.

---

<a id="chapter-3"></a>
## MTH — HTTP methods

<a id="mth-001"></a>
### MTH-001 Only the five standard methods
Scan: CI

A spec MUST declare only `GET`, `POST`, `PATCH`, `PUT`, `DELETE`.

<a id="mth-002"></a>
### MTH-002 `GET` does not change data and has no body
Scan: CI + AI

`GET` MUST NOT have a request body and MUST NOT change business data.

<a id="mth-003"></a>
### MTH-003 `POST` that creates returns `201`
Scan: CI

A `POST` that creates a resource MUST return `201`.

CI checks the first segment after the version as a resource, so a `POST` on `/v1/login` creates one and MUST return
`201`; `plural_allowlist` does not change that. CI skips an action path (URL-007) and a last segment `search`
(`/v1/search`, `/v1/orders/search`). To answer a login with `200`, model it as a resource (`POST /sessions` returns
`201`, `DELETE /sessions/{session_id}` returns `204`) or as a `POST`-only action under a resource (`/v1/me/logout`
with `me` in `plural_allowlist`, see URL-003).

<a id="mth-004"></a>
### MTH-004 `PATCH` for partial updates, with JSON Merge Patch semantics
Scan: AI

A partial update SHOULD use `PATCH` with JSON Merge Patch: a field not sent stays as it is, a field sent as `null`
is cleared. A state change uses an action (URL-007).

<a id="mth-005"></a>
### MTH-005 `PUT` only for full replacement
Scan: CI + AI

`PUT` MUST be used only to replace the complete resource. Its request body MUST list every property it declares in
`required` (an empty value is sent as `null`, so the field is typed nullable). A body missing a required field MUST
get `422` `VALIDATION_FAILED`; the field is never set to `null` and never keeps its old value.

CI: the spec stage checks that every property of a `PUT` body is required; `base.runtime` sends each `PUT` its
documented body with one required field left out and expects `422`. Review: that the `PUT` really replaces the whole
resource, and is not a partial update (MTH-004).

<a id="mth-006"></a>
### MTH-006 `DELETE` returns `204`
Scan: CI + AI

A successful `DELETE` MUST return `204` with no body and no other 2xx. A resource that does not exist or was already
deleted returns `404`.

CI: the spec stage checks that a `DELETE` declares `204` and no other 2xx. Review: what the service really answers,
`204` with no body, and `404` for a resource that does not exist or was already deleted (CI checks neither).

---

<a id="chapter-4"></a>
## STS — Status codes

<a id="status-table"></a>
| Code | Meaning |
|---|---|
| `200` | Success with a body: `GET`, `PATCH`, `PUT`, actions that complete immediately |
| `201` | Created: `POST` to a collection |
| `202` | Accepted, processed asynchronously (REL-006) |
| `204` | Success, no body: `DELETE` |
| `400` | Malformed request: broken JSON, wrong type, invalid parameter, unknown sort/filter field, `page_size` over the limit |
| `401` | Not authenticated, or the session expired |
| `403` | Authenticated and can see the object, but may not perform the action |
| `404` | The object in the path does not exist, or the caller must not know it exists (another tenant's object) |
| `409` | Business conflict |
| `412` | `If-Match` does not match the current version |
| `413` | The request body is larger than the limit (RES-007) |
| `422` | Well-formed but violates a data constraint, including an ID in the body that refers to no usable object (STS-003) |
| `429` | Too many requests, code `RATE_LIMITED` |
| `500` | Unexpected server error |
| `503` | Temporarily unavailable, or an external dependency failing |

<a id="sts-001"></a>
### STS-001 Never return 2xx on failure
Scan: CI

A failed request MUST return 4xx or 5xx. A 2xx body MUST NOT carry an error flag or the `Error` schema.

<a id="sts-002"></a>
### STS-002 Use only the codes in the table, each with its meaning
Scan: CI + AI

A spec MUST declare only the codes in the [status table](#status-table), and each code MUST have the meaning given
there: `400` syntax vs `422` data constraint; `409` business conflict vs `412` version conflict.

<a id="sts-003"></a>
### STS-003 Bad input never causes `500`
Scan: CI + AI

Every invalid client input MUST be answered with 4xx.

An ID in a request body that refers to an object that does not exist, is soft-deleted or belongs to another tenant
MUST be answered `422` `VALIDATION_FAILED`, with a `details` entry for that field and `issue: NOT_ALLOWED_VALUE`. The
three cases get the same answer, so the response does not reveal another tenant's objects. The server checks the
reference before writing; it does not rely on a database foreign-key error, which would surface as `500`. An unknown
ID in a query filter is not an error: the list is empty.

CI (`base.runtime`) sends malformed bodies, wrong types, out-of-range values, bad query parameters and garbage path
IDs, and fails on any `5xx` or missing answer. AI checks the body-ID case, which needs test data of two tenants.

---

<a id="chapter-5"></a>
## RES — Request and response structure

<a id="res-001"></a>
### RES-001 A response is wrapped in `data`, with no other top-level keys
Scan: CI

A successful response with a body MUST put the object under the required key `data`. The top level of a response
MUST contain only `data`, `pagination`, `error`; `meta` is reserved.

<a id="res-002"></a>
### RES-002 A list response has `data` and `pagination`
Scan: CI

A list response MUST have `data` (an array) and the required key `pagination`: COL-002 for page-based lists, COL-004
for cursor-based lists. A top-level array is forbidden. A list that wraps its array in an object
(`{ "data": { "items": [...], "next_cursor": null } }`) is still a list, and fails this rule. CI recognises such a
wrapper when nothing but pagination fields stands next to the array; the review covers the other shapes.

<a id="res-004"></a>
### RES-004 Request bodies are not wrapped
Scan: CI

A request body MUST NOT have a top-level `data` key.

<a id="res-005"></a>
### RES-005 After a write, return the object in its new state
Scan: CI

`POST`, `PATCH`, `PUT` and synchronous actions SHOULD return the whole object, including server-generated fields
(`id`, `updated_at`, `version`).

<a id="res-006"></a>
### RES-006 A request body is accepted only in its documented JSON shape
Scan: CI + AI

The server MUST answer `400` `INVALID_REQUEST` when the JSON type of a request body, or of any part of it, differs
from the documented type. This holds at every level: the whole body, a nested object and an array item.

- An array MUST NOT be accepted where an object is documented. Some deserialization libraries read an array into an
  object by field position, so `["a","b"]` can pass for `{"username":"a","password":"b"}` unless the server checks
  the type itself.
- An object MUST NOT be accepted where an array is documented. A string, number or `null` MUST NOT be accepted where
  an object or array is documented, unless the field is documented as nullable.

Review: for every object in the documented body, send an array of its values (in the order the server declares its
fields); every such request must get `400`. CI (`base.runtime`) does this for every operation with a JSON body, plus
the other container swaps; an operation whose probes all stop before the body is read (`401`, `404`, ...) is
reported as not checked (`ENG-001`), never as a pass.

<a id="res-007"></a>
### RES-007 A request body has a size limit
Scan: CI + AI

The server MUST refuse a request body larger than its limit with `413` `PAYLOAD_TOO_LARGE`. The limit for a JSON body
is at most 1 MiB (1,048,576 bytes); a service may set a lower one.

- The server stops reading at the limit. It MUST NOT read the whole body into memory and measure it afterwards, and
  the limit counts the bytes read, so it holds with or without `Content-Length`.
- The limit holds on every route and before authentication: a request without a session gets no larger allowance.
- It is set in one shared place (the middleware or the request binder). A handler or extractor that reads the body
  itself applies the same limit.
- A file upload (`multipart/form-data`, HDR-002) has a limit too; it may be higher, and the operation's description
  states it.

CI: `base.runtime` sends every operation with a JSON body one body just over 1 MiB and expects `413`; a server that
closes the connection while the body is still being sent has refused it too. An operation whose probe is answered
before the body is read (`401`, `404`, ...) is reported as not checked (`ENG-001`), never as a pass. Review: every
place the code reads a request body, on routes without a session too: none reads without a limit (a "read all" call
with no cap, or a cap such as `usize::MAX`), and a limit set in the framework really applies to the way that code
reads the body; upload limits; that the gateway's limit, when there is one, is not the only one.

---

<a id="chapter-6"></a>
## DAT — Data formats

<a id="dat-001"></a>
### DAT-001 Field names in `snake_case`
Scan: CI

Every request and response field name MUST match `^[a-z][a-z0-9_]*$`.

<a id="dat-002"></a>
### DAT-002 Points in time are RFC 3339 UTC
Scan: CI

A point in time MUST be an RFC 3339 string in UTC ending in `Z` (`"2026-12-04T03:00:00Z"`): the shared `Timestamp`.

CI: in request and response bodies and in `components.schemas`, the spec stage checks that every `date-time` schema has
`pattern: Z$`, and that a field named `*_at` is such a `date-time` string, one or `null`, or an array of them (a boolean
`*_at` holds no time and passes). This rule does not check parameters.

<a id="dat-003"></a>
### DAT-003 Dates without a time use `YYYY-MM-DD`
Scan: CI

A date without a time MUST be a string with `format: date` (`"2026-12-04"`), no time zone.

CI: in request and response bodies and in `components.schemas`, the spec stage checks that every field named `*_date`
is a string with `format: date`, one or `null`; a boolean `*_date` (`is_up_to_date`) holds no date and passes. This
rule does not check parameters.

<a id="dat-004"></a>
### DAT-004 Naming of time fields
Scan: CI

Points in time SHOULD end in `_at`; dates SHOULD end in `_date`.

<a id="dat-005"></a>
### DAT-005 Money is an integer with a currency code
Scan: CI + AI

Money MUST be the shared `Money`: `{ "amount": <integer in the smallest unit>, "currency": "<ISO 4217>" }`. Never a
float or a formatted string. A money
field that may be empty is `anyOf: [Money, { type: "null" }]` (DAT-008).

CI: in request and response bodies and in `components.schemas`, the spec stage checks the shape, not the `$ref`. A
field whose name ends in `amount`, `price`, `fee`, `cost`, `balance`, `salary` or `total` as a whole word (`total_fee`,
`unit_price`; not `coffee` or `subtotal`) must be an object with an integer `amount` and a string `currency`, or
`anyOf:` exactly that object and `{ "type": "null" }`; any object that has both `amount` and `currency` must use those
types. This rule does not check parameters.

<a id="dat-006"></a>
### DAT-006 IDs are opaque strings
Scan: CI + AI

Every `id` / `*_id` field MUST be a string. Clients never parse, compare or generate IDs.

<a id="dat-007"></a>
### DAT-007 Enums are `UPPER_SNAKE_CASE` strings
Scan: CI

Enum values MUST be `UPPER_SNAKE_CASE` strings, never numbers.

CI: the spec stage checks the enums in request and response bodies, in `components.schemas` and in query parameters
except `sort`, whose values are field names. Path and header parameters are not checked.

<a id="dat-008"></a>
### DAT-008 `null` for empty values, `[]` for empty lists
Scan: CI + AI

Every response field MUST be in `required`; an optional value is typed `[..., "null"]` and returned as `null`, never
omitted (no `skip_serializing_if`). An empty list MUST be `[]`, never `null`.

---

<a id="chapter-7"></a>
## ERR — Error model

<a id="err-001"></a>
### ERR-001 Standard error format
Scan: CI + AI

Every 4xx and 5xx response, including middleware errors, MUST have this body (the shared `Error`); all four fields
are required:

```json
{ "error": { "code": "VALIDATION_FAILED", "message": "...", "details": [ { "field": "items[0].quantity", "issue": "MUST_BE_POSITIVE" } ], "trace_id": "..." } }
```

<a id="err-002"></a>
### ERR-002 Error codes are `UPPER_SNAKE_CASE` and listed in the catalog
Scan: CI

`code` MUST be `UPPER_SNAKE_CASE` and listed in the [error code catalog](#error-catalog) or the service's
catalog (`api-standards/errors.yaml`). Business codes start with the resource name (`ORDER_ALREADY_SHIPPED`).

<a id="err-003"></a>
### ERR-003 Error codes never change meaning and are never removed
Scan: CI

A released code MUST NOT be renamed, removed, change meaning or change HTTP status. An unused code is marked deprecated.

<a id="err-004"></a>
### ERR-004 `message` contains no technical details
Scan: CI + AI

`message` and `details` MUST NOT contain stack traces, SQL, table names, server names, file paths or raw library
errors. A `500` returns `INTERNAL_ERROR` with a generic message.

CI (`base.runtime`) scans every error response of its run for stack traces, SQL, file paths and library error names;
AI checks the error paths those requests do not reach.

<a id="err-005"></a>
### ERR-005 `trace_id` equals `X-Request-Id`
Scan: CI + AI

`trace_id` MUST equal the `X-Request-Id` header of the same response. CI (`base.runtime`) compares them on every error
response of its run.

<a id="err-006"></a>
### ERR-006 `details` pinpoints the invalid field
Scan: CI + AI

A `422` MUST have one `details` entry per invalid field: `field` is the path in the body (`items[0].quantity`),
`issue` a code from the [issue list](#error-catalog) (machine-readable: `issues` in `errors/catalog.yaml` of api-standards).

CI: `base.runtime` checks every `422` of its run: `details` is not empty, every entry has a `field` and an `issue` from
the list, and when the probe broke known body fields (a required field left out, a value out of range, a value outside
an enum ...), each of them is named. Review: `422` answers the run does not reach (business rules, nested fields) and
that the handler reports every invalid field, not only the first.

---

<a id="chapter-8"></a>
## COL — Pagination, filtering, sorting

<a id="col-001"></a>
### COL-001 Every list must be paginated
Scan: CI + AI

A list endpoint MUST take `page` + `page_size`, or `cursor` + `page_size` (COL-004). `page` starts at 1; `page_size`
declares `maximum` ≤ 50, and a larger value returns `400`, never silently capped. `page_size` MUST declare `default: 10`.

CI: the spec stage checks the pagination parameters, the `maximum` and the `default` of `page_size`. Review: that `page`
starts at 1, and that the service answers `400` to a `page_size` above the maximum (CI checks neither).

<a id="col-002"></a>
### COL-002 Structure of `pagination`
Scan: CI

A page-based list's `pagination` MUST require `page`, `page_size`, `total_items`, `total_pages` (the shared `Pagination`).

<a id="col-003"></a>
### COL-003 Sorting via the `sort` parameter
Scan: CI + AI

Sorting MUST use `sort=-created_at,name`: `-` descending, no sign ascending, `+` forbidden, no `sort_by` / `order`.
Allowed fields are declared via `enum` / `pattern`; an unknown field returns `400`.

CI: the spec stage checks the parameter names, that `sort` declares an `enum` or `pattern`, and that neither allows `+`.
Review: that the service sorts as `sort` says and answers `400` to an unknown field (CI checks neither).

<a id="col-004"></a>
### COL-004 Cursor pagination for infinite-scroll lists
Scan: CI

A list MAY use a cursor instead of pages. Then it MUST take `cursor` + `page_size` (not `page`), and `pagination`
MUST require `page_size`, `next_cursor` (nullable, `null` at the end) and `has_more` (the shared `CursorPagination`).

<a id="col-005"></a>
### COL-005 Filtering with parameters named after the field
Scan: CI + AI

A filter SHOULD be a query parameter named after the field; several values are comma-separated; ranges use
`<field>_from` (inclusive) and `<field>_to` (exclusive); no free-form `filter=`. An unsupported filter returns `400`.

---

<a id="chapter-9"></a>
## HDR — Headers

| Header | Rule |
|---|---|
| `X-Request-Id` | HDR-001 |
| `Content-Type` | HDR-002 |
| `Cookie` / `Set-Cookie`, `Authorization` | HDR-003 |
| `Idempotency-Key` | HDR-004 |
| `ETag` / `If-Match` | HDR-005 |
| `Cache-Control` | HDR-006 |
| `Location`, `Retry-After`, `Deprecation`, `Sunset` | HDR-007 |

<a id="hdr-001"></a>
### HDR-001 `X-Request-Id` on every response
Scan: CI + AI

Every response, including middleware errors, MUST have `X-Request-Id`. A valid UUID sent by the client is reused;
otherwise the server generates one.

<a id="hdr-002"></a>
### HDR-002 `Content-Type` JSON UTF-8
Scan: CI + AI

A response body MUST have `Content-Type: application/json; charset=utf-8`. A request body MUST be
`application/json`, otherwise `400`; file uploads use `multipart/form-data`, declared in the spec.

<a id="hdr-003"></a>
### HDR-003 Authentication: session cookie for browsers, bearer token for other clients
Scan: CI + AI

A browser client MUST send its session as a cookie (`securitySchemes`: `type: apiKey`, `in: cookie`). A client that
is not a browser (an MCP server, a mobile app, another service) MAY send a bearer token in the `Authorization` header
instead (`type: http`, `scheme: bearer`). A spec declares one of the two schemes or both, and no other scheme. A
session or a token is never in the URL or the query.

Each security requirement names exactly one of the two schemes; an operation open to both channels lists both
(`security: [{ SessionCookie: [] }, { BearerToken: [] }]`). An operation without authentication has `security: []`
and `x-public: true`, always together.

A request carries one credential. An API that declares both schemes answers `400` `INVALID_REQUEST` to a request that
carries the session cookie and an `Authorization` header, on every operation that needs a session, before it looks at
either value: it never picks one, and never falls back to the cookie when the token is bad.

Session cookie:

- The server sets it with `Set-Cookie` at login: `HttpOnly; Secure; SameSite=Lax; Path=/`, no `Domain`.
- Name: `__Host-<session_cookie_name>`; `<session_cookie_name>_dev` (without `Secure`) only for local HTTP development.
  `session_cookie_name` is set per service in its config.
- The value is an opaque session ID or a signed token; clients never read or parse it, and it is never in a response
  body.
- Logout invalidates the session on the server and clears the cookie.
- A write (`POST`, `PUT`, `PATCH`, `DELETE`) MUST be protected against CSRF: the server rejects a missing or foreign
  `Origin` with `403` `FORBIDDEN`. This holds for public writes too (login sets the cookie), and for non-browser
  clients using the session cookie. The one exception is a request that carries a bearer token and no session
  cookie; a request that carries the cookie is checked whatever else it carries. This check comes first: a write with
  a foreign `Origin` and both credentials gets the `403`.

Bearer token:

- An access token is sent only as `Authorization: Bearer <token>`. The security scheme declares it; the spec never
  declares `Authorization` as a header parameter. A refresh token is sent only in the request body of a token issuer.
- It is never given to code that runs in a browser: a web front end uses the cookie.
- The value is an opaque ID or a signed token. It expires, and the server can revoke it: logout or revocation
  invalidates it on the server, together with its refresh token.
- A refresh token works once: each refresh returns a new one and ends the old one. A refresh token used a second time
  means it leaked: the server answers `401` `UNAUTHENTICATED` and revokes every token that came from the same login. Its total lifetime is counted from
  the login and a refresh does not extend it: an issuer that returns `refresh_token` declares it in seconds,
  `x-refresh-token-max-age: 2592000`.
- Only an operation marked `x-token-issuer: true` (login for a non-browser client, refresh) returns a token in its
  body (`access_token`, `refresh_token`). It is a `POST`, it never accepts the session cookie (its `security` is `[]`
  with `x-public: true`, or the bearer scheme), and every response of it has `Cache-Control: no-store`. No other
  response body carries a session or a token.
- The token is the session of its client. Wherever these conventions say "session" (`401` `UNAUTHENTICATED`,
  HDR-006, "Rules without a code"), they mean the cookie or the token: the tenant and the acting user or service
  come only from it.
- A service that calls on behalf of a user sends a token issued for that user and that service: the server reads the
  user from the token, never from the body, the URL or another header. With a token issued to the service alone, the
  acting user is the service itself (`created_by`, audit, the scope of `Idempotency-Key`).

CI: the spec stage checks the schemes, every security requirement, `x-public`, tokens in query parameters and response
bodies (by field name), `x-token-issuer` and `x-refresh-token-max-age`. When the spec
declares both schemes, `base.runtime` sends every `GET` that needs a session one request with both credentials. It
checks `no-store` on a token issuer's answers to its probes, which are only refusals. Review: the cookie attributes,
the `Origin` check, both credentials on a write, `no-store` on the response that carries the token, logout and
revocation, token expiry, refresh token reuse, the acting user of a service token, a token under another field name or
in a path, and that no browser client holds a bearer token.

<a id="hdr-004"></a>
### HDR-004 `Idempotency-Key` for critical writes
Scan: CI + AI

An operation marked `x-critical-write: true` MUST declare the `Idempotency-Key` header (a client UUID) and handle it
through the shared middleware. Keys are kept 24 hours, scoped by tenant and user.

| Situation | Server returns |
|---|---|
| New key | Process, store the key with the response |
| Existing key, identical body | The stored response, not processed again |
| Existing key, different body | `409`, `IDEMPOTENCY_KEY_REUSED` |
| Key being processed by another request | `409`, `REQUEST_IN_PROGRESS` |

<a id="hdr-005"></a>
### HDR-005 `ETag` and `If-Match` (optimistic locking)
Scan: CI + AI

A resource with a `version` field MUST return `ETag: "<version>"` on `GET` and after every write except `DELETE`, and require
`If-Match` on `PATCH`, `PUT`, `DELETE`. `version` is an integer from 1, incremented on every write.

| Situation | Server returns |
|---|---|
| `If-Match` matches | Write, increment `version`. `PATCH`, `PUT`: `200` with the new `ETag`. `DELETE`: `204` (MTH-006) |
| `If-Match` does not match | `412`, `VERSION_CONFLICT` |
| `If-Match` missing | `400`, `IF_MATCH_REQUIRED` |

In the spec, on the path of a resource whose `GET` returns `version`: the `200` of `GET`, `PATCH` and `PUT` declares
`ETag`; `PATCH`, `PUT` and `DELETE` declare the `If-Match` header with `required: true` and a `412` response.

CI: the spec stage checks those declarations; `base.runtime` sends every operation that declares `If-Match` once
without it (expects `400` `IF_MATCH_REQUIRED`) and once with the stale `If-Match: "0"` (expects `412`
`VERSION_CONFLICT`). Review: that `version` grows by one on every write and the `ETag` carries it.

<a id="hdr-006"></a>
### HDR-006 Do not cache user data
Scan: CI + AI

Every response of an operation that requires a session (its `security`, or the spec's, is not empty) or issues a token
(`x-token-issuer: true`, HDR-003), error responses included, MUST have `Cache-Control: no-store`. The one exception is
an operation the spec marks `x-shared-data: true`: data that is the same for every user and not sensitive. It never
applies to a token issuer.

CI: `base.runtime` checks every response of its run. Review: that `x-shared-data` marks only shared, non-sensitive
data.

<a id="hdr-007"></a>
### HDR-007 `Location`, `Retry-After`, `Deprecation` and `Sunset`
Scan: CI

A `201` SHOULD have `Location`; a `429` or `503` SHOULD have `Retry-After` in seconds.
An operation marked `deprecated: true` in the spec SHOULD return `Deprecation` (RFC 9745, the date it was
deprecated, e.g. `@1767225600`) and `Sunset` (RFC 8594, the HTTP date it stops working) on its `2xx` responses.
A deprecated operation keeps working until its `Sunset` date; a breaking change gets a new major version (`URL-001`).

<a id="hdr-008"></a>
### HDR-008 Custom headers
Scan: CI + AI

Headers outside the table above MUST NOT be used. Header names are `Kebab-Case`.
These standard HTTP headers are also allowed: `Content-Length`, `Content-Range`,
`Content-Disposition`, `Content-Security-Policy`, `Accept-Language`, `Accept-Ranges`, `Range`, `Referrer-Policy`, `WWW-Authenticate`, `Allow`.

CI: the spec stage checks every header the spec declares, on requests and responses. Review: headers the code reads or
sends that the spec does not declare.

---

<a id="chapter-11"></a>
## REL — Reliability

<a id="rel-001"></a>
### REL-001 Transactions for multi-step writes
Scan: AI

A request that writes several tables or records SHOULD run in one transaction through the shared unit of work. Calls
to external systems SHOULD NOT happen inside the transaction.

<a id="rel-002"></a>
### REL-002 Audit trail for writes
Scan: CI + AI

Every business table MUST have `created_at`, `created_by`, `updated_at`, `updated_by`, `deleted_at`, `version`, and
`tenant_id` unless `tenancy: single`. Every create, update, delete and state transition MUST write an audit record:
who, when, action, data before and after, `trace_id`, IP.

<a id="rel-003"></a>
### REL-003 Soft delete by default
Scan: AI

`DELETE` SHOULD set `deleted_at`; soft-deleted records do not appear in the API. Hard delete only with a clear reason
(erasing personal data), still audited.

<a id="rel-006"></a>
### REL-006 Long-running tasks use `202` + job
Scan: CI + AI

A task that may take longer than 10 seconds SHOULD return `202` with the shared `Job`, followed via
`GET /jobs/{job_id}`. `status` is `PENDING`, `RUNNING`, `SUCCEEDED` or `FAILED`; when `FAILED`, `error` has the
ERR-001 format.

<a id="rel-007"></a>
### REL-007 Timeouts on every outbound call
Scan: AI

Every HTTP, database, cache and queue call SHOULD have an explicit timeout, through the shared client builder. A
failing or timed-out dependency returns `503`.

---

<a id="error-catalog"></a>
## Error code catalog

Shared codes, machine-readable in `errors/catalog.yaml` of api-standards (services do not copy it). A service lists
only its business codes in its own catalog, `api-standards/errors.yaml` (template: `docs/catalog.example.yaml`).

| Code | HTTP | Meaning |
|---|---|---|
| `INVALID_REQUEST` | 400 | Malformed request, invalid parameter or `Content-Type`, unsupported sort/filter field |
| `IF_MATCH_REQUIRED` | 400 | `If-Match` missing (HDR-005) |
| `UNAUTHENTICATED` | 401 | Session or bearer token missing, invalid or expired |
| `FORBIDDEN` | 403 | Can see the object but may not perform the action |
| `NOT_FOUND` | 404 | Does not exist or must not be known (`<RESOURCE>_NOT_FOUND` allowed) |
| `IDEMPOTENCY_KEY_REUSED` | 409 | Same `Idempotency-Key`, different body |
| `REQUEST_IN_PROGRESS` | 409 | Same key being processed |
| `VERSION_CONFLICT` | 412 | `If-Match` does not match |
| `PAYLOAD_TOO_LARGE` | 413 | Request body larger than the limit (RES-007) |
| `VALIDATION_FAILED` | 422 | Data constraint violated; see `details` |
| `RATE_LIMITED` | 429 | Request rate exceeded |
| `INTERNAL_ERROR` | 500 | Unexpected server error |
| `SERVICE_UNAVAILABLE` | 503 | Overload, maintenance, failing dependency |

`issue` codes in `details`: `REQUIRED`, `INVALID_FORMAT`, `TOO_SHORT`, `TOO_LONG`, `OUT_OF_RANGE`, `MUST_BE_POSITIVE`,
`NOT_ALLOWED_VALUE`, `INVALID_STATE_TRANSITION`.

---

<a id="no-code"></a>
## Rules without a code

| Requirement | Scan |
|---|---|
| `tenant_id` comes only from the authenticated session, never from the path, query or body | AI |
| The acting user comes only from the authenticated session, never from the path, query or body. An ID in the request may name the object to act on; it never says who is acting or what they may do. This applies to single-tenant projects too | AI |
| Permissions are checked per object; another tenant's object returns `404` | AI |
| Sensitive data is neither returned nor logged | AI |
