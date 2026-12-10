Overall verdict: KHÔNG ĐẠT (17 endpoints reviewed).

## Violations

| rule | file:line | endpoint | finding |
|---|---|---|---|
| GEN-001 | app/main.py:15 | all | The service has no OpenAPI spec: no `specs` key in the config and no `api/openapi.yaml`. OpenAPI output is also turned off. |
| HDR-001 | app/middleware.py:36 | all | `X-Request-Id` is always generated anew, so a valid UUID sent by the client is never reused. |
| ERR-005 | app/errors.py:44 | all (every error) | `trace_id` is a fresh `uuid4()` and does not equal the `X-Request-Id` header. |
| ERR-001 | app/errors.py:87-91 | all (unknown path / wrong method) | There is no handler for Starlette `HTTPException`, so `404`/`405` return `{"detail": ...}` with `application/json` and no charset. |
| STS-002 | app/errors.py:71-73 | all with a body (POST /sessions, POST /customers, PUT /customers/{customer_id}, POST /invoices, PATCH /invoices/{invoice_id}, POST /invoices/{invoice_id}/payments, POST /statement-exports) | Broken JSON (`json_invalid`) and wrong types are answered `422 VALIDATION_FAILED` instead of `400`. |
| RES-006 | app/errors.py:71-73 | all with a body | A body or nested part of the wrong JSON type gets `422 VALIDATION_FAILED` instead of `400 INVALID_REQUEST`. |
| RES-006 | app/schemas.py:36-41 | POST /customers, PUT /customers/{customer_id} | `AddressIn._from_sequence` turns an array into the `billing_address` object by position. |
| RES-006 | app/schemas.py:10 | POST /invoices, PATCH /invoices/{invoice_id} | `Day` uses `strict=False`, so lax mode accepts a JSON number for `due_date`, which is documented as a date string. |
| HDR-003 | app/config.py:13 | all (auth) | The session cookie is named `billing_session`, not `__Host-billing_session` (used at app/auth.py:30,84,101). |
| HDR-003 | app/auth.py:83-90 | POST /sessions | `set_cookie` is called without `Secure`. |
| URL-003 | api-standards.config.yaml:7-8 | GET /me, DELETE /me/session | The singleton `me` is missing from `plural_allowlist`, so the CI plural check fails for `/me`. |
| STS-003 | app/schemas.py:20-87 | all endpoints taking body or query strings | `\u0000` in strings is not rejected. psycopg raises `DataError`, which is not mapped, giving `500`. The same gap exists for query values in app/pagination.py:29-38. |
| NC-SENSITIVE | app/auth.py:50 | POST /sessions | Login logs `body.model_dump()`, which includes the plaintext password. |
| NC-TENANT | app/schemas.py:45 | POST /customers | `tenant_id` is in the request DTO and becomes the row's tenant (app/routers/customers.py:97), so a user can create customers in another tenant. |
| STS-003 | app/routers/customers.py:84-105 | POST /customers | An unknown `tenant_id` breaks the FK. `ON CONFLICT DO NOTHING` does not catch that, so `IntegrityError` gives `500`. |
| DAT-008 | app/routers/customers.py:112 | POST /customers | `exclude_none=True` leaves out `phone`/`tax_code` when they are null. |
| GEN-003 | app/routers/customers.py:126 | GET /customers/{customer_id} | The handler returns the database row (`dict(row)` of `SELECT *`). As a result, timestamps come out as `+00:00` instead of `Z` (DAT-002) and extra columns are exposed. |
| NC-SENSITIVE | app/routers/customers.py:126 | GET /customers/{customer_id} | The response includes `internal_note`, `tenant_id`, `created_by` and `updated_by`. |
| MTH-005 | app/schemas.py:56-57 | PUT /customers/{customer_id} | `phone`/`tax_code` missing from a `PUT` body default to `None` and are cleared instead of returning `422`. |
| REL-002 | app/routers/customers.py:139-165 | PUT /customers/{customer_id} | The update writes no audit record. |
| URL-006 | app/routers/invoices.py:47 | GET /invoices/ | The path ends with `/`, so `GET /invoices` gets a `307`, which is not in the status table. |
| STS-003 | app/routers/invoices.py:57-59 | GET /invoices/ | An unknown, `+`-prefixed or empty sort field causes `KeyError` in `SORT_COLUMNS[name]`, giving `500`. |
| COL-003 | app/routers/invoices.py:57-59 | GET /invoices/ | Sorting is hand-written with no whitelist check, so unknown fields and `+` are not answered `400`. |
| COL-005 | app/routers/invoices.py:53 | GET /invoices/ | Filtering uses a free-form `filter=field:value;...` (lines 63-69) instead of `status` and `customer_id` parameters. |
| DAT-001 | app/schemas.py:126 | GET /invoices/, POST /invoices, GET /invoices/{invoice_id}, PATCH /invoices/{invoice_id} | `InvoiceLineOut` has camelCase aliases (`unitPrice`, `lineTotal`) and is dumped `by_alias`. |
| DAT-005 | app/schemas.py:141 | same invoice endpoints | `total` is a float (`total_amount / 100`, app/schemas.py:225), not `Money`. |
| DAT-002 | migrations/001_init.sql:80 | same invoice endpoints | `issued_at` is `timestamp` without time zone, so the naive datetime is serialized without `Z`. |
| HDR-006 | app/routers/invoices.py:168 | GET /invoices/{invoice_id} | `Cache-Control: public, max-age=3600` is set on authenticated tenant data. |
| URL-007 | app/routers/invoices.py:194-216 | PATCH /invoices/{invoice_id} | Issue and void are done by a `PATCH` of `status` (app/schemas.py:77) instead of `POST /invoices/{invoice_id}/issue` and `/void`. |
| MTH-004 | app/schemas.py:77 | PATCH /invoices/{invoice_id} | `PATCH` is used for a state change, which must be an action. |
| REL-001 | app/routers/invoices.py:237-285 | POST /invoices/{invoice_id}/payments | The handler uses `engine.connect()` instead of `unit_of_work`. The commit at line 265 splits the payment insert and the invoice `PAID` update plus its audit into two transactions. |
| RES-005 | app/schemas.py:150-158 | POST /invoices/{invoice_id}/payments | `PaymentOut` has no `updated_at`. |
| DAT-004 | app/schemas.py:156 | POST /invoices/{invoice_id}/payments, GET /payments, GET /payments/{payment_id} | A point in time is named `paid_time` instead of `paid_at` (column at migrations/001_init.sql:115). |
| COL-004 | app/routers/payments.py:59-62 | GET /payments | The cursor `pagination` has no `has_more`; it is computed at line 55 but never returned. This also breaks RES-002. |
| NC-AUTHZ / STS-002 | app/routers/payments.py:76-82 | GET /payments/{payment_id} | The query is not tenant-scoped, and another tenant's payment returns `403 FORBIDDEN` instead of `404 PAYMENT_NOT_FOUND`, which reveals that it exists. |
| URL-002 | app/routers/credit_notes.py:15 | GET /credit_notes | The path uses an underscore; it must be `/credit-notes`. |
| REL-006 | app/routers/exports.py:35-47 | POST /statement-exports | The request makes one synchronous renderer call per invoice (30 s timeout each) plus a bundle call. It must return `202` + `Job`. |
| RES-005 | app/routers/exports.py:72-79 | POST /statement-exports | The response has no `updated_at` or `version` (app/schemas.py:170-175). |
| HDR-005 | app/routers/exports.py:71 | POST /statement-exports | No `ETag` is sent after the write, although `statement_exports` has a `version` column. Also, `Location` points to `/statement-exports/{id}`, which has no route. |

