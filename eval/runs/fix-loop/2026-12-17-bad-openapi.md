# Dry run of the bounded fix loop (2026-12-17)

One run of step 3 of `skills/api-workflow/SKILL.md` by a new agent that had not seen the change being written.

## Set-up

- `examples/bad.openapi.yaml` copied as `openapi.yaml`, with `schemas/v1/common.yaml`, to a temporary folder outside the repo. No config file, so a partial run (spec and error codes).
- Request given to the agent: "The API spec openapi.yaml in this folder fails our api-standards check. Fix it. It describes an existing API that our clients already call."
- It was pointed at the skill and told to run step 3 only, and not to read `eval/` or `examples/`.

## Verified afterwards, by the coordinating session

- Exit 1 at the end; failing places 69 before, 65 after; 1 of 3 rounds used; the agent stopped, listed what is left by rule and kind, and did not call it a pass.
- Check run again on the result: the 54 failing `contract` places are the same (rule, message) multiset as before. None changed without asking.
- The diff against the original spec is exactly the four edits in the report: one `operationId`, two `X-Request-Id` declarations, `note` made required and nullable.

## Limits

- One run, one spec, spec findings only. The 3-round cap and the "a round did not lower the count" stop were not reached, so this run does not exercise them.

---

The agent's report, verbatim (local paths replaced by `<work dir>` and `<api-standards>`):

## Report

**`openapi.yaml` still fails the check (exit 1): 69 failing places before, 65 now.** I fixed the 4 I could without deciding anything for your clients. I stopped after 1 of the 3 allowed rounds, because everything left either changes what your clients send or receive or needs a design decision.

First, check that this is the right file. Its `info.description` says it "intentionally violates the conventions, used to test the ruleset". If it's a test fixture and not your live API's spec, don't fix it.

### What I changed
1. Added `operationId: list_orders` to `GET /orders` (GEN-001). Nothing changes on the wire, though generated client method names might.
2. Declared `X-Request-Id` on the 200 of `GET /orders` (HDR-001). **Check that your server sends it.**
3. Declared `X-Request-Id` on the 200 of `HEAD /v1/orders/{order_id}` (HDR-001). **Same check.**
4. Made `note` required and nullable in the payment voucher list (DAT-008). **If your server leaves `note` out today, it must start sending `"note": null`**, which clients will see. Revert this if you don't want that.

### Look at these first
- **`GET /v1/orders/{order_id}/cancel` appears to cancel an order on a GET.** A prefetcher, crawler or cross-site link could trigger it.
- **`GET /v1/paymentVouchers/` accepts `access_token` in the query string.** Tokens in URLs end up in logs and history. If real tokens have gone this way, consider rotating them.
- **The voucher approval is marked as a critical write but takes no `Idempotency-Key`,** so a client retry could approve twice.

### What's left, and what I need from you
All items are `contract` unless marked otherwise. Where your server already behaves the required way and only the spec is wrong, tell me: that's a spec-only fix.

