## Violations

| rule | file:line | endpoint | finding |
|---|---|---|---|
| GEN-001 | api/openapi.yaml (missing) | all | The service has no OpenAPI 3.1 spec at all. |
| GEN-003 | src/routes/sessions.js:77 | GET /me | Returns the raw `users` row from `SELECT *` instead of `toUserDto`. This exposes `tenant_id`, `password_hash`, `created_by`, `updated_by`, `deleted_at` and `version`. |
| NC-SENSITIVE | src/routes/sessions.js:72 | GET /me | `password_hash` is returned in the response body. |
| NC-TENANT | src/routes/transfers.js:67 | GET /transfers | `tenant_id` is accepted as a query parameter (allowed at line 65) and overrides the session tenant, so any user can list another tenant's transfers. A value that is not a UUID also gives a 500. |
| NC-AUTHZ | src/routes/transfers.js:231 | POST /transfers/{transfer_id}/complete | The transfer is loaded by `id` with no `tenant_id` filter, so a user can complete another tenant's transfer and move its stock. The stock lookup at line 241 is also unscoped. This must return 404. |
| RES-006 | src/routes/sessions.js:18 | POST /sessions | A JSON array body is accepted by position as `{email, password}` instead of returning 400. |
| RES-006 | src/routes/transfers.js:53 | POST /transfers | An array item in `lines` is accepted by position as `{product_id, quantity}` instead of returning 400 `INVALID_REQUEST`. |
| HDR-003 | src/routes/sessions.js:63 | DELETE /me/session | Logout only clears the cookie. The session row is never revoked (`revoked_at` is never set), so the session stays valid on the server. |
| HDR-001 | src/app.js:14 | all (body parse errors) | `express.json()` runs before `requestId`. On malformed JSON the 400 has no `X-Request-Id` header and `trace_id` is `null`, which also breaks ERR-001 and ERR-005. |
| STS-001 | src/routes/transfers.js:270 | POST /transfers/{transfer_id}/complete | Completing a transfer that is already completed returns 200 with `{completed:false, reason}` instead of a 409 error. |
| STS-002 | src/routes/products.js:159 | PATCH /products/{product_id} | An `If-Match` mismatch returns 409 `VERSION_CONFLICT`; it must be 412. |
| STS-003 | src/routes/transfers.js:82 | GET /transfers | An invalid `created_at_from` or `created_at_to` makes `new Date(...).toISOString()` throw `RangeError` (lines 82 and 86), giving 500 instead of 400. |
| MTH-002 | src/routes/alerts.js:34 | GET /alerts | The GET changes data: it marks every unread alert in the page as acknowledged. |
| MTH-003 | src/routes/warehouses.js:103 | POST /warehouses | Create returns 200 instead of 201. |
| HDR-007 | src/routes/warehouses.js:103 | POST /warehouses | The create response has no `Location` header. |
| MTH-004 | src/routes/products.js:163 | PATCH /products/{product_id} | `description: null` keeps the old value instead of clearing it, which breaks JSON Merge Patch. |
| MTH-006 | src/routes/warehouses.js:145 | DELETE /warehouses/{warehouse_id} | Returns 200 with the body `{data:{id, deleted:true}}` instead of 204 with no body. |
| RES-001 | src/routes/warehouses.js:117 | GET /warehouses/{id} | The object is returned at the top level, not wrapped in `data`. |
| URL-005 | src/routes/warehouses.js:112 | GET /warehouses/{id} | The path parameter is `{id}` instead of `{warehouse_id}`. |
| HDR-005 | src/routes/warehouses.js:117 | GET /warehouses/{id} | Warehouses have a `version` field, but this GET returns no `ETag`. |
| HDR-005 | src/routes/warehouses.js:121 | DELETE /warehouses/{warehouse_id} | The delete neither requires nor checks `If-Match`. |
| COL-001 | src/routes/products.js:55 | GET /products | A `page_size` over 50 is silently capped with `Math.min` instead of returning 400. |
| COL-003 | src/routes/transfers.js:65 | GET /transfers | Sorting uses `sort_by` and `order` instead of `sort=-field`. Any `order` value other than `asc` silently becomes DESC (line 73). |
| DAT-003 | src/dto.js:63 | GET/POST /transfers, GET /transfers/{transfer_id}, POST .../complete | `expected_arrival_date` is serialized as a full ISO timestamp instead of `YYYY-MM-DD`. |
| DAT-005 | src/dto.js:52 | GET /warehouses/{warehouse_id}/stock-levels | `stock_value` is a bare float (`quantity*amount/100`), not a `Money` object with an integer amount. The `/100` is also wrong for VND. |
| DAT-006 | src/dto.js:35 | GET/POST /warehouses, GET /warehouses/{id} | The warehouse `id` (a serial column) is returned as a JSON number, not a string. |
| DAT-007 | src/routes/transfers.js:27 | GET/POST /transfers, complete | Transfer `status` values are `in_transit` and `completed` instead of upper snake case. The same values are in migrations/001_init.sql:105 and transfers.js lines 177 and 259. |
| ERR-002 | src/routes/transfers.js:161 | POST /transfers | The error code `STOCK_TOO_LOW` is not in errors/catalog.yaml, which has `STOCK_INSUFFICIENT`. |
| ERR-004 | src/routes/warehouses.js:105 | POST /warehouses | On a unique violation, the raw PostgreSQL `err.detail` is returned as `message`. |
| HDR-008 | src/routes/alerts.js:42 | GET /alerts | Uses the custom header `X-Total-Count`. |
| REL-001 | src/routes/transfers.js:196 | POST /transfers | The external notify call (`http.postJson`) runs inside the DB transaction. |
| REL-002 | migrations/001_init.sql:100 | transfers | The business table `transfers` has no `updated_by` and no `deleted_at` column. |
| REL-002 | src/routes/alerts.js:34 | GET /alerts | Acknowledging alerts is a state change, but no audit record is written. |
| REL-002 | src/routes/products.js:199 | DELETE /products/{product_id} | The product's `stock_levels` rows are deleted without any audit record. |
| REL-003 | src/routes/products.js:200 | DELETE /products/{product_id} | The product is hard-deleted, and so are its `stock_levels` rows (line 199), instead of setting `deleted_at`. |
| REL-007 | src/routes/warehouses.js:82 | POST /warehouses | The geocode call uses raw `fetch` with no timeout and not through the shared client. A failing or unset geocoder gives 500 instead of 503. |

