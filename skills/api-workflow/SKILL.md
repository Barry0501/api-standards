---
name: api-workflow
description: Use whenever you write, change or review a REST API - endpoints, routes, handlers, OpenAPI specs, request or response shapes, status codes, pagination, error codes, headers, auth or session handling. Enforces the api-standards conventions - read the rules, write the spec first, run the checks, review by hand what machines cannot check, report honestly.
---

# API workflow (api-standards)

Do every step. Skip none, even for a small change.

If the repo has no `api-standards.config.yaml`, it has not been set up: tell the user to run `/api-standards:setup` first, and stop.

1. **Read all of `${CLAUDE_PLUGIN_ROOT}/docs/rules.md` before writing.** The summary in the repo's `AGENTS.md` is no substitute; when the two differ, `rules.md` is right. Treat `SHOULD` as mandatory: to do otherwise, ask the user first. Never add an exception yourself.
2. **Write the OpenAPI 3.1 spec first, code second.** Follow the sample `${CLAUDE_PLUGIN_ROOT}/examples/orders.openapi.yaml`. Take shared schemas (`Id`, `Timestamp`, `Money`, `Pagination`, `Error`, ...) by `$ref` from the repo's `api/common.yaml`; do not redefine them. Shared error codes come from the plugin; this service's own business codes go in `errors/catalog.yaml`, each starting with the resource name. A spec in `api/` refers to the shared file as `./common.yaml`.
3. **Run the checks** and fix until exit 0 (use the `check` skill, or run it directly):

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/local_check.py" --spec <path to spec>
   ```

   Exit 2 (`INCOMPLETE`) means a step could not run: it is not a pass; tell the user. A `NOT RUN` line must appear in your report. The command writes `.api-standards/report.json` (and `report.html` for the user); keep it, you will build on it in steps 4 and 5. To fix violations read `fix_list` in it: one entry per rule with `how` (what to change), an `example` when there is one, and `decision: true` when the fix is a design choice. Apply the mechanical ones; for a `decision` item ask the user instead of choosing.
4. **Review by hand what the machine does not check.** The `review` section of `.api-standards/report.json` (the "Review by hand" part of `report.html`) lists them; follow `rules.md` for each:
   - every rule marked `AI` or `CI + AI`;
   - the rules marked `CI` that the command above does not check: `GEN-003`, `STS-003`, `ERR-003`, `ERR-005`, `HDR-006`, `REL-007`;
   - the "Rules without a code" section (tenant, authorization, sensitive data).
5. **Report:** the result of the check command, the rules you reviewed by hand (say which checklist items you could not review), anything that does not comply, and the path of `.api-standards/report.html`.

Notes:
- Do not edit the conventions, the shared schema, the managed blocks, `api-standards.config.yaml` or the checking tools to make your spec pass.
- The check command cannot see runtime behaviour. Review it yourself and write tests for it: cookie attributes, the `Origin` check on writes, transactions, auditing, per-object authorization, `tenant_id` taken only from the session.
- In Rust, use the `api-standards` crate types (`Id`, `Money`, `Timestamp`, `ApiError`, `TenantContext`, ...) and never return database entity structs; always go through a DTO.