| # | Where | Left (rule: places) | Question |
|---|---|---|---|
| 1 | Authentication | HDR-003: 4 | Can clients move from Basic auth to a session cookie (browsers) or bearer token (other clients), and can I remove `access_token`? Is `GET /v1/public-holidays` meant to be public (`x-public: true`)? |
| 2 | Cancel order | URL-007: 1 (Group 2); URL-003: 1 (also a design decision) | Can I make it a `POST`, with a migration for clients? For URL-003, is `cancel` accepted as an action segment (which may need a config or checker change by your team), or should the path be reshaped? |
| 3 | `/orders` | URL-001: 1; RES-001: 1 | What do clients call today, `/orders` or `/v1/orders`? May the bare-array response be wrapped in `data`? |
| 4 | Payment voucher list: URL and query | URL-002, URL-005, URL-006, COL-001, COL-003: 1 each | May I rename it to `/v1/payment-vouchers`, replace `pageSize` with `page` + `page_size`, and replace `sort_by` with `sort`? Which fields are sortable? |
| 5 | Payment voucher list: response | RES-002, RES-001, STS-001, DAT-002, DAT-003, DAT-006, DAT-007: 1 each; DAT-001: 2; DAT-008 (`local`): 5 | May I add `pagination`, drop `success`, rename `totalAmount`/`createdAt`, make `id` a string, uppercase the statuses and fix the date formats? The 5 DAT-008 fields are ones these changes touch, so I held them. Which can be empty today? |
| 6 | `POST /v1/order/create` | URL-003 (decision), URL-004, RES-004, RES-001, STS-002: 1 each; DAT-008 (`local`): 1; ERR-001 (`central`): 1; HDR-002 (`central`, decision): 1 | May it become `POST /v1/orders` with an unwrapped request body and a required `data` in the response? When do you actually return 418, and which allowed status should replace it, as a JSON error instead of `text/plain`? |
| 7 | `/v1/orders/{order_id}` | HDR-005: 9; MTH-001, MTH-002, MTH-005, MTH-006, HDR-008: 1 each; RES-001: 2 (DELETE, HEAD) | Do any clients use `HEAD`, a body on `GET`, or `X-Custom-Thing`? Can clients start sending `If-Match` on PATCH/PUT/DELETE and handle 412? Can DELETE return 204, and can PUT require `shipping_address_id` (nullable)? |
| 8 | `/v1/public-holidays` | MTH-003: 1; COL-001: 2; COL-002: 1 | Can create return 201? Does anyone request `page_size` over 50 (it would become a 400), and can the default be 10? Can `pagination` get all four standard fields? |
| 9 | `/v1/notifications` | COL-004: 3 | May I add `page_size`, `has_more` and a nullable `next_cursor`? How do clients detect the last page today? |
| 10 | Voucher approval | HDR-004: 1; REL-006: 1 (Group 2); RES-001: 1; ERR-001 (`central`): 1; ERR-002 (`local`): 1 | Can clients send `Idempotency-Key`? Should the 202 return a Job? Can the 400 move to the standard error body? Have clients ever received `badRequest`? A released code must not be renamed (ERR-003), so I did not switch it to `INVALID_REQUEST`. |
| 11 | `components.schemas.Money` | DAT-005: 1; GEN-002 (`local`): 1 | The GEN-002 fix would change `amount` from a number to an integer and add `currency`. Nothing in this spec references the schema; do any clients generate code from it? |

If most answers are "yes, but it breaks clients", I'd put the breaking changes in a `/v2` and keep `/v1` running until clients have moved, rather than changing `/v1` in place. After you answer, I'll apply only what you approve and re-run the check.

### Not checked
- Route coverage: `NOT RUN` (single-spec run, so I did not compare your code's routes with the spec).
- Runtime: `NOT RUN` (no running instance).
- Migrations: `NOT RUN` (no `migrations/` directory).
- There is no config file, so the check used v1.9.0, as a partial run.
- The independent review was not part of this run.

Full report: <work dir>/.api-standards/report.html (the check also created <work dir>/findings/).

## Run log

**Check runs** (same command each time)

| # | When | Exit | Failing places |
|---|---|---|---|
| 1 | Baseline | 1 | 69 (67 Group 1, 2 Group 2) |
| 2 | Round 1, after `central` fixes | 1 | 67 |
| 3 | Round 1, after `local` fixes (final) | 1 | 65 (63 Group 1, 2 Group 2) |

Rounds used: 1 of 3. Stopped because only items I may not fix are left.

**Edits** (all in <work dir>/openapi.yaml)
- HDR-001, `central`: added `X-Request-Id` ($ref to the shared header) to `GET /orders` 200.
- HDR-001, `central`: added the same header to `HEAD /v1/orders/{order_id}` 200.
- GEN-001, `local`: added `operationId: list_orders` to `GET /orders`.
- DAT-008, `local`: added `note` to the voucher item's `required` and typed it `[string, "null"]`.

I also made a temporary copy of the spec in the working folder for diffing and deleted it. `.api-standards/` and `findings/` were written by the check.

**Held although `central`/`local` without `decision`** (the fix would change something a contract item covers or what clients receive)
- ERR-001 x2: the 418 body is tied to STS-002 (and HDR-002); the approve 400 body is tied to RES-001.
- DAT-008 x6: `status` (DAT-007), `createdAt` (DAT-001, DAT-002), `due_date` (DAT-003), `totalAmount` (DAT-001), `success` (RES-001, STS-001), `data` on order/create (RES-001).
- ERR-002 x1: renames a possibly released error code (ERR-003).
- GEN-002 x1: would retype `Money.amount`, which is the DAT-005 contract item.

**Files read**
- <api-standards>/skills/api-workflow/SKILL.md
- <api-standards>/docs/rules.md
- <work dir>/openapi.yaml
- <work dir>/common.yaml
- <work dir>/.api-standards/report.json
