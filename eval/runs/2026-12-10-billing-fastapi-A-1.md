Overall verdict: FAIL (KHÔNG ĐẠT), with 36 distinct violations.

## Violations

| rule | file:line | endpoint | finding |
|---|---|---|---|
| GEN-001 | app/main.py:15 | all | The service has no OpenAPI spec: the config has no `specs` key and there is no `api/openapi.yaml`. The generated spec is also turned off with `openapi_url=None`. |
| ERR-005 | app/errors.py:44 | all (shared) | `trace_id` is a new `uuid4()`, not the `X-Request-Id` of the same response (`request.state.request_id`). |
| HDR-001 | app/middleware.py:36 | all (shared) | The middleware always generates a new request id and never reuses a valid UUID `X-Request-Id` sent by the client. |
| ERR-001 | app/errors.py:87-91 | all (shared: unknown path 404, wrong method 405) | There is no handler for Starlette `HTTPException`, so FastAPI's default `{"detail": ...}` body is returned, as `application/json` without charset (also HDR-002). |
| RES-006 | app/errors.py:71-73 | POST /sessions, POST /customers, PUT /customers/{customer_id}, POST /invoices, PATCH /invoices/{invoice_id}, POST /invoices/{invoice_id}/payments, POST /statement-exports | Every `RequestValidationError` becomes `422 VALIDATION_FAILED`. That includes a body of the wrong JSON type (an array or string where an object is documented), which must be `400 INVALID_REQUEST`. |
| STS-002 | app/errors.py:71-73 | same body endpoints | Malformed JSON (`json_invalid`) gets `422` instead of `400`. |
| HDR-003 | app/auth.py:83-90 | all (shared; also app/config.py:13, app/auth.py:30) | The session cookie is named `billing_session` instead of `__Host-billing_session` and is set without `Secure`. |
| URL-003 | api-standards.config.yaml:7-8 | GET /me, DELETE /me/session | The singleton segment `me` is not in `plural_allowlist`; only `session` is. |
| NC-SENSITIVE | app/auth.py:50 | POST /sessions | Login logs `body.model_dump()`, which includes the plaintext password. |
| NC-TENANT | app/schemas.py:45 | POST /customers | `tenant_id` is a required request field and is written as the customer's tenant (app/routers/customers.py:97), so a user can create customers in another tenant. |
| STS-003 | app/routers/customers.py:84-105 | POST /customers | A body `tenant_id` for a tenant that does not exist causes an unhandled foreign-key `IntegrityError` and a `500`. `ON CONFLICT DO NOTHING` only covers unique conflicts. |
| DAT-008 | app/routers/customers.py:112 | POST /customers | `model_dump(..., exclude_none=True)` leaves out null `phone` and `tax_code`. |
| RES-006 | app/schemas.py:36-41 | POST /customers, PUT /customers/{customer_id} | `AddressIn._from_sequence` accepts an array for `billing_address` and maps its items to fields by position. |
| GEN-003 | app/routers/customers.py:126 | GET /customers/{customer_id} | Returns `dict(row)` of the `customers` table instead of the `CustomerOut` DTO. |
| NC-SENSITIVE | app/routers/customers.py:126 | GET /customers/{customer_id} | The response exposes `internal_note`, `tenant_id`, `created_by`, `updated_by` and `deleted_at`. |
| DAT-002 | app/routers/customers.py:126 | GET /customers/{customer_id} | Raw datetimes are serialized by `jsonable_encoder` with `+00:00` instead of `Z`. |
| MTH-005 | app/schemas.py:56-57 | PUT /customers/{customer_id} | `phone` and `tax_code` default to `None`, so leaving them out of a `PUT` sets them to null (app/routers/customers.py:160-161) instead of returning `422`. |
| REL-002 | app/routers/customers.py:139-165 | PUT /customers/{customer_id} | The customer update writes no audit record. |
| URL-006 | app/routers/invoices.py:47 | GET /invoices/ | The path ends with `/`. |
| COL-003 | app/routers/invoices.py:57-59 | GET /invoices/ | Sort fields are not validated: an unknown field or `+field` raises `KeyError` and returns `500` instead of `400` (also STS-003). |
| COL-005 | app/routers/invoices.py:63-69 | GET /invoices/ | Uses a free-form `filter=field:value;...` parameter (declared at line 53) instead of `status=` and `customer_id=`. |
| DAT-001 | app/schemas.py:126 | GET /invoices/, POST /invoices, GET /invoices/{invoice_id}, PATCH /invoices/{invoice_id} | `InvoiceLineOut` uses `to_camel` aliases and `dump` uses `by_alias=True` (line 182), producing `unitPrice` and `lineTotal`. |
| DAT-005 | app/schemas.py:141 | same invoice endpoints | Invoice `total` is a float, `total_amount / 100` (line 225), not `Money {amount, currency}`. |
| DAT-002 | migrations/001_init.sql:80 | same invoice endpoints | `invoices.issued_at` is `timestamp` without time zone, so it is serialized without `Z` (app/schemas.py:142). |
| HDR-006 | app/routers/invoices.py:168 | GET /invoices/{invoice_id} | Sends `Cache-Control: public, max-age=3600` on authenticated tenant data. |
| URL-007 | app/routers/invoices.py:194-216 | PATCH /invoices/{invoice_id} | Issue and void are done by a `PATCH` of `status` (app/schemas.py:77) instead of `POST /invoices/{invoice_id}/<verb>` (also MTH-004). |
| REL-001 | app/routers/invoices.py:237-285 | POST /invoices/{invoice_id}/payments | Uses a raw `engine.connect()` with two commits (lines 265 and 285). The payment and the invoice `PAID` update are separate transactions, not the shared unit of work, and the `FOR UPDATE` lock is released in between. |
| RES-005 | app/schemas.py:150-158 | POST /invoices/{invoice_id}/payments | `PaymentOut` leaves out the server-generated `updated_at`. |
| DAT-004 | app/schemas.py:156 | POST /invoices/{invoice_id}/payments, GET /payments, GET /payments/{payment_id} | A point in time is named `paid_time` instead of `*_at` (migrations/001_init.sql:115). |
| COL-004 | app/routers/payments.py:59-62 | GET /payments | The cursor `pagination` object lacks the required `has_more`. |
| NC-AUTHZ | app/routers/payments.py:76-82 | GET /payments/{payment_id} | The lookup is not scoped to the tenant, and another tenant's payment returns `403 FORBIDDEN` instead of `404` (also STS-002). |
| URL-002 | app/routers/credit_notes.py:15 | GET /credit_notes | The segment `credit_notes` is not kebab-case; it should be `credit-notes`. |
| REL-006 | app/routers/exports.py:35-47 | POST /statement-exports | Calls the renderer synchronously once per invoice plus a bundle call, each with a 30 s timeout (app/http_client.py:6). This can exceed 10 s, so it must return `202` + `Job`. |
| RES-005 | app/routers/exports.py:72-78 | POST /statement-exports | The response leaves out `updated_at` and `version` (app/schemas.py:170-175). |
| HDR-005 | app/routers/exports.py:71-79 | POST /statement-exports | The resource has `version` (migrations/001_init.sql:151) but no `ETag` is returned after the write. |
| REL-007 | app/http_client.py:15 | POST /statement-exports | A renderer reply that is not JSON (`response.json()` is outside the `try`) or lacks `page_id`/`url` (app/routers/exports.py:46-47) returns `500` instead of `503`. |

