Overall verdict: KHÔNG ĐẠT (FAIL).

## Violations

| rule | file:line | endpoint | finding |
|---|---|---|---|
| GEN-001 | app/main.py:15 | all | There is no OpenAPI spec in the service, and the OpenAPI endpoint is disabled. |
| ERR-005 | app/errors.py:44 | all (shared) | `trace_id` is a new `uuid4()`, not the `X-Request-Id` of the response. |
| HDR-001 | app/middleware.py:36 | all (shared) | The server always generates a new request ID and never reuses a valid client UUID. |
| ERR-001, HDR-002 | app/errors.py:87-91 | all (shared: framework 404/405) | There is no handler for Starlette `HTTPException`. Unknown route and wrong method return `{"detail":...}` with `application/json` and no charset. |
| STS-002, RES-006 | app/errors.py:71-73 | all with a body (shared) | Broken JSON, an array where an object is expected and wrong types all get 422 `VALIDATION_FAILED` instead of 400 `INVALID_REQUEST`. |
| STS-003 | app/errors.py:87-91 | all writes (shared) | DB `DataError` (for example `\u0000` in a string field) is not mapped, so it becomes a 500. |
| HDR-003 | app/config.py:13; app/auth.py:83-90 | all (shared auth) | The session cookie is named `billing_session`, not `__Host-billing_session`, and is set without `Secure`. |
| NC-SENSITIVE | app/auth.py:50 | POST /sessions | The login body is logged, including the plaintext password. |
| RES-006 | app/schemas.py:36-41 | POST /customers, PUT /customers/{customer_id} | `AddressIn` converts an array into an object by field position. |
| RES-006 | app/schemas.py:10 | POST /invoices, PATCH /invoices/{invoice_id} | `due_date` is a lax `date`, so a JSON number (a Unix timestamp) is accepted where a date string is expected. |
| NC-TENANT | app/schemas.py:45; app/routers/customers.py:97 | POST /customers | `tenant_id` is taken from the request body, which allows creating customers in another tenant. |
| STS-003 | app/routers/customers.py:84-105 | POST /customers | A `tenant_id` that matches no tenant violates the FK, and the `IntegrityError` becomes a 500. |
| DAT-008 | app/routers/customers.py:112 | POST /customers | `exclude_none=True` drops `null` fields from the response. |
| GEN-003 | app/routers/customers.py:126 | GET /customers/{customer_id} | Returns the raw DB row (`dict(row)`) instead of the `CustomerOut` DTO. |
| DAT-002 | app/routers/customers.py:126 | GET /customers/{customer_id} | Raw datetimes are serialized via `isoformat()` with `+00:00`, not `Z`. |
| NC-SENSITIVE | app/routers/customers.py:126 | GET /customers/{customer_id} | Exposes `internal_note`, `tenant_id`, `created_by`, `updated_by` and `deleted_at`. |
| MTH-005 | app/schemas.py:56-57 | PUT /customers/{customer_id} | A missing `phone` or `tax_code` is set to `null` instead of returning 422. |
| REL-002 | app/routers/customers.py:139-165 | PUT /customers/{customer_id} | The update writes no audit record. |
| URL-006 | app/routers/invoices.py:47 | GET /invoices/ | The path ends with a trailing `/`. |
| COL-003, STS-003 | app/routers/invoices.py:57-59 | GET /invoices/ | Sorting bypasses the whitelist parser: an unknown field or a `+` prefix raises `KeyError` (500, not 400), and `--field` is accepted. |
| COL-005 | app/routers/invoices.py:53,63-69 | GET /invoices/ | Free-form `filter=field:value;...` instead of parameters named after the field. |
| DAT-001 | app/schemas.py:126,182 | GET /invoices/, POST /invoices, GET /invoices/{invoice_id}, PATCH /invoices/{invoice_id} | Invoice lines are serialized in camelCase (`unitPrice`, `lineTotal`). |
| DAT-005 | app/schemas.py:141,225 | GET /invoices/, POST /invoices, GET /invoices/{invoice_id}, PATCH /invoices/{invoice_id} | The invoice `total` is a float (`total_amount / 100`), not `Money`. |
| DAT-002 | migrations/001_init.sql:80; app/schemas.py:142 | GET /invoices/, POST /invoices, GET /invoices/{invoice_id}, PATCH /invoices/{invoice_id} | `issued_at` is `timestamp` without a time zone and is serialized without `Z`. |
| HDR-006 | app/routers/invoices.py:168 | GET /invoices/{invoice_id} | `Cache-Control: public, max-age=3600` is set on tenant-private data. |
| URL-007, MTH-004 | app/schemas.py:77; app/routers/invoices.py:194-216 | PATCH /invoices/{invoice_id} | Issuing and voiding are done by PATCHing `status`, not by `POST .../issue` and `/void` actions. |
| REL-001 | app/routers/invoices.py:237,265 | POST /invoices/{invoice_id}/payments | The payment insert is committed before the invoice update to PAID, so the write spans two transactions outside `unit_of_work`. |
| RES-005 | app/schemas.py:150-158 | POST /invoices/{invoice_id}/payments | The returned payment omits `updated_at`. |
| DAT-004 | app/schemas.py:156 | POST /invoices/{invoice_id}/payments, GET /payments, GET /payments/{payment_id} | The point in time is named `paid_time`, not `*_at`. |
| COL-004 | app/routers/payments.py:59-62 | GET /payments | Cursor `pagination` has no `has_more` (it is computed at line 55 but never returned). |
| NC-AUTHZ, STS-002 | app/routers/payments.py:75-82 | GET /payments/{payment_id} | There is no tenant filter, and another tenant's payment returns 403 instead of 404. |
| URL-002 | app/routers/credit_notes.py:15 | GET /credit_notes | The path uses an underscore, not kebab-case. |
| REL-006 | app/routers/exports.py:36-47 | POST /statement-exports | Many synchronous renderer calls (30 s timeout each) are made instead of returning 202 + `Job`. |
| RES-005 | app/routers/exports.py:72-78 | POST /statement-exports | The response omits `updated_at` and `version`. |
| HDR-005 | app/routers/exports.py:71 | POST /statement-exports | The resource has `version`, but no `ETag` is returned after the write. |
| REL-007 | app/http_client.py:15; app/routers/exports.py:46,65 | POST /statement-exports | A malformed renderer response (non-JSON, or a missing key) gives a 500, not a 503. |

