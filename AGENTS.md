# API Conventions v1.0 — guide for AI agents and developers

In a service repo this file (`AGENTS.md`, or `CLAUDE.md` for Claude Code) is managed by api-standards: `scripts/sync_copies.py --write` creates and updates it, and CI fails if the managed block differs from the version the service uses. Put project-specific instructions outside the block.
This is the guidance layer: it helps you write things correctly from the start. `scripts/check.py` is the actual gate, the same command locally and in CI; Group 1 violations cannot be merged.

APIs are built from an ontology (the API criteria control framework, tier 2). These conventions are tier 1: the shape of every API on the wire, whether the framework's generator, an AI or a person wrote it.

This file is a summary. The rule text of every rule, with who scans it (`Scan: CI`, `AI` or `CI + AI`), is `docs/rules.md` in the api-standards repo, at the same version tag your CI uses. Every rule code below (for example `URL-003`) is a heading there (`docs/rules.md#url-003`). When this summary and `docs/rules.md` disagree, `docs/rules.md` wins. The groups below come from `rules/registry.yaml`, the only place a group is set. As a reviewing agent, follow the three-step review (skill `review`: list every endpoint, grade it against every chapter, report).

## Required workflow
1. **Change the source, then the code (GEN-001).** For a module described in the ontology, change the ontology and run the framework's generator; never hand-edit what it generates (spec, DTOs, routes, error responses). For an API not generated from the ontology (no ontology yet, old code, external integration), edit the OpenAPI spec first, then write the handler to match it. Either way the spec files are listed under `specs` in `api-standards.config.yaml` (one or more; without that key, `api/openapi.yaml`). A generated file that fails the check is a generator bug: report it, do not patch the file.
2. Every `Id`, `Timestamp`, `Date`, `Money`, `Pagination`, `CursorPagination`, `Error`, `Job` schema comes via `$ref` to `api/common.yaml`. Do not edit that file and do not redefine them (GEN-002).
3. Never return database entity structs; always go through a DTO (GEN-003, Group 2).
4. A Group 2 finding may only remain if the waiver book (`standards/waivers.yaml` unless `paths.waivers` says otherwise) has an approved, unexpired waiver for it: at most 14 days, with a compensating control. The same book serves the framework's Group 2 criteria. Do not add waivers yourself: ask the user.
5. **Independent review.** After the check passes, an agent that did not write the code reviews it in three steps (skill `review`): list every endpoint, grade each against every chapter and "Rules without a code", report. Fix and review again what changed.
6. `api-standards.config.yaml` describes the project (tenancy, resource nouns that do not end in "s"). Add a word to `plural_allowlist` only when it really is the resource name; never use it, or `tenancy`, to silence a check.

