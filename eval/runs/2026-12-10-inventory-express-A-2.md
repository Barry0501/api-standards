Overall verdict: KHÔNG ĐẠT (fail).

## Violations

| rule | file:line | endpoint | finding |
|---|---|---|---|
| GEN-001 | api/openapi.yaml (missing); api-standards.config.yaml:1 | all | The service has no OpenAPI spec. The config has no `specs` key and the default `api/openapi.yaml` does not exist. |
| HDR-001 | src/app.js:14 | all with a request body | `express.json` runs before `requestId` (line 15), so JSON parse and body-size errors are sent without `X-Request-Id`. |
| ERR-005 | src/app.js:14 | all with a request body | Same middleware order: body-parse errors go out with `trace_id: null` (`errors.js:27`). |
| REL-002 | migrations/001_init.sql:100 | GET /transfers, POST /transfers, GET /transfers/{transfer_id}, POST /transfers/{transfer_id}/complete | The `transfers` table has no `updated_by` and no `deleted_at` column. |
| DAT-007 | src/routes/transfers.js:27 | GET /transfers, POST /transfers, GET /transfers/{transfer_id}, POST /transfers/{transfer_id}/complete | Transfer status values are lowercase `in_transit` / `completed` (also `migrations/001_init.sql:105`, returned by `dto.js:62`). |
| DAT-003 | src/dto.js:63 | GET /transfers, POST /transfers, GET /transfers/{transfer_id}, POST /transfers/{transfer_id}/complete | `expected_arrival_date` is returned as a full timestamp via `new Date(...).toISOString()`, not `YYYY-MM-DD`. |
| DAT-006 | src/dto.js:35 | GET /warehouses, POST /warehouses, GET /warehouses/{id} | Warehouse `id` is a `serial` column and is returned as a JSON number. |
| DAT-005 | src/dto.js:52 | GET /warehouses/{warehouse_id}/stock-levels | `stock_value` is a float (`quantity * amount / 100`), not the `Money` object. |
| RES-006 | src/routes/sessions.js:18 | POST /sessions | An array body is accepted and read by position as `{email, password}`. |
| HDR-003 | src/routes/sessions.js:59 | DELETE /me/session | Logout only clears the cookie. The `sessions` row is never revoked, so a copied cookie stays valid until it expires. |
| GEN-003 | src/routes/sessions.js:77 | GET /me | Returns the raw `SELECT *` users row (line 72) instead of `toUserDto`. |
| NC-SENSITIVE | src/routes/sessions.js:77 | GET /me | The response includes `password_hash`. |
| COL-001 | src/routes/products.js:55 | GET /products | A `page_size` over 50 is silently capped with `Math.min` instead of returning 400. |
| STS-002 | src/routes/products.js:159 | PATCH /products/{product_id} | An `If-Match` mismatch returns 409 instead of 412. |
| HDR-005 | src/routes/products.js:159 | PATCH /products/{product_id} | `VERSION_CONFLICT` is sent with 409; HDR-005 requires 412. |
| MTH-004 | src/routes/products.js:163 | PATCH /products/{product_id} | Sending `description: null` keeps the old value instead of clearing it, which is not JSON Merge Patch. |
| REL-003 | src/routes/products.js:199 | DELETE /products/{product_id} | Hard-deletes the stock levels (line 199) and the product (line 200) instead of setting `deleted_at`. |
| REL-007 | src/routes/warehouses.js:82 | POST /warehouses | The geocoder is called with raw `fetch`, without a timeout and outside the shared client. A failure becomes 500, not 503. |
| MTH-003 | src/routes/warehouses.js:103 | POST /warehouses | Create returns 200, not 201. |
| HDR-007 | src/routes/warehouses.js:103 | POST /warehouses | Create sets no `Location` header. |
| ERR-004 | src/routes/warehouses.js:105 | POST /warehouses | The 409 message is the raw PostgreSQL `err.detail`, which exposes columns and values. |
| URL-005 | src/routes/warehouses.js:112 | GET /warehouses/{id} | The path parameter is named `id`, not `warehouse_id`. |
| RES-001 | src/routes/warehouses.js:117 | GET /warehouses/{id} | The response is not wrapped in `data`. |
| HDR-005 | src/routes/warehouses.js:117 | GET /warehouses/{id} | No `ETag`, although the warehouse has a `version`. |
| HDR-005 | src/routes/warehouses.js:121 | DELETE /warehouses/{warehouse_id} | `If-Match` is neither required nor checked. |
| MTH-006 | src/routes/warehouses.js:145 | DELETE /warehouses/{warehouse_id} | Returns 200 with the body `{data:{id, deleted:true}}` instead of 204. |
| NC-TENANT | src/routes/transfers.js:67 | GET /transfers | `tenant_id` is taken from the query string (allowed at line 65), so a user can list another tenant's transfers. |
| COL-003 | src/routes/transfers.js:65 | GET /transfers | Sorting uses `sort_by` + `order` (lines 69-73) instead of `sort`, and an invalid `order` is silently treated as DESC. |
| STS-003 | src/routes/transfers.js:82 | GET /transfers | An invalid `created_at_from` / `created_at_to` (also line 86) throws `RangeError` and returns 500. A non-UUID `tenant_id` also returns 500. |
| RES-006 | src/routes/transfers.js:53 | POST /transfers | An array line item is accepted and read by position as `{product_id, quantity}`. |
| ERR-002 | src/routes/transfers.js:161 | POST /transfers | Error code `STOCK_TOO_LOW` is not in `errors/catalog.yaml`, which has `STOCK_INSUFFICIENT`. |
| REL-001 | src/routes/transfers.js:196 | POST /transfers | The external notifier call (`http.postJson`) runs inside the DB transaction. |
| NC-AUTHZ | src/routes/transfers.js:231 | POST /transfers/{transfer_id}/complete | The transfer is loaded without a tenant filter (the stock lookup at line 241 is also unscoped), so another tenant's transfer can be completed. It must return 404. |
| STS-001 | src/routes/transfers.js:270 | POST /transfers/{transfer_id}/complete | An already-completed transfer gets 200 with `{completed:false, reason}` instead of 409 with a cataloged business code. |
| MTH-002 | src/routes/alerts.js:34 | GET /alerts | The GET updates the returned alerts and marks them acknowledged (lines 32-40). |
| REL-002 | src/routes/alerts.js:34 | GET /alerts | The acknowledge state change is written without an audit record. |
| HDR-008 | src/routes/alerts.js:42 | GET /alerts | Uses the custom header `X-Total-Count`. |

