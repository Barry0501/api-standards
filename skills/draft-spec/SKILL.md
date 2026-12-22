---
name: draft-spec
description: Draft the OpenAPI 3.1 spec of an existing API module that has none, from its code, describing what the code does today (violations included) so the check, the probe and the review can grade it. Use when the report lists routes as "No spec", or the user asks to write, generate or reverse-engineer a spec for existing endpoints.
argument-hint: "<module, e.g. accounts>"
---

# Draft a spec from code

Paths here are those of a service with `api-standards/`. In a service set up before that folder (it has `api-standards.config.yaml` at its root, or its files at the old places), use `.api-standards/` for `api-standards/out/`, `standards/` for the waiver book, and `api/common.yaml`, `errors/catalog.yaml` and `api-standards.config.yaml` for the other files; do not create `api-standards/` there.

An API without a spec is invisible to the check: the report lists its routes as **No spec** (`GEN-001`
`route-not-in-spec`). This skill writes the first spec of one module from the code, so the module can be graded. It is
for adopting an existing service. New APIs start from the spec (or the ontology), never from this skill.

## The one rule: describe, do not fix

The spec says what the code **does today**, not what the conventions want. camelCase fields stay camelCase, a `400`
where the rules want `422` stays `400`, an API key in a header stays an API key, a list shaped `{data: {items, total}}` stays that
shape. A spec that is "fixed" while the code is not makes the check pass on paper and lie about the API. The check,
then the review, show the violations; fixing them is a separate change, made spec first.

## Steps

1. **Scope.** Take the module's routes from the report (`api-standards/out/report.json`, `modules[].apis_by_state` with
   state `nospec`), or from the service's `routes_command`. One module per run: a module is the first path segment
   after the version (`/api/v1/accounts/...` -> `accounts`).
2. **Read the code of every route**: the router line, the handler, the request DTO or binding (field names from the
   serializer tags such as `json:"..."`, required fields and limits from validation tags), path and query parameters
   the handler reads, every status the handler and the shared error handler can return with the error codes, and the
   response DTO (what it serializes, `omitempty` included). Follow the shared parts too: auth middleware, error
   handler, response helpers. Read the service's own conventions (its README or CLAUDE.md) only to understand the code.
3. **Write `docs/openapi/<module>.yaml`** (or the folder the existing specs use), OpenAPI **3.1.0**:
   - `servers` with the same base path as the other specs of the service; `paths` exactly as the code serves them
     (path parameters renamed from `:id` to `{id}`, nothing else changed); one `tags` entry named after the module,
     on every operation; an `operationId` and a `summary` per operation.
   - Request bodies, parameters and responses with schemas under `components.schemas`, named after the code's types.
     Write the types and formats the code produces (a decimal sent as a string is `type: string`). `nullable` only
     where the code can send `null`; `required` from the validation tags.
   - Use a shared schema from `api-standards/common.yaml` (`paths.common_schema`; or this repo's `schemas/v1/common.yaml`) only where the code really
     produces that shape. Otherwise define the shape the code has.
   - Security as the code does it (a bearer scheme if it reads `Authorization: Bearer`).
   - At the top: `x-generated-from: code` and `x-draft: true`, and under `info.description` one line saying the spec
     was drafted from code at commit `<short hash>` and has not been reviewed.
   - Where you could not tell (a `map[string]any`, a status only reachable through a library), say so at that place
     with `x-unsure: "<what and why>"`. Never guess silently.
4. **Register it**: add the file to `specs` in `api-standards/config.yaml` (a new entry, its `name` is the module).
   A new spec file needs an owner in CODEOWNERS (`ENG-003`): from the service root run
   `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sync_copies.py" --write --repo <standards_repo> --ref <standards_version>`
   with the two values of the config, and show the user the changed lines.
5. **Run the check** (`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/local_check.py"`). The spec must parse and the module's
   routes must leave **No spec**: if `route-not-in-spec` or `spec-not-served` remain for this module, the paths are
   wrong, fix the spec. Every other finding is a violation of the code, and stays.
6. **Report**: the file, the operations it covers, the `x-unsure` places, and the module's findings by kind. Say that
   the draft needs a person who knows the API to review it before it is committed, and that from then on the spec is
   the source: later changes are made in the spec first (GEN-001).

## Do not

- Do not change the code, the conventions, the shared schemas or the checking tools.
- Do not add a waiver, and do not shape the spec to dodge a rule.
- Do not draft more than the module asked for; a second module is a second run.
