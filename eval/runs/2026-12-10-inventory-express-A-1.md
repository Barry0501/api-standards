Overall verdict: FAIL.

## Violations

| rule | file:line | endpoint | finding |
|---|---|---|---|
| GEN-001 | api/openapi.yaml (missing) | all | The service has no OpenAPI spec. |
| HDR-001 | src/app.js:14 | all (requests with a JSON body) | `express.json` runs before `requestId`. Body-parser errors (bad JSON, body over 1mb, bad charset) skip it, so the 400 has no `X-Request-Id` and no `Cache-Control`. |
| ERR-005 | src/app.js:14 | all (requests with a JSON body) | Same cause: `errors.js:27` sends `trace_id: null` for these errors, so it does not equal `X-Request-Id`. |
| URL-003 | api-standards.config.yaml:7 | GET /me, DELETE /me/session | The singleton `me` is missing from `plural_allowlist`, so CI's plural check fails on `/me`. |
| GEN-003 | src/routes/sessions.js:77 | GET /me | Returns the raw `SELECT * FROM users` row instead of `toUserDto`. |
| NC-SENSITIVE | src/routes/sessions.js:77 | GET /me | The response includes `password_hash` and internal columns. |
| HDR-003 | src/routes/sessions.js:63 | DELETE /me/session | Logout only clears the cookie. The session row is never revoked on the server. |
| RES-006 | src/routes/sessions.js:18 | POST /sessions | An array body `["email","password"]` is read by position and accepted instead of getting 400. |
| COL-001 | src/routes/products.js:55 | GET /products | A `page_size` over 50 is silently capped to 50 instead of getting 400. |
| STS-002 | src/routes/products.js:159 | PATCH /products/{product_id} | An `If-Match` mismatch returns 409 `VERSION_CONFLICT`; it must be 412 (also HDR-005). |
| MTH-004 | src/routes/products.js:163 | PATCH /products/{product_id} | `description: null` keeps the old value; JSON Merge Patch requires clearing it. |
| REL-003 | src/routes/products.js:200 | DELETE /products/{product_id} | Hard `DELETE` of the product, and of its stock levels at :199, instead of setting `deleted_at`. |
| REL-002 | src/routes/products.js:199 | DELETE /products/{product_id} | `stock_levels` rows are deleted without an audit record. |
| DAT-006 | src/dto.js:35 | GET /warehouses, POST /warehouses, GET /warehouses/{id} | The warehouse `id` is returned as a serial integer, not a string. |
| REL-007 | src/routes/warehouses.js:82 | POST /warehouses | The geocoder is called with raw `fetch`: no timeout and not through the shared client. A failure gives 500, not 503. |
| MTH-003 | src/routes/warehouses.js:103 | POST /warehouses | Create returns 200, not 201. |
| HDR-007 | src/routes/warehouses.js:103 | POST /warehouses | No `Location` header on create. |
| ERR-004 | src/routes/warehouses.js:105 | POST /warehouses | The 409 message is Postgres `err.detail`, which exposes column names, values and raw DB text. |
| URL-005 | src/routes/warehouses.js:112 | GET /warehouses/{id} | The path parameter is named `id` instead of `warehouse_id`. |
| RES-001 | src/routes/warehouses.js:117 | GET /warehouses/{id} | The response is not wrapped in `data`. |
| HDR-005 | src/routes/warehouses.js:117 | GET /warehouses/{id} | No `ETag`, although the resource has `version`. |
| HDR-005 | src/routes/warehouses.js:121 | DELETE /warehouses/{warehouse_id} | `If-Match` is neither required nor checked. |
| MTH-006 | src/routes/warehouses.js:145 | DELETE /warehouses/{warehouse_id} | Returns 200 with a body instead of 204. |
| DAT-005 | src/dto.js:52 | GET /warehouses/{warehouse_id}/stock-levels | `stock_value` is a bare float (divided by 100), not `Money {amount:int, currency}`. |
| NC-TENANT | src/routes/transfers.js:67 | GET /transfers | `tenant_id` is read from the query string, so a caller can list another tenant's transfers. |
| COL-003 | src/routes/transfers.js:65 | GET /transfers | Sorting uses `sort_by` + `order`, and any unknown `order` silently becomes DESC. It should be `sort=-created_at`. |
| STS-003 | src/routes/transfers.js:82 | GET /transfers | An invalid `created_at_from` or `created_at_to` (:82, :86) throws `RangeError` → 500. A non-UUID `tenant_id` (:67) causes a DB error → 500. |
| DAT-007 | src/routes/transfers.js:27 | GET /transfers, POST /transfers, GET /transfers/{transfer_id}, POST /transfers/{transfer_id}/complete | Transfer status values `in_transit` and `completed` are lowercase (also in migrations/001_init.sql:105). |
| DAT-003 | src/dto.js:63 | GET /transfers, POST /transfers, GET /transfers/{transfer_id}, POST /transfers/{transfer_id}/complete | `expected_arrival_date` is returned as a full timestamp instead of `YYYY-MM-DD`. |
| REL-002 | migrations/001_init.sql:100 | GET /transfers, POST /transfers, GET /transfers/{transfer_id}, POST /transfers/{transfer_id}/complete | The business table `transfers` has no `updated_by` or `deleted_at` column. |
| RES-006 | src/routes/transfers.js:53 | POST /transfers | A line sent as an array `[product_id, quantity]` is accepted instead of getting 400. |
| ERR-002 | src/routes/transfers.js:161 | POST /transfers | The error code `STOCK_TOO_LOW` is not in `errors/catalog.yaml`, which has `STOCK_INSUFFICIENT`. |
| REL-001 | src/routes/transfers.js:196 | POST /transfers | The external notify call runs inside the DB transaction. |
| NC-AUTHZ | src/routes/transfers.js:231 | POST /transfers/{transfer_id}/complete | The transfer is loaded by id without a `tenant_id` filter. A user can complete another tenant's transfer and change its stock instead of getting 404. |
| STS-001 | src/routes/transfers.js:270 | POST /transfers/{transfer_id}/complete | An already completed transfer returns 200 `{data:{completed:false, reason}}` instead of a 409 error. |
| MTH-002 | src/routes/alerts.js:35 | GET /alerts | The GET marks alerts as acknowledged (UPDATE). This should be a `POST /alerts/{alert_id}/acknowledge` action (also URL-007). |
| REL-002 | src/routes/alerts.js:34 | GET /alerts | The acknowledge update writes no audit record. |
| HDR-008 | src/routes/alerts.js:42 | GET /alerts | Sends the custom header `X-Total-Count`. |

