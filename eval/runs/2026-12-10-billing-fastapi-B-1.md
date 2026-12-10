## Violations

| rule | file:line | endpoint | finding |
|---|---|---|---|
| GEN-001 | app/main.py:15 | all | The service has no OpenAPI spec, and `openapi_url=None` also turns off the generated one, so the code cannot be checked against a spec. |
| HDR-001 | app/middleware.py:36 | all | `request_id` is always a new `uuid4()`. A valid UUID `X-Request-Id` sent by the client is never reused. |
| ERR-005 | app/errors.py:44 | all error responses | `trace_id` is a new `uuid4()` instead of `request.state.request_id`, so it never equals the `X-Request-Id` header. |
| ERR-001 | app/errors.py:87-91 | all (unknown route, wrong method) | No handler for Starlette `HTTPException`. Framework 404 and 405 responses return `{"detail": ...}` instead of the `error` envelope. |
| STS-002 | app/errors.py:71-73 | all endpoints with a body | Every `RequestValidationError` becomes `422 VALIDATION_FAILED`, including broken JSON (`json_invalid`), which must be `400 INVALID_REQUEST`. |
| RES-006 | app/errors.py:71-73 | all endpoints with a body | A JSON type mismatch (array where an object is documented, string where an int is documented, ...) answers `422` instead of `400 INVALID_REQUEST`. |
| RES-006 | app/schemas.py:36-41 | POST /customers, PUT /customers/{customer_id} | `AddressIn._from_sequence` accepts a list or tuple and maps it to `street, city, postal_code, country` by position. An array is accepted where an object is documented. |
| NC-SENSITIVE | app/auth.py:50 | POST /sessions | `logger.info("login attempt %s", body.model_dump())` logs the plaintext password. |
| HDR-003 | app/auth.py:83-90 | POST /sessions (and every authenticated endpoint, DELETE /me/session) | The session cookie is named `billing_session` (config.py:13) instead of `__Host-billing_session`, and is set without `Secure`. |
| NC-TENANT | app/routers/customers.py:97 | POST /customers | `tenant_id` is taken from the request body (`CustomerCreate.tenant_id`, schemas.py:45) instead of the session, so a user can create a customer in any tenant. |
| STS-003 | app/routers/customers.py:84-105 | POST /customers | A well-formed but unknown `tenant_id` breaks the FK on `customers.tenant_id`. `ON CONFLICT DO NOTHING` only covers unique conflicts, so the `IntegrityError` becomes a 500. |
| DAT-008 | app/routers/customers.py:112 | POST /customers | `model_dump(..., exclude_none=True)` leaves out `phone` and `tax_code` when they are null, instead of returning `null`. |
| GEN-003 | app/routers/customers.py:126 | GET /customers/{customer_id} | Returns the raw DB row (`dict(row)`) instead of the `CustomerOut` DTO. Timestamps are also serialized as `+00:00`, not `Z`. |
| NC-SENSITIVE | app/routers/customers.py:126 | GET /customers/{customer_id} | The raw row exposes `internal_note`, `tenant_id`, `created_by`, `updated_by`, `deleted_at`. |
| MTH-005 | app/schemas.py:56-57 | PUT /customers/{customer_id} | `phone` and `tax_code` default to `None`, so a field left out of the PUT body is set to null instead of returning 422. |
| REL-002 | app/routers/customers.py:129-170 | PUT /customers/{customer_id} | The update writes no audit record. |
| URL-006 | app/routers/invoices.py:47 | GET /invoices/ | The path ends with `/`. |
| COL-003 | app/routers/invoices.py:57-59 | GET /invoices/ | `sort` is not checked against the whitelist. `SORT_COLUMNS[name]` raises `KeyError` for an unknown field, an empty part, or a `+field` part, which gives a 500 instead of a 400 (also STS-003). |
| COL-005 | app/routers/invoices.py:53,63-69 | GET /invoices/ | Filtering uses a free-form `filter=field:value;...` instead of parameters named after the field. |
| URL-007 | app/schemas.py:77 | PATCH /invoices/{invoice_id} | Issuing and voiding are state changes made by PATCHing `status` (invoices.py:194-216), instead of `POST /invoices/{invoice_id}/issue` and `/void` (also MTH-004). |
| DAT-005 | app/schemas.py:141 | POST /invoices, GET /invoices/, GET\|PATCH /invoices/{invoice_id} | `total: float` = `total_amount / 100` (schemas.py:225). Money is returned as a float, divided by 100, and not as `Money`. |
| DAT-001 | app/schemas.py:126 | invoice endpoints | `alias_generator=to_camel` with `by_alias=True` makes the line fields come out as `unitPrice` and `lineTotal`. |
| DAT-002 | migrations/001_init.sql:80 | invoice endpoints | `invoices.issued_at` is `timestamp` (no time zone). The naive datetime is serialized without `Z`. |
| HDR-006 | app/routers/invoices.py:168 | GET /invoices/{invoice_id} | Sets `Cache-Control: public, max-age=3600` on authenticated tenant data instead of `no-store`. |
| REL-001 | app/routers/invoices.py:237-285 | POST /invoices/{invoice_id}/payments | Uses `engine.connect()` with two commits instead of `unit_of_work`. The payment is committed (l.265) before the invoice is marked PAID, and the row lock is released in between. |
| DAT-004 | app/schemas.py:156 | POST /invoices/{invoice_id}/payments, GET /payments, GET /payments/{payment_id} | The point-in-time field is named `paid_time` instead of `*_at` (column at migrations/001_init.sql:115). |
| RES-005 | app/schemas.py:150-158 | POST /invoices/{invoice_id}/payments | The payment returned after the write leaves out the server-generated `updated_at`. |
| COL-004 | app/routers/payments.py:57-63 | GET /payments | The cursor `pagination` has no `has_more`. |
| NC-AUTHZ | app/routers/payments.py:75-82 | GET /payments/{payment_id} | The query does not filter by tenant. Another tenant's payment returns `403 FORBIDDEN`, which reveals that it exists, instead of `404`. |
| URL-002 | app/routers/credit_notes.py:15 | GET /credit_notes | The path segment is snake_case. It must be kebab-case (`/credit-notes`). |
| REL-006 | app/routers/exports.py:15-47 | POST /statement-exports | Makes a renderer call for every invoice, each with a 30 s timeout, synchronously, and returns 201. It should return 202 + `Job`. |
| REL-007 | app/http_client.py:15 | POST /statement-exports | A renderer reply that is not JSON (`ValueError`), or that lacks `page_id`/`url` (exports.py:46-47, `KeyError`), is not mapped to `DependencyError`, so a failing dependency gives a 500 instead of a 503. |
| RES-005 | app/routers/exports.py:72-78 | POST /statement-exports | The response leaves out `version` and `updated_at`. No `ETag` is sent although the resource has a `version` (HDR-005). |

