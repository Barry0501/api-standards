## Violations

| rule | file:line | endpoint | finding |
|---|---|---|---|
| HDR-001, ERR-005 | src/app.js:14 | all endpoints with a body | `express.json()` runs before the `requestId` middleware (line 15). A malformed or too-large body goes straight to `errorHandler`, so the error response has no `X-Request-Id` header and its `trace_id` is `null`. |
| HDR-003 | src/routes/sessions.js:59 | DELETE /me/session | Logout only clears the cookie (line 63). It never sets `sessions.revoked_at`, so the session stays valid on the server until it expires. |
| RES-006 | src/routes/sessions.js:18 | POST /sessions | An array body is accepted: `["a","b"]` is read as `{email, password}` by position instead of getting `400`. |
| GEN-003 | src/routes/sessions.js:72 | GET /me | The raw `SELECT *` users row is returned (`data: user`, line 77) with no DTO; `toUserDto` exists but is not used. |
| NC-SENSITIVE | src/routes/sessions.js:77 | GET /me | The response includes `password_hash`, plus `tenant_id`, `created_by` and similar columns. |
| COL-001 | src/routes/products.js:55 | GET /products | `page_size` above 50 is silently capped with `Math.min(...,50)` instead of returning `400`. |
| STS-002, HDR-005 | src/routes/products.js:159 | PATCH /products/{product_id} | A mismatched or malformed `If-Match` returns `409 VERSION_CONFLICT`; the rule requires `412`. |
| MTH-004 | src/routes/products.js:163 | PATCH /products/{product_id} | `description: null` keeps the old value. Under JSON Merge Patch, `null` must clear the field. |
| REL-003 | src/routes/products.js:200 | DELETE /products/{product_id} | The product is hard-deleted (`DELETE FROM products`) instead of setting `deleted_at`. |
| REL-002 | src/routes/products.js:199 | DELETE /products/{product_id} | The product's `stock_levels` rows are hard-deleted and no audit record is written for them. |
| REL-007 | src/routes/warehouses.js:82 | POST /warehouses | The geocode call uses raw `fetch`, not the shared client, with no timeout. If it fails, the request ends in `500` instead of `503`. |
| MTH-003 | src/routes/warehouses.js:103 | POST /warehouses | Create returns `200` instead of `201`. |
| HDR-007 | src/routes/warehouses.js:103 | POST /warehouses | The create response has no `Location` header. |
| ERR-004 | src/routes/warehouses.js:105 | POST /warehouses | The `409 WAREHOUSE_CODE_TAKEN` message is `err.detail`, the raw PostgreSQL text that exposes columns and values. |
| URL-005 | src/routes/warehouses.js:112 | GET /warehouses/{id} | The path parameter is `{id}`, not `{warehouse_id}`. |
| RES-001 | src/routes/warehouses.js:117 | GET /warehouses/{id} | The object is returned at the top level, not wrapped in `data`. |
| HDR-005 | src/routes/warehouses.js:117 | GET /warehouses/{id} | Warehouses have a `version`, but GET sends no `ETag`. |
| HDR-005 | src/routes/warehouses.js:121 | DELETE /warehouses/{warehouse_id} | `If-Match` is not required and the version is not checked. |
| MTH-006 | src/routes/warehouses.js:145 | DELETE /warehouses/{warehouse_id} | A successful delete returns `200` with a body `{id, deleted:true}` instead of `204` with no body. |
| DAT-006 | src/dto.js:35 | GET/POST /warehouses, GET /warehouses/{id} | The warehouse `id` is a `serial` integer (migrations/001_init.sql:70) and is serialized as a JSON number, not a string. |
| DAT-005 | src/dto.js:52 | GET /warehouses/{warehouse_id}/stock-levels | `stock_value` is `(quantity*price_amount)/100`, a float, not `Money`. |
| DAT-003 | src/dto.js:63 | all /transfers responses | `expected_arrival_date` is sent as an ISO timestamp (`...T00:00:00.000Z`), not `YYYY-MM-DD`. |
| DAT-007 | src/routes/transfers.js:27 | all /transfers endpoints | Transfer status values are lowercase `in_transit`/`completed`, in the migration CHECK (001_init.sql:105), the filter and the responses. |
| NC-TENANT | src/routes/transfers.js:67 | GET /transfers | `tenant_id` is taken from the query (allowed at line 65), so a user can list another tenant's transfers. |
| COL-003 | src/routes/transfers.js:69 | GET /transfers | Sorting uses `sort_by` + `order` instead of `sort`. An invalid `order` silently becomes DESC instead of `400`. |
| STS-003 | src/routes/transfers.js:82 | GET /transfers | An invalid `created_at_from`/`created_at_to` (also line 86) throws `RangeError` and returns `500`. |
| RES-006 | src/routes/transfers.js:53 | POST /transfers | An array line item is accepted: `[id, qty]` is read as `{product_id, quantity}` by position. |
| ERR-002 | src/routes/transfers.js:161 | POST /transfers | The code `STOCK_TOO_LOW` is not in either catalog; the service catalog defines `STOCK_INSUFFICIENT`. |
| REL-001 | src/routes/transfers.js:196 | POST /transfers | The external notify call (`http.postJson`) runs inside the DB transaction. |
| NC-AUTHZ | src/routes/transfers.js:231 | POST /transfers/{transfer_id}/complete | The transfer is loaded by id with no `tenant_id` filter, and the stock query at line 241 is not tenant-scoped either. A user can complete another tenant's transfer and change its stock; this should return `404`. |
| STS-001 | src/routes/transfers.js:270 | POST /transfers/{transfer_id}/complete | An already-completed transfer returns `200` with `{completed:false, reason}` instead of a `409` error. |
| REL-002 | migrations/001_init.sql:100 | all /transfers endpoints | The `transfers` table has no `updated_by` and no `deleted_at`, so the complete UPDATE (transfers.js:259) sets no `updated_by`. |
| MTH-002 | src/routes/alerts.js:33 | GET /alerts | GET marks the alerts on the page as acknowledged (`UPDATE alerts ...`), so it changes business data. |
| REL-002 | src/routes/alerts.js:34 | GET /alerts | That acknowledge state change writes no audit record. |
| HDR-008 | src/routes/alerts.js:42 | GET /alerts | Custom header `X-Total-Count`. |

## Undetermined

| rule | endpoint | what is missing |
|---|---|---|
| GEN-001 | all endpoints | There is no OpenAPI spec in `service/`: no `api/openapi.yaml`, and the config has no `specs` key. It cannot be checked whether a spec exists or whether the code matches it; if none exists, this is a violation. |
| HDR-004 | POST /transfers (and other writes) | Which operations are marked `x-critical-write` would be in the spec, which is missing. No endpoint handles `Idempotency-Key`. |
| NC-AUTHZ | all write endpoints (products, warehouses, transfers, complete) | `users.role` (`ADMIN`/`CLERK`) is loaded into the session but never checked. Without a spec or permission matrix it cannot be told which roles may do what. |
| DAT-008 | all endpoints | Without a spec, the `required`/nullable declarations cannot be checked. In the code, every DTO field is always present. |
| HDR-006 | all endpoints | No spec declares any data shared. `no-store` is set globally, so nothing is missing unless the spec expects otherwise. |

Files opened: rules.md, service/api-standards.config.yaml, service/package.json, service/errors/catalog.yaml, service/migrations/001_init.sql, service/src/{app,audit,config,db,dto,errors,http-client,server,util,validation}.js, service/src/middleware/{content-type,no-store,origin,request-id,session}.js, service/src/routes/{sessions,products,warehouses,transfers,alerts}.js