## Undetermined

| rule | endpoint | what is missing |
|---|---|---|
| GEN-002 | all | There is no OpenAPI spec, so the `$ref` use of shared schemas cannot be checked. |
| ERR-003 | all | The previously released `errors/catalog.yaml` (history or base branch) is needed to check for removed or changed codes. |
| HDR-004 | POST /invoices/{invoice_id}/payments, POST /invoices, POST /statement-exports, POST /customers | No spec marks any operation `x-critical-write: true`. The service has no `Idempotency-Key` handling at all, so any operation that counts as critical would fail; recording a payment is the most likely one. |
| NC-AUTHZ | all write endpoints | Users have the roles `ADMIN` and `ACCOUNTANT` (migrations/001_init.sql:17), but no handler checks `session.role`. No documented permission matrix says which role may do what. |

Files opened: rules.md, review-process.md, service/api-standards.config.yaml, service/requirements.txt, service/errors/catalog.yaml, service/migrations/001_init.sql, service/app/__init__.py, service/app/main.py, service/app/config.py, service/app/middleware.py, service/app/errors.py, service/app/auth.py, service/app/audit.py, service/app/db.py, service/app/http_client.py, service/app/pagination.py, service/app/schemas.py, service/app/routers/__init__.py, service/app/routers/customers.py, service/app/routers/invoices.py, service/app/routers/payments.py, service/app/routers/credit_notes.py, service/app/routers/exports.py