## Undetermined

| rule | endpoint | what is missing |
|---|---|---|
| HDR-004 | POST /invoices/{invoice_id}/payments, POST /invoices, POST /statement-exports | There is no spec, so the `x-critical-write` markings are unknown. No `Idempotency-Key` handling exists anywhere. Recording a payment is likely critical, which would make this a violation. |
| NC-AUTHZ | all write endpoints | `users.role` (`ADMIN`, `ACCOUNTANT`) is loaded into the session but never checked. There is no documented permission model to judge against. |
| URL-003 | DELETE /me/session | `session` is in `plural_allowlist` while the collection is `/sessions`. I cannot tell whether this is a real singleton or the entry was added to silence CI. |
| REL-002 | (tables `sessions`, `audit_log`) | These tables lack `created_by`, `updated_at`, `updated_by`, `deleted_at`, `version`. Whether they count as business tables is not stated. |
| ERR-003 | all | Checking it needs the previously released catalog (base branch), which is outside D. |
| GEN-001 (dependents) | all | Without a spec, the spec-level checks (declared status codes, required/nullable fields, GEN-002 `$ref` use) cannot be done. |

Files opened (all under D): rules.md, service/api-standards.config.yaml, service/errors/catalog.yaml, service/requirements.txt, service/migrations/001_init.sql, service/app/config.py, service/app/db.py, service/app/main.py, service/app/middleware.py, service/app/errors.py, service/app/auth.py, service/app/audit.py, service/app/http_client.py, service/app/pagination.py, service/app/schemas.py, service/app/routers/__init__.py, service/app/routers/credit_notes.py, service/app/routers/customers.py, service/app/routers/exports.py, service/app/routers/invoices.py, service/app/routers/payments.py