## Group 1 — invariants (CI fails)
- **URL:** start with the major version, `/v1`, set once: at the end of every server URL or at the start of every path (URL-001); lowercase, kebab-case; resources are plural nouns; no CRUD verbs in the URL; path/query parameters are `snake_case`, and path params are named after the resource (`{order_id}`); no trailing `/`, no `.json`.
- **Method:** only GET, POST, PATCH, PUT, DELETE. GET does not change data and has no body. POST that creates returns `201` + `data`. DELETE returns `204`; if the resource does not exist it returns `404`.
- **Status:** failures are always 4xx/5xx, never `200` with an error flag. `400` syntax error, `422` data constraint violation, `409` business conflict, `412` wrong version, `403` visible but not allowed, `404` does not exist or must not be known, `429` rate limited (`RATE_LIMITED`). Declare only the codes of that table. Bad input never causes a `500`. An ID in the body that refers to an object that does not exist, is deleted or belongs to another tenant returns `422` `VALIDATION_FAILED` (`issue: NOT_ALLOWED_VALUE`), the same for all three (STS-003).
- **Response:** success is wrapped in `data`; lists have `data` (array) + `pagination`; the top level holds only `data`, `pagination`, `error` (`meta` is reserved). Request bodies are not wrapped in `data`. A request body whose JSON type, or the type of any part of it, differs from the documented one (for example an array where an object is documented) returns `400` (RES-006).
- **Data:** fields are `snake_case`; timestamps are RFC 3339 UTC ending in `Z`; dates are `YYYY-MM-DD`; money is `{ amount: integer, currency: "VND" }`, never floating point; IDs are strings; string enums are `UPPER_SNAKE_CASE`; empty fields return `null` and are always present (no `skip_serializing_if`); an empty list is `[]`.
- **Errors:** `{ "error": { "code", "message", "details", "trace_id" } }` for every 4xx/5xx. `code` is `UPPER_SNAKE_CASE`, listed in `errors/catalog.yaml`, and business codes start with the resource name. Released codes are never removed and never change meaning. `message` never contains stack traces, SQL, or raw library errors. `trace_id` = `X-Request-Id`.
- **Collections:** every list is paginated with `page` (from 1) + `page_size` (≤ 50, larger returns `400`; default 10); `pagination` contains `page, page_size, total_items, total_pages`; cursor pagination uses `cursor`, `next_cursor`, `has_more`. Sorting is `sort=-created_at,name`, `+` is forbidden, and a field outside the whitelist returns `400`.
- **Headers:** `X-Request-Id` on every response; `Content-Type: application/json; charset=utf-8`; the session is sent only as the `HttpOnly; Secure; SameSite=Lax; Path=/` cookie `__Host-<session_cookie_name>` (`securitySchemes`: `type: apiKey`, `in: cookie`), never as a token in `Authorization`, the URL, the query or a response body; logout invalidates it on the server; a write with a missing or foreign `Origin` returns `403` `FORBIDDEN`, and non-browser clients using the cookie send an allowed `Origin` too. A critical write (`x-critical-write: true`) declares `Idempotency-Key` and handles it in the shared middleware (HDR-004).
- **Reliability:** every business table has `created_at, created_by, updated_at, updated_by, deleted_at, version`, plus `tenant_id` unless the project is single-tenant; every write is audited.
- **Tenant and acting user:** `tenant_id` and the acting user come only from the authenticated session; neither is in a request DTO, and an ID in the path, query or body never says who is acting. The acting-user rule applies to single-tenant projects too. (No machine check and no rule code yet: the independent review grades it, see `docs/rules.md#no-code`. Single-tenant projects set `tenancy: single` in `api-standards.config.yaml`.)

## Group 2 — requires an approved waiver
Responses go through a DTO, never a database entity (GEN-003) · multi-step writes in one transaction, with no calls to external systems inside it (REL-001) · an explicit timeout on every outbound call (HTTP, database, cache, queue), a failing dependency returns `503` (REL-007) · non-CRUD actions: `POST /<resource>/{id}/<verb>` · partial updates use `PATCH` (JSON Merge Patch), `PUT` only for full replacement · filter with parameters named after the field, ranges use `_from`/`_to` · `ETag` + required `If-Match` for resources with `version` · `Cache-Control: no-store` for user data · no custom headers · soft delete · jobs over 10 seconds return `202` + a job.

## Group 3 — recommendations
Nest at most 2 levels · return the full object after a write · `_at` / `_date` suffixes · `details` pinpoints the invalid field · `Location` on `201`, `Retry-After` on `429`/`503`.

## Check before opening a PR
Run from the service repo root, with api-standards checked out at the `standards_version` the config declares:
```bash
python3 <api-standards>/scripts/check.py                    # every stage + verdict; exit 0 pass, 1 violations, 2 config/tool error
python3 <api-standards>/scripts/check.py --format json      # the same, machine-readable: read "findings", "group", "status", "link"
python3 <api-standards>/scripts/check.py --spec <file> --stage spec   # quick check of one spec file, e.g. a draft; not a full verdict
python3 <api-standards>/scripts/check.py --runtime-url http://localhost:8000   # also probe a running, disposable instance
```
The runtime stage (`base.runtime`) sends requests generated from the spec to a running instance and gates `RES-006`, `STS-003`, `ERR-004` and `ERR-005`. It runs when `runtime.base_url` is set in `api-standards.config.yaml` (with `runtime.start_command` to start the service) or `--runtime-url` is given; the requests are hostile on purpose, so only against a local instance with test data.
Fix every finding with status `fail` and run it again until it exits 0. A finding links to its rule (`docs/rules.md#<code>`).
Exit 2 means the check itself could not run (wrong api-standards version, a tool failed, base branch not found): fix that, never ignore it.
A passing check without the runtime stage covers the spec only. Then run the independent review (skill `review`, by an agent that did not write the code) and fix what it reports.
