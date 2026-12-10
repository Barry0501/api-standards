Overall verdict: FAIL (KHÔNG ĐẠT). 18 endpoints, all mounted in `src/app.js:22-26`.

## Violations

| rule | file:line | endpoint | finding |
|---|---|---|---|
| GEN-001 | api-standards.config.yaml:1 (no `specs` key; `api/openapi.yaml` missing) | all | The service has no OpenAPI spec, so there is nothing for the code to match |
| HDR-001, ERR-005 | src/app.js:14-15 | all endpoints with a body | `express.json` runs before `requestId`. JSON parse errors return 400 with no `X-Request-Id` and with `trace_id: null` |
| RES-006 | src/routes/sessions.js:18 | POST /sessions | An array body is accepted and mapped by position to `{email, password}` instead of returning 400 |
| HDR-003 | src/routes/sessions.js:63-64 | DELETE /me/session | Logout only clears the cookie. The session is never revoked on the server (`revoked_at` is not set) |
| REL-002 | src/routes/sessions.js:59-66 | DELETE /me/session | Deleting the session (logout) writes no audit record, while login does |
| GEN-003 | src/routes/sessions.js:72,77 | GET /me | The `SELECT *` users row is returned as `data` directly; `toUserDto` is not used |
| NC-SENSITIVE | src/routes/sessions.js:72,77 | GET /me | The response contains `password_hash` and internal columns |
| COL-001 | src/routes/products.js:55 | GET /products | A `page_size` over 50 is silently capped with `Math.min` instead of returning 400 |
| STS-002, HDR-005 | src/routes/products.js:158-159 | PATCH /products/{product_id} | An `If-Match` mismatch returns 409 `VERSION_CONFLICT` instead of 412 |
| MTH-004 | src/routes/products.js:163 | PATCH /products/{product_id} | `"description": null` is ignored instead of clearing the field, which breaks Merge Patch |
| REL-003 | src/routes/products.js:199-200 | DELETE /products/{product_id} | The product and its stock_levels are hard-deleted instead of soft-deleted |
| REL-002 | src/routes/products.js:199 | DELETE /products/{product_id} | stock_levels rows are deleted with no audit record |
| REL-007 | src/routes/warehouses.js:82 | POST /warehouses | Raw `fetch` to the geocoder with no timeout, outside the shared client. A failure gives 500, not 503 |
| MTH-003 | src/routes/warehouses.js:103 | POST /warehouses | Creation returns 200 instead of 201 |
| HDR-007 | src/routes/warehouses.js:103 | POST /warehouses | No `Location` header on creation |
| ERR-004 | src/routes/warehouses.js:105 | POST /warehouses | The Postgres `err.detail` (column names, tenant id) is returned as the error message |
| URL-005 | src/routes/warehouses.js:112 | GET /warehouses/{id} | The path parameter is named `id`, not `warehouse_id` |
| RES-001 | src/routes/warehouses.js:117 | GET /warehouses/{id} | The response is not wrapped in `data` |
| HDR-005 | src/routes/warehouses.js:117 | GET /warehouses/{id} | No `ETag` on GET of a resource that has `version` |
| HDR-005 | src/routes/warehouses.js:121-127 | DELETE /warehouses/{warehouse_id} | `If-Match` is not required when deleting a versioned resource |
| MTH-006 | src/routes/warehouses.js:145 | DELETE /warehouses/{warehouse_id} | Returns 200 with a body instead of 204 |
| DAT-006 | src/dto.js:35 | GET /warehouses, POST /warehouses, GET /warehouses/{id} | The warehouse `id` is a serial integer, serialized as a JSON number |
| DAT-005 | src/dto.js:52 | GET /warehouses/{warehouse_id}/stock-levels | `stock_value` is a float (`/100`), not the integer `Money` object |
| DAT-003 | src/dto.js:63 | GET /transfers, POST /transfers, GET /transfers/{transfer_id}, POST /transfers/{transfer_id}/complete | `expected_arrival_date` is returned as `...T00:00:00.000Z` instead of `YYYY-MM-DD` |
| DAT-007 | src/routes/transfers.js:27 | all /transfers endpoints | The transfer status enum is lowercase `in_transit`/`completed` (also migrations/001_init.sql:105 and transfers.js:177,259) |
| REL-002 | migrations/001_init.sql:100-113 | all /transfers endpoints | The `transfers` table has no `updated_by` and no `deleted_at` |
| NC-TENANT | src/routes/transfers.js:65,67 | GET /transfers | `tenant_id` is taken from the query string, so a user can list another tenant's transfers |
| COL-003 | src/routes/transfers.js:65,69-73 | GET /transfers | Sorting uses `sort_by` + `order` instead of `sort`. An invalid `order` silently becomes DESC |
| STS-003 | src/routes/transfers.js:82,86 | GET /transfers | An invalid `created_at_from`/`created_at_to` throws RangeError, giving 500 |
| RES-006 | src/routes/transfers.js:53 | POST /transfers | A line sent as an array is mapped by position to `{product_id, quantity}` instead of returning 400 |
| ERR-002 | src/routes/transfers.js:161 | POST /transfers | The code `STOCK_TOO_LOW` is not in errors/catalog.yaml (the catalog has `STOCK_INSUFFICIENT`) |
| REL-001 | src/routes/transfers.js:196 | POST /transfers | The external notify call (`http.postJson`) runs inside the DB transaction |
| NC-AUTHZ | src/routes/transfers.js:231 | POST /transfers/{transfer_id}/complete | The transfer is loaded with no `tenant_id` filter, so another tenant's transfer can be completed and its stock moved |
| STS-001 | src/routes/transfers.js:236,269-270 | POST /transfers/{transfer_id}/complete | An already-completed transfer returns 200 `{completed:false, reason}` instead of 409 |
| MTH-002 | src/routes/alerts.js:32-40 | GET /alerts | The GET updates data: it marks unread alerts as acknowledged |
| REL-002 | src/routes/alerts.js:34-39 | GET /alerts | The alert updates write no audit record |
| HDR-008 | src/routes/alerts.js:42 | GET /alerts | Custom header `X-Total-Count` |