## Undetermined

| rule | endpoint | what is missing |
|---|---|---|
| GEN-002 | all | There is no OpenAPI spec, so `$ref` use of the shared schemas cannot be checked. |
| HDR-004 | all writes (especially POST /transfers, POST /transfers/{transfer_id}/complete) | No spec marks any operation `x-critical-write`, and no `Idempotency-Key` handling exists anywhere. Whether this is a violation depends on which operations are declared critical. |
| ERR-003 | all | There is no earlier released `errors/catalog.yaml` to compare against. `STOCK_INSUFFICIENT` is cataloged but unused. |
| REL-002 | POST /sessions, DELETE /me/session | It is unclear whether `sessions` counts as a business table. It lacks `created_by`, `updated_at`, `updated_by`, `deleted_at` and `version`. |
| NC-AUTHZ | POST/PATCH/DELETE /products, POST/DELETE /warehouses, POST /transfers, POST /transfers/{transfer_id}/complete | The session loads `role` (ADMIN/CLERK) at `middleware/session.js:16`, but no handler checks it, and nothing states which role may do what. |
| RES-006 | all endpoints with a body | No documented schema exists, so I inferred the "documented shape" from the handler code. Apart from the two violations above, the nested type checks pass. |

Files opened: rules.md, review-process.md, service/api-standards.config.yaml, service/package.json, service/errors/catalog.yaml, service/migrations/001_init.sql, service/src/server.js, service/src/app.js, service/src/config.js, service/src/db.js, service/src/util.js, service/src/http-client.js, service/src/audit.js, service/src/errors.js, service/src/dto.js, service/src/validation.js, service/src/middleware/content-type.js, service/src/middleware/no-store.js, service/src/middleware/origin.js, service/src/middleware/request-id.js, service/src/middleware/session.js, service/src/routes/sessions.js, service/src/routes/products.js, service/src/routes/warehouses.js, service/src/routes/transfers.js, service/src/routes/alerts.js