## Undetermined

| rule | endpoint | what is missing |
|---|---|---|
| HDR-004 | POST /transfers, POST /transfers/{transfer_id}/complete | With no spec there is no `x-critical-write` marking. These writes move stock and look critical, but there is no `Idempotency-Key` handling. |
| NC-AUTHZ | DELETE /products/{product_id}, DELETE /warehouses/{warehouse_id}, all writes | Users have the roles `ADMIN` and `CLERK`, but no route checks the role, and no permission model is documented. |
| ERR-003 | all | There is no previous catalog or git history to show whether `STOCK_INSUFFICIENT` was released and is now replaced by `STOCK_TOO_LOW`. |
| URL-003 | DELETE /me/session | `session` is in `plural_allowlist`. It is unclear whether `/me/session` is a real singleton (the current session) or the allowlist is being used to silence the check. |
| GEN-002, STS-002 (declared codes), DAT-008, COL-001 (declared max/default) | all | With no OpenAPI spec, the `$ref` usage, declared codes, required/nullable fields and the `page_size` declarations cannot be checked. |

Files opened: rules.md, service/api-standards.config.yaml, service/package.json, service/migrations/001_init.sql, service/errors/catalog.yaml, service/src/{app,audit,config,db,dto,errors,http-client,server,util,validation}.js, service/src/middleware/{content-type,no-store,origin,request-id,session}.js, service/src/routes/{sessions,products,warehouses,transfers,alerts}.js