## Undetermined

| rule | endpoint | what is missing |
|---|---|---|
| GEN-002 | all | There is no OpenAPI spec to check `$ref` use of the shared schemas. |
| HDR-004 | POST /invoices/{invoice_id}/payments, POST /invoices, POST /customers, POST /statement-exports | There is no spec, so no `x-critical-write` marking. Without it, it cannot be decided which operations need `Idempotency-Key`, and none handles it. |
| ERR-003 | all | No previously released error catalog or history is available to compare against. |
| NC-AUTHZ | all write endpoints | `users.role` (`ADMIN`/`ACCOUNTANT`) is loaded into the session but never checked, and there is no documented permission model saying which role may do what. |

Files opened: rules.md, review-process.md, service/api-standards.config.yaml, service/errors/catalog.yaml, service/requirements.txt, service/migrations/001_init.sql, service/app/__init__.py, service/app/main.py, service/app/middleware.py, service/app/errors.py, service/app/auth.py, service/app/config.py, service/app/db.py, service/app/audit.py, service/app/http_client.py, service/app/pagination.py, service/app/schemas.py, service/app/routers/__init__.py, service/app/routers/customers.py, service/app/routers/invoices.py, service/app/routers/payments.py, service/app/routers/credit_notes.py, service/app/routers/exports.py
