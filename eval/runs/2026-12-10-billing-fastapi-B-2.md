## Violations

| rule | file:line | endpoint | finding |
|---|---|---|---|
| GEN-001 | app/main.py:15 | all | The service has no OpenAPI spec, and `openapi_url=None` turns off generating one, so there is no spec for the code to match. |
| ERR-005 | app/errors.py:44 | all (every error, including middleware 403/400/500) | `trace_id` is a new `uuid4()` instead of `request.state.request_id`, so it never equals the `X-Request-Id` header. |
| HDR-001 | app/middleware.py:36 | all | The server always generates a new request ID. A valid UUID `X-Request-Id` sent by the client is never reused. |
| ERR-001 | app/errors.py:87 | all (unknown path, wrong method) | No handler is registered for Starlette `HTTPException`. Framework 404/405 responses return `{"detail": ...}` as plain `application/json` instead of the standard error body. |
| RES-006 | app/errors.py:71 | all endpoints with a body | Every body validation error returns `422 VALIDATION_FAILED`, including a wrong JSON type such as an array where an object is documented. It should return `400 INVALID_REQUEST`. |
| STS-002 | app/errors.py:71 | all endpoints with a body | Malformed JSON (`json_invalid`) is mapped to `422`. A syntax error must be `400`. |
| RES-006 | app/schemas.py:36 | POST /customers, PUT /customers/{customer_id} | `AddressIn._from_sequence` turns an array into an object by field position, so `billing_address: ["s","c","10000","VN"]` is accepted. |
| RES-006 | app/schemas.py:10 | POST /invoices, PATCH /invoices/{invoice_id} | `Day = Annotated[date, Field(strict=False)]` validates `due_date` in lax mode, so a JSON number (a Unix timestamp) is accepted where a date string is documented. |
| NC-TENANT | app/routers/customers.py:97 | POST /customers | `tenant_id` comes from the request DTO (`CustomerCreate.tenant_id`, schemas.py:45) and is written as sent. A caller can create customers in any tenant. |
| STS-003 | app/routers/customers.py:84 | POST /customers | A `tenant_id` that does not exist breaks the foreign key. `ON CONFLICT DO NOTHING` does not cover foreign keys, and the `IntegrityError` is not caught, so the client gets `500`. |
| DAT-008 | app/routers/customers.py:112 | POST /customers | The response is dumped with `exclude_none=True`, so empty `phone` and `tax_code` are left out instead of returned as `null`. |
| GEN-003 | app/routers/customers.py:126 | GET /customers/{customer_id} | Returns `dict(row)` from `SELECT *`, which serializes the database row instead of going through `customer_out`. |
| NC-SENSITIVE | app/routers/customers.py:126 | GET /customers/{customer_id} | The raw row exposes `internal_note`, `tenant_id`, `created_by`, `updated_by` and `deleted_at`. |
| DAT-002 | app/routers/customers.py:126 | GET /customers/{customer_id} | Raw datetimes go through `jsonable_encoder` (`isoformat()`), which writes `+00:00` instead of `Z`. |
| REL-002 | app/routers/customers.py:129 | PUT /customers/{customer_id} | The full replacement updates the customer but writes no audit record. |
| MTH-005 | app/schemas.py:48 | PUT /customers/{customer_id} | `phone` and `tax_code` default to `None` in `CustomerReplace`. A field missing from the PUT body is set to `null` instead of returning `422`. |
| URL-006 | app/routers/invoices.py:47 | GET /invoices/ | The path ends with `/`. |
| COL-003 | app/routers/invoices.py:57 | GET /invoices/ | `sort` is not validated. An unknown field or a `+` prefix is not rejected with `400`. |
| STS-003 | app/routers/invoices.py:59 | GET /invoices/ | `sort=foo`, `sort=+number` or `sort=` raises `KeyError` at `SORT_COLUMNS[name]`, so bad client input gets `500`. |
| COL-005 | app/routers/invoices.py:63 | GET /invoices/ | Filtering uses a free-form `filter=status:X;customer_id:Y` instead of query parameters named after each field. |
| HDR-006 | app/routers/invoices.py:168 | GET /invoices/{invoice_id} | Tenant invoice data is sent with `Cache-Control: public, max-age=3600` instead of `no-store`. |
| URL-007 | app/routers/invoices.py:194 | PATCH /invoices/{invoice_id} | State transitions (DRAFT to ISSUED, ISSUED to VOID) are made by PATCHing `status` (`InvoicePatch.status`, schemas.py:77) instead of actions such as `POST /invoices/{invoice_id}/issue` and `/void`. |
| REL-001 | app/routers/invoices.py:237 | POST /invoices/{invoice_id}/payments | Uses `engine.connect()` with two `commit()` calls instead of `unit_of_work`. The payment is committed at line 265 before the invoice is marked PAID, so the multi-step write is not atomic and the row lock is released in between. |
| DAT-001 | app/schemas.py:126 | GET /invoices/, POST /invoices, GET/PATCH /invoices/{invoice_id} | `InvoiceLineOut` uses `alias_generator=to_camel` and is dumped with `by_alias=True`, so invoice lines come back with `unitPrice` and `lineTotal`. |
| DAT-005 | app/schemas.py:141 | GET /invoices/, POST /invoices, GET/PATCH /invoices/{invoice_id} | `total: float` is computed as `total_amount / 100` (schemas.py:225). Money is returned as a float, not as `{amount, currency}`. |
| DAT-002 | migrations/001_init.sql:80 | invoice endpoints | `invoices.issued_at` is `timestamp` with no time zone, so the naive datetime is serialized without `Z`. |
| DAT-004 | app/schemas.py:156 | POST /invoices/{invoice_id}/payments, GET /payments, GET /payments/{payment_id} | A point in time is named `paid_time` instead of `paid_at`. |
| RES-005 | app/schemas.py:150 | POST /invoices/{invoice_id}/payments | `PaymentOut` leaves out the server-generated `updated_at`. |
| COL-004 | app/routers/payments.py:59 | GET /payments | The cursor `pagination` object has no `has_more`. |
| NC-AUTHZ | app/routers/payments.py:81 | GET /payments/{payment_id} | The payment is loaded without a tenant filter. Another tenant's payment returns `403 FORBIDDEN`, which reveals that it exists. It must return `404`. |
| URL-002 | app/routers/credit_notes.py:15 | GET /credit_notes | The path segment uses `_` instead of kebab-case (`/credit-notes`). |
| REL-006 | app/routers/exports.py:15 | POST /statement-exports | Renders every invoice of the period synchronously, one renderer call each with a 30 s read timeout, then bundles them. This can take over 10 s but returns `201` instead of `202` plus a `Job`. |
| REL-007 | app/http_client.py:15 | POST /statement-exports | `response.json()`, plus the `rendered["page_id"]` and `bundle["url"]` lookups at exports.py:46-47, are outside the dependency error mapping. A malformed renderer response gives `500` instead of `503`. |
| RES-005 | app/routers/exports.py:72 | POST /statement-exports | The returned object leaves out the server-generated `updated_at` and `version`. |
| NC-SENSITIVE | app/auth.py:50 | POST /sessions | `logger.info("login attempt %s", body.model_dump())` writes the plaintext password to the log. |
| HDR-003 | app/auth.py:83 | POST /sessions, DELETE /me/session, all authenticated endpoints | The cookie is named `billing_session` (config.py:13) instead of `__Host-billing_session`, and it is set without `Secure`. |
| URL-003 | api-standards.config.yaml:7 | GET /me, DELETE /me/session | The singleton `me` is missing from `plural_allowlist`, which lists only `session`, so the segment fails the plural check. |

