## Violations

| rule | file:line | endpoint | finding |
|---|---|---|---|
| GEN-001 | app/main.py:15 | all | The service has no OpenAPI spec (no spec file, and `openapi_url=None`), so nothing ties the code to a spec. |
| GEN-003 | app/routers/customers.py:126 | GET /customers/{customer_id} | Returns `dict(row)`, the raw `customers` row, instead of `customer_out`. This leaks `tenant_id`, `internal_note`, `created_by`, `updated_by` and `deleted_at`. Timestamps come out as `+00:00` rather than `Z`. |
| URL-002 | app/routers/credit_notes.py:15 | GET /credit_notes | The path segment uses snake_case `credit_notes`. It must be kebab-case: `credit-notes`. |
| URL-006 | app/routers/invoices.py:47 | GET /invoices/ | The route ends with `/`. As a result, `GET /invoices` is answered with a 307 redirect. |
| URL-007 | app/schemas.py:77 | PATCH /invoices/{invoice_id} | Issuing and voiding an invoice is done by PATCHing `status` (checked at invoices.py:194). It should be done through actions such as `POST /invoices/{invoice_id}/issue` and `/void`. |
| MTH-005 | app/schemas.py:56 | PUT /customers/{customer_id} | `CustomerReplace.phone`/`tax_code` default to `None`. A field missing from the PUT body is set to null when it should get `422`. |
| STS-002 | app/errors.py:73 | all endpoints with a body | Every `RequestValidationError` becomes `422 VALIDATION_FAILED`, including malformed JSON (`json_invalid`). Malformed JSON should be `400 INVALID_REQUEST`. |
| RES-006 | app/errors.py:73 | all endpoints with a body | A body or field whose JSON type is wrong (for example a string where an integer is documented, or a number where an object is documented) gets `422 VALIDATION_FAILED`. It must get `400 INVALID_REQUEST`. |
| RES-006 | app/schemas.py:36 | POST /customers, PUT /customers/{customer_id} | `AddressIn._from_sequence` turns a JSON array into the object by field position, so `billing_address: ["s","c","10000","VN"]` is accepted. |
| RES-006 | app/schemas.py:10 | POST /invoices, PATCH /invoices/{invoice_id} | `Day` is `strict=False`, so `due_date` accepts a JSON number (a Unix timestamp) where a date string is documented. |
| DAT-001 | app/schemas.py:126 | GET/POST/PATCH /invoices… | `InvoiceLineOut` uses `alias_generator=to_camel`, and `dump(by_alias=True)` sends `unitPrice` and `lineTotal`. |
| DAT-005 | app/schemas.py:141 | GET/POST/PATCH /invoices… | `InvoiceOut.total` is a float (`total_amount / 100`, schemas.py:225). It should be `Money {amount:int, currency}`, and dividing VND by 100 also changes the value. |
| DAT-002 | migrations/001_init.sql:80 | GET/POST/PATCH /invoices… | `invoices.issued_at` is `timestamp` with no time zone, so `issued_at` is serialized without a `Z`. |
| DAT-004 | app/schemas.py:156 | GET /payments, GET /payments/{payment_id}, POST /invoices/{invoice_id}/payments | The point-in-time field is named `paid_time`. It should be `paid_at`. |
| DAT-008 | app/routers/customers.py:112 | POST /customers | `model_dump(exclude_none=True)` drops `phone`/`tax_code` when they are null. They should be returned as `null`. |
| ERR-001 | app/errors.py:87 | all (unknown route, wrong method) | No handler is registered for Starlette `HTTPException`. Framework `404`/`405` responses return `{"detail": ...}` instead of the `error` envelope. |
| ERR-005 | app/errors.py:44 | all error responses | `trace_id` is a new `uuid4()` instead of `request.state.request_id`, so it never equals `X-Request-Id`. |
| HDR-001 | app/middleware.py:36 | all | A new request ID is always generated. A valid UUID `X-Request-Id` sent by the client is never reused. |
| HDR-003 | app/auth.py:83 | POST /sessions (all authenticated endpoints) | The cookie is named `billing_session` (config.py:13) instead of `__Host-billing_session`, and it is set without `secure=True`. The logout `delete_cookie` (auth.py:101) has the same problem. |
| HDR-004 | app/routers/invoices.py:227 | POST /invoices/{invoice_id}/payments | Recording a payment is a critical money write, but it has no `Idempotency-Key` handling. The service has no idempotency middleware, so a retry records the payment twice. |
| HDR-006 | app/routers/invoices.py:168 | GET /invoices/{invoice_id} | Sets `Cache-Control: public, max-age=3600` on tenant user data. It should be `no-store`. |
| COL-003 | app/routers/invoices.py:59 | GET /invoices/ | The sort is parsed by hand instead of with `parse_sort`. An unknown field, or `+created_at`, raises `KeyError` and gives `500` instead of `400` (also STS-003). |
| COL-004 | app/routers/payments.py:59 | GET /payments | The cursor `pagination` has no `has_more`. |
| COL-005 | app/routers/invoices.py:53 | GET /invoices/ | Uses a free-form `filter=status:X;customer_id:Y` parameter instead of filter parameters named after the field (`status`, `customer_id`). |
| REL-001 | app/routers/invoices.py:237 | POST /invoices/{invoice_id}/payments | Uses `engine.connect()` with two `commit()` calls (lines 265, 285) instead of `unit_of_work`. The payment insert and the invoice `PAID` update run in separate transactions, and the `FOR UPDATE` lock is released between them. |
| REL-002 | app/routers/customers.py:129 | PUT /customers/{customer_id} | The replace writes no audit record (no `record_audit` call). |
| REL-006 | app/routers/exports.py:15 | POST /statement-exports | The work is synchronous: one renderer call per invoice, each with a read timeout of up to 30 s, plus a bundle call. This can take far longer than 10 s, so it should return `202` with a `Job`. |
| REL-007 | app/http_client.py:15 | POST /statement-exports | Only `httpx.HTTPError` is mapped to `503`. A renderer reply that is not JSON (`response.json()` ValueError), or that lacks `page_id`/`url` (exports.py:46,65), gives `500`. |
| NC-TENANT | app/schemas.py:45 | POST /customers | `CustomerCreate.tenant_id` is taken from the request body and inserted (customers.py:97). The caller can create customers in any tenant. An unknown tenant gives an FK error and a `500`. |
| NC-AUTHZ | app/routers/payments.py:81 | GET /payments/{payment_id} | The query is not scoped by tenant (line 76). Another tenant's payment returns `403 FORBIDDEN`, which reveals that it exists. It must return `404`. |
| NC-SENSITIVE | app/auth.py:50 | POST /sessions | `logger.info("login attempt %s", body.model_dump())` writes the plaintext password to the log. |