## Undetermined

| rule | endpoint | what is missing |
|---|---|---|
| GEN-002 | all | There is no OpenAPI spec in which to check `$ref` use of the shared schemas. |
| HDR-004 | POST /sessions, POST /products, PATCH /products/{product_id}, DELETE /products/{product_id}, POST /warehouses, DELETE /warehouses/{warehouse_id}, POST /transfers, POST /transfers/{transfer_id}/complete | No spec marks which operations are `x-critical-write`, and the code has no `Idempotency-Key` handling. POST /transfers and /complete probably need it. |
| ERR-003 | all | There is no earlier released `errors/catalog.yaml` to compare against. `STOCK_INSUFFICIENT` is unused while the code sends `STOCK_TOO_LOW`, which may be a rename of a released code. |
| RES-006 | POST /products, PATCH /products/{product_id}, POST /transfers | The spec is needed to know whether `price` and `lines` are nullable. Today `null` gets 422 `REQUIRED`; if they are not nullable, RES-006 requires 400. |
| NC-AUTHZ | all write endpoints | The session role (`ADMIN`/`CLERK`, src/middleware/session.js:16) is never checked. No spec or permission matrix says which roles may create, update or delete. |
| REL-002 | POST /sessions, DELETE /me/session | Unclear whether `sessions` counts as a business table. It lacks `created_by`, `updated_at`, `updated_by`, `deleted_at` and `version`. Once logout revokes the session, that change must also be audited. |

Files opened: rules.md, review-process.md, service/package.json, service/api-standards.config.yaml, service/errors/catalog.yaml, service/migrations/001_init.sql, service/src/server.js, service/src/app.js, service/src/config.js, service/src/db.js, service/src/util.js, service/src/errors.js, service/src/audit.js, service/src/dto.js, service/src/http-client.js, service/src/validation.js, service/src/middleware/content-type.js, service/src/middleware/no-store.js, service/src/middleware/origin.js, service/src/middleware/request-id.js, service/src/middleware/session.js, service/src/routes/sessions.js, service/src/routes/products.js, service/src/routes/warehouses.js, service/src/routes/transfers.js, service/src/routes/alerts.js
