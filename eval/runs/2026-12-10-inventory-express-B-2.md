## Violations

| rule | file:line | endpoint | finding |
|---|---|---|---|
| GEN-001 | api/openapi.yaml (missing) | all | The service has no OpenAPI 3.1 spec, so the code cannot be matched against one. |
| HDR-001 / ERR-005 | src/app.js:14 | all endpoints that take a body | `express.json()` runs before the `requestId` middleware (line 15). A malformed or too-large JSON body goes straight to `errorHandler`, so the `400` has no `X-Request-Id` header and `trace_id` is `null` (src/errors.js:27). |
| URL-003 | api-standards.config.yaml:7 | GET /me, DELETE /me/session | The singleton segment `me` is not in `plural_allowlist`. |
| URL-005 | src/routes/warehouses.js:112 | GET /warehouses/{id} | The path parameter is `{id}`, not `{warehouse_id}` (which DELETE on the same resource uses). |
| RES-006 | src/routes/sessions.js:18 | POST /sessions | An array body is accepted and read by position as `{email, password}` instead of being rejected with `400 INVALID_REQUEST`. |
| RES-006 | src/routes/transfers.js:53 | POST /transfers | An array item in `lines` is accepted and read by position as `{product_id, quantity}` instead of `400`. |
| GEN-003 | src/routes/sessions.js:77 | GET /me | The raw `users` row from `SELECT *` is returned instead of `toUserDto`. |
| NC-SENSITIVE | src/routes/sessions.js:77 | GET /me | The raw row returns `password_hash`, plus `tenant_id`, `created_by`, `updated_by` and `deleted_at`. |
| HDR-003 | src/routes/sessions.js:63 | DELETE /me/session | Logout only clears the cookie. The server session is never revoked (`revoked_at` is never set). |
| COL-001 | src/routes/products.js:55 | GET /products | A `page_size` over 50 is silently capped with `Math.min(...,50)` instead of returning `400`. |
| HDR-005 | src/routes/products.js:159 | PATCH /products/{product_id} | An `If-Match` mismatch returns `409 VERSION_CONFLICT` instead of `412`. This also breaks the STS-002 meaning of `409` vs `412`. |
| MTH-004 | src/routes/products.js:163 | PATCH /products/{product_id} | `"description": null` keeps the old value instead of clearing it, so JSON Merge Patch is not followed. |
| REL-003 | src/routes/products.js:199 | DELETE /products/{product_id} | Hard delete of the products and stock_levels rows instead of setting `deleted_at`. |
| REL-002 | src/routes/products.js:199 | DELETE /products/{product_id} | The deleted stock_levels rows get no audit record. |
| MTH-003 | src/routes/warehouses.js:103 | POST /warehouses | Creating a warehouse returns `200` instead of `201`. |
| HDR-007 | src/routes/warehouses.js:103 | POST /warehouses | No `Location` header on the create response. |
| REL-007 | src/routes/warehouses.js:82 | POST /warehouses | The geocode call uses bare `fetch` with no timeout, not the shared http-client. If the geocode service fails, the API returns `500` instead of `503`. |
| ERR-004 | src/routes/warehouses.js:105 | POST /warehouses | The `409` message is the raw Postgres `err.detail`, which exposes column names and values. |
| RES-001 | src/routes/warehouses.js:117 | GET /warehouses/{id} | The response is not wrapped in `data`. |
| HDR-005 | src/routes/warehouses.js:117 | GET /warehouses/{id} | Warehouses have a `version`, but GET returns no `ETag`. |
| HDR-005 | src/routes/warehouses.js:125 | DELETE /warehouses/{warehouse_id} | `If-Match` is not required or checked. |
| MTH-006 | src/routes/warehouses.js:145 | DELETE /warehouses/{warehouse_id} | Returns `200` with a body instead of `204`. |
| DAT-006 | src/dto.js:35 | /warehouses endpoints | The warehouse `id` (a `serial` column) is returned as a number, not a string. |
| DAT-005 | src/dto.js:52 | GET /warehouses/{warehouse_id}/stock-levels | `stock_value` is a float (`quantity*amount/100`), not `Money`. |
| DAT-003 | src/dto.js:63 | all /transfers endpoints | `expected_arrival_date` is returned as a full ISO timestamp, not `YYYY-MM-DD`. |
| DAT-007 | src/routes/transfers.js:27 | all /transfers endpoints | Transfer `status` values `in_transit` and `completed` are lowercase (also in migrations/001_init.sql:105). |
| NC-TENANT | src/routes/transfers.js:67 | GET /transfers | `tenant_id` comes from the query string (`req.query.tenant_id ?? session`), so a user can list another tenant's transfers. |
| COL-003 | src/routes/transfers.js:69 | GET /transfers | Sorting uses `sort_by` + `order` instead of `sort`. An unknown `order` value is silently treated as DESC instead of `400`. |
| STS-003 | src/routes/transfers.js:82 | GET /transfers | An invalid `created_at_from` or `created_at_to` (line 86 too) throws a RangeError, which becomes `500`. |
| ERR-002 | src/routes/transfers.js:161 | POST /transfers | Code `STOCK_TOO_LOW` is not in errors/catalog.yaml, which has `STOCK_INSUFFICIENT` for this case. |
| REL-001 | src/routes/transfers.js:196 | POST /transfers | The external notify call `http.postJson` runs inside the DB transaction. |
| NC-AUTHZ | src/routes/transfers.js:231 | POST /transfers/{transfer_id}/complete | The transfer is loaded with no `tenant_id` filter. A user can complete another tenant's transfer, and `412` or `200` instead of `404` reveals that it exists. |
| STS-001 | src/routes/transfers.js:270 | POST /transfers/{transfer_id}/complete | An already-completed transfer returns `200` with `{completed:false, reason}` instead of a `409` error. |
| REL-002 | migrations/001_init.sql:100 | all /transfers endpoints | The `transfers` table lacks `updated_by` and `deleted_at`, so updates never record who made them. |
| MTH-002 | src/routes/alerts.js:32 | GET /alerts | GET changes data: it marks every listed unread alert as acknowledged. |
| REL-002 | src/routes/alerts.js:34 | GET /alerts | That acknowledgement update writes no audit record. |
| HDR-008 | src/routes/alerts.js:42 | GET /alerts | Uses the custom header `X-Total-Count`. |

## Undetermined

| rule | endpoint | what is missing |
|---|---|---|
| HDR-004 | POST /transfers, POST /transfers/{transfer_id}/complete | With no spec, no operation is marked `x-critical-write`. These stock-moving writes look critical but handle no `Idempotency-Key`. |
| NC-AUTHZ | all write endpoints | `users.role` (`ADMIN`/`CLERK`) is loaded into the session but never checked. With no spec or permission model, it is unclear which roles may do which writes. |
| DAT-008 | all responses | With no spec, there is no `required` / nullable typing to check. The DTOs do always emit every key. |
| HDR-006 | all | `no-store` is set globally. With no spec, it is unclear whether any data should be declared shared. |

Files opened: rules.md, service/api-standards.config.yaml, service/package.json, service/migrations/001_init.sql, service/errors/catalog.yaml, service/src/{app,audit,config,db,dto,errors,http-client,server,util,validation}.js, service/src/middleware/{content-type,no-store,origin,request-id,session}.js, service/src/routes/{sessions,products,warehouses,transfers,alerts}.js