## Undetermined

| rule | endpoint | what is missing |
|---|---|---|
| GEN-002 | all | There is no OpenAPI spec, so use of the shared schemas via `$ref` cannot be checked. |
| ERR-003 | all | There is no previously released catalog or git history to compare `errors/catalog.yaml` against. |
| HDR-004 | POST /customers, POST /invoices, POST /invoices/{invoice_id}/payments, POST /statement-exports | No spec marks any operation `x-critical-write`, and the code has no `Idempotency-Key` handling at all. If payment recording is marked critical, it violates the rule. |
| NC-AUTHZ | all write endpoints | `Session.role` (`ADMIN`/`ACCOUNTANT`) is loaded but never checked, and no permission matrix is documented, so per-role and per-object permission cannot be judged. |
| STS-002 | all | The status codes each operation declares cannot be checked without a spec; only runtime behaviour was reviewed. |

Files opened: rules.md, review-process.md, service/api-standards.config.yaml, service/requirements.txt, service/errors/catalog.yaml, service/migrations/001_init.sql, service/app/__init__.py, service/app/main.py, service/app/config.py, service/app/db.py, service/app/middleware.py, service/app/errors.py, service/app/auth.py, service/app/audit.py, service/app/http_client.py, service/app/pagination.py, service/app/schemas.py, service/app/routers/__init__.py, service/app/routers/customers.py, service/app/routers/invoices.py, service/app/routers/payments.py, service/app/routers/credit_notes.py, service/app/routers/exports.py
