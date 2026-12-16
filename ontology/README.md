# Ontology (tier 2, draft phase 1)

The ontology says what an API does, who may call it and which data it may expose. The generator (not built yet) turns it into the OpenAPI spec, DTOs and handler skeletons; tier 1 then checks that spec like any other. This directory holds what every organisation shares; a project's own ontology lives in its repo, under `ontology/`, and `extends: base`.

| File | What it is |
| --- | --- |
| [meta-schema.yaml](meta-schema.yaml) | The shape of every ontology file, version 1 (`$defs.base`, `$defs.module`) |
| [base/base.ontology.yaml](base/base.ontology.yaml) | The `base` layer: types (mapped to `schemas/v1/common.yaml`), data classes, system fields, action kinds, access scopes, auth schemes, channels. Nothing specific to one organisation |
| [rules.md](rules.md) | Rules `ONT-001` to `ONT-008` on the ontology itself, all Group 1 |
| [check_ontology.py](check_ontology.py) | Checks a project's ontology files against the meta-schema and the seven rules |
| [check_conformance.py](check_conformance.py) | Compares an OpenAPI spec with the module it is generated from: nothing missing, nothing extra ([below](#from-a-module-to-a-spec)) |
| [examples/orders.ontology.yaml](examples/orders.ontology.yaml) | Sample module. [examples/orders.openapi.yaml](../examples/orders.openapi.yaml) is this module written out as OpenAPI; a test keeps the two matching |
| [examples/bad/](examples/bad) | Deliberately wrong files; the check must raise every rule in [bad.expected-rules.txt](examples/bad.expected-rules.txt) |

## A module file in brief

```yaml
ontology: 1
layer: module
extends: base
module: { code: ORD, name: orders, tenancy: multi, description: ... }
purposes:    { ORDER_FULFILMENT: { description: ... } }          # why personal data is processed
permissions: { orders.read: { description: ... } }
errors:      { ORDER_ALREADY_SHIPPED: { http: 409, meaning: ... } }
entities:
  Order:
    resource: orders            # plural kebab-case URL noun; embedded: true for a value object
    deletion: soft              # soft, hard or never
    owner: customer_id          # what scope own compares with the caller (API-05)
    versioned: true             # ETag + If-Match (HDR-005)
    fields:
      customer_id: { type: id, class: INTERNAL, read_only: true }
      note: { type: string, class: PII, purposes: [ORDER_FULFILMENT], max_length: 500, nullable: true }
      shipping_address_id: { type: id, class: INTERNAL, required: true }   # a create must send it; default: may be left out
actions:
  ORD-ACT-007:                  # <CODE>-ACT-<nnn>: the id waivers, findings and traces use
    name: cancel_order
    kind: command               # list, get, create, update, replace, delete, command, job, summary (base)
    verb: cancel
    entity: Order
    access: [{ permission: orders.cancel, scope: all }]   # or: public (no session)
    purposes: [CUSTOMER_SUPPORT]
    input: []                   # allowlists, never implied; an entry may be { name, field, of }
    output: [id, status, ...]
    errors: [ORDER_ALREADY_SHIPPED]
    exposure: [rest, mcp]
    auth: [cookie, bearer]      # the schemes it accepts (HDR-003); mcp needs bearer; a public action has none
    mcp_confirmation: true
    nfr: { critical: true }     # explicit on every action
```

## From a module to a spec

What the generator has to produce, and what `check_conformance.py` compares. Decided 2026-12-16.

**Server.** Always `servers: [{ url: /v1 }]`, a relative URL, and no `servers` on a path or an operation. The session cookie's name is not in the ontology: it is `session_cookie_name` of the service's `api-standards.config.yaml`.

**Operations.** One per action exposed on `rest`, `operationId` = the action's `name`. A module with at least one `job` action also has `GET /jobs/{job_id}` (`operationId: get_job`, `200` with the shared `JobResponse`, the auth schemes of its job actions).

**Required fields of a request body.** The body itself is always required.

| Body of | Required fields |
| --- | --- |
| `create`, `command`, `job` | the fields with `required: true` |
| `update` | none (JSON Merge Patch); inside a list, which is sent whole, the fields with `required: true` |
| `replace` | every field, at every level (MTH-005) |

**Failure statuses.** An operation declares exactly these, plus the status of every code in the action's `errors`:

| Status | Declared when |
| --- | --- |
| `400` | there is a request body, query parameters, `If-Match` or `Idempotency-Key`, or the module accepts both `cookie` and `bearer` (a request with both is refused, HDR-003) |
| `401` | always (public actions are not supported by the check yet) |
| `403` | every kind except `get`: a write checks `Origin` (HDR-003) and permission, a list can be refused as a whole; an item the caller may not read is a `404` |
| `404` | the path has the item's id (and on `GET /jobs/{job_id}`) |
| `409` | `nfr.critical: true` (`Idempotency-Key` reused or in progress, HDR-004) |
| `412` | the operation takes `If-Match` (HDR-005) |
| `413`, `422` | there is a request body |
| `429` | `nfr.rate_per_minute` is set; use the shared `TooManyRequests`, which has `Retry-After` |

`500` and `503` can come from any operation and are not declared.

```bash
python3 <api-standards>/ontology/check_conformance.py orders.ontology.yaml orders.openapi.yaml
```

Exit 0 they match, 1 they differ, 2 the comparison could not run or the module uses something it does not support yet (public actions, summaries, search and derived filters, `decimal` and `time` fields, input entries with `field` or `of`).

## Running the check

```bash
python3 <api-standards>/ontology/check_ontology.py ontology/
python3 <api-standards>/ontology/check_ontology.py ontology/ --emit findings/framework.ontology.jsonl   # for gate.py
```

Exit 0 no findings, 1 findings, 2 the check could not run (`ENG-001`). Needs only PyYAML. Tests: `python3 -m pytest ontology/ -q`.

## Boundary

This is tier 2 code. It may use tier 1 (`scripts/engine.py`, `errors/catalog.yaml`, `schemas/v1/common.yaml`); tier 1 never imports it ([purpose.md](../docs/purpose.md), section 12; `scripts/test_repo_boundaries.py`).

## Not done yet

- The generator, and wiring `check_ontology.py` into `check.py`, `api-checks.yml` and `init.py` (an `ontology` key in `api-standards.config.yaml`).
- `gate.py` reading `critical` and `sensitive` from the ontology to raise Group 2 and 3 to Group 1.
- The generator turning an action's `auth` into the operation's `security` (one requirement per scheme, HDR-003) and marking token issuers (`x-token-issuer`); login, refresh and logout are not actions of a module yet.
- Cross-field rules (`color_name` exactly when `main_color` is `OTHER`), state machines (which status allows which command) and computed values stay in prose (`condition`, `description`); the generator does not produce them.

## Trial on a real module (2026-12-14)

The orders module of a real service (single tenant, 10 actions with a public feedback link, a summary, search, decimals) was written in this meta-schema. It closed eight gaps of the first draft: several permissions with an own/all scope per action, several purposes, tenancy and deletion, input shapes that differ from the stored entity, public actions addressed by a secret, summaries, search and derived filters, and the `time` and `decimal` types with `pattern` and `format`. Its one finding, a free-text search over customer names and phones in the query string, led to a narrow API-08 exception (ONT-005: a search declared with `personal_data`, PII only, covered by the action's purposes, `q` masked in logs); with it the module passes.