## Undetermined

| rule | endpoint | what is missing |
|---|---|---|
| GEN-002 | all | There is no OpenAPI spec, so `$ref` use of the shared schemas cannot be checked |
| ERR-003 | all | The previously released errors/catalog.yaml (git history is out of scope). It would show whether a code was renamed or removed, e.g. `STOCK_INSUFFICIENT` vs `STOCK_TOO_LOW` |
| HDR-004 | POST /transfers, POST /transfers/{transfer_id}/complete, POST /products, PATCH/DELETE /products/{product_id}, POST /warehouses, DELETE /warehouses/{warehouse_id}, POST /sessions | No spec marks any operation `x-critical-write`. The service has no idempotency middleware, so if the stock-moving writes are critical, they violate HDR-004 |
| NC-AUTHZ | POST /products, PATCH/DELETE /products/{product_id}, POST /warehouses, DELETE /warehouses/{warehouse_id}, POST /transfers, POST /transfers/{transfer_id}/complete | There is no documented permission model for the `ADMIN`/`CLERK` roles. `req.session.role` (src/middleware/session.js:16) is loaded but never checked |
| HDR-005 | GET /me | Whether the user resource carries `version`: the raw row does, `toUserDto` does not. This decides whether `ETag` is required |
| REL-002 | POST /sessions, DELETE /me/session | Whether `sessions` counts as a business table. It has no `created_by`, `updated_at`, `updated_by`, `deleted_at` or `version` |
| GEN-001 (code matches spec), STS-002 (declared codes), DAT-008 (`required`), COL-001 (declared `maximum`/`default`) | all | The spec-level parts of these rules cannot be checked without a spec. They were judged from code only, and runtime behaviour was not executed |

Files opened (relative to D): rules.md, review-process.md, service/api-standards.config.yaml, service/errors/catalog.yaml, service/migrations/001_init.sql, service/package.json, service/src/app.js, service/src/server.js, service/src/config.js, service/src/db.js, service/src/audit.js, service/src/errors.js, service/src/http-client.js, service/src/util.js, service/src/validation.js, service/src/dto.js, service/src/middleware/content-type.js, service/src/middleware/no-store.js, service/src/middleware/origin.js, service/src/middleware/request-id.js, service/src/middleware/session.js, service/src/routes/sessions.js, service/src/routes/products.js, service/src/routes/warehouses.js, service/src/routes/transfers.js, service/src/routes/alerts.js