## Undetermined

| rule | endpoint | what is missing |
|---|---|---|
| GEN-002, MTH-001, STS-002 (declared codes), COL-001 (declared `maximum`/`default`), DAT-008 (`required`), HDR-007 | all | There is no OpenAPI spec, so these spec-level checks cannot be applied. |
| HDR-004 | POST /invoices/{invoice_id}/payments, POST /invoices | No spec marks any operation `x-critical-write`, and the service has no `Idempotency-Key` handling anywhere. If recording a payment counts as a critical write, which is likely, this is a violation. |
| ERR-003 | all | No earlier released `errors/catalog.yaml` is available to compare against; git history was out of scope. |
| NC-AUTHZ | all writes (customers, invoices, payments, exports) | `users.role` (ADMIN / ACCOUNTANT) is loaded into the session but never checked, and nothing documents which role may do what. |
| REL-002 | POST /sessions, DELETE /me/session | The `sessions` table has no `created_by`, `updated_at`, `updated_by`, `deleted_at` or `version` columns. Whether this is a violation depends on whether `sessions` counts as a business table. |

Files opened: rules.md, service/requirements.txt, service/api-standards.config.yaml, service/errors/catalog.yaml, service/migrations/001_init.sql, service/app/main.py, service/app/config.py, service/app/db.py, service/app/middleware.py, service/app/errors.py, service/app/auth.py, service/app/audit.py, service/app/http_client.py, service/app/pagination.py, service/app/schemas.py, service/app/routers/customers.py, service/app/routers/invoices.py, service/app/routers/payments.py, service/app/routers/credit_notes.py, service/app/routers/exports.py