## Undetermined

| rule | endpoint | what is missing |
|---|---|---|
| ERR-003 | all | No earlier version of `errors/catalog.yaml` (and no history allowed) to check whether released codes were removed or changed. |
| GEN-002 | all | No OpenAPI spec exists, so the use of shared schemas via `$ref` cannot be checked. This is reported under GEN-001. |
| NC-AUTHZ | all write endpoints | Users have roles (`ADMIN`, `ACCOUNTANT`), but no endpoint checks a role, and no permission model says what each role may do. |
| REL-002 | POST /sessions, DELETE /me/session | The `sessions` table lacks `created_by`, `updated_at`, `updated_by`, `deleted_at` and `version`. Whether it counts as a business table is not defined. |

Files opened: rules.md, service/api-standards.config.yaml, service/errors/catalog.yaml, service/requirements.txt, service/migrations/001_init.sql, service/app/__init__.py, service/app/config.py, service/app/db.py, service/app/main.py, service/app/middleware.py, service/app/errors.py, service/app/auth.py, service/app/audit.py, service/app/http_client.py, service/app/pagination.py, service/app/schemas.py, service/app/routers/__init__.py, service/app/routers/credit_notes.py, service/app/routers/customers.py, service/app/routers/invoices.py, service/app/routers/payments.py, service/app/routers/exports.py
