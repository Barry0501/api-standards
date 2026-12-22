# Ontology (tier 2, draft phase 1)

The ontology says what an API does, who may call it and which data it may expose. The [generator](../generator/generate.py) turns it into the OpenAPI spec (DTOs and handler skeletons are not generated yet); tier 1 then checks that spec like any other. This directory holds what every organisation shares; a project's own ontology lives in its repo, under `ontology/`, and `extends: base`.

| File | What it is |
| --- | --- |
| [meta-schema.yaml](meta-schema.yaml) | The shape of every ontology file, version 1 (`$defs.base`, `$defs.module`) |
| [base/base.ontology.yaml](base/base.ontology.yaml) | The `base` layer: types (mapped to `schemas/v1/common.yaml`), data classes, system fields, action kinds, access scopes, auth schemes, channels. Nothing specific to one organisation |
| [rules.md](rules.md) | Rules `ONT-001` to `ONT-008` on the ontology itself, all Group 1 |
| [check_ontology.py](check_ontology.py) | Checks a project's ontology files against the meta-schema and the eight rules |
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

**Server.** Always `servers: [{ url: /v1 }]`, a relative URL, and no `servers` on a path or an operation. The session cookie's name is not in the ontology: it is `session_cookie_name` of the service's `api-standards config`.

**Operations.** One per action exposed on `rest`, `operationId` = the action's `name`. A module with at least one `job` action also has `GET /jobs/{job_id}` (`operationId: get_job`, `200` with the shared `JobResponse`, the auth schemes of its job actions).

**Required fields of a request body.** The body itself is always required.

| Body of | Required fields |
| --- | --- |
| `create`, `command`, `job` | the fields with `required: true` |
| `update` | none (JSON Merge Patch); inside a list, which is sent whole, the fields with `required: true` |
| `replace` | every field, at every level (MTH-005) |

**Fields that may be null.** `type: [..., "null"]` for plain types, `anyOf: [{ $ref }, { type: "null" }]` for a `timestamp`. An `id` is `type: [string, "null"]` and a `date` the same with `format: date`, inline: tier 1's DAT-003 and DAT-006 do not look through `anyOf`. A `money` that may be null is `anyOf: [{ $ref: Money }, { type: "null" }]`, the one such form DAT-005 accepts.

**Public actions** have `security: []` and `x-public: true`. One with `addressed_by` takes that secret in the path instead of the id, as `{<entity>_<field>}` (`{order_feedback_token}`; the field name alone when it already starts so). Two paths that differ only in the parameter name are refused. A public `job`, and a module with only public actions, are not supported.

**Summaries** are `GET /<resource>/<verb>`, `200` with `{ data }` of the `returns` entity, not paginated. A verb that is not plural needs an entry in `plural_allowlist` (URL-003).

**Query filters.** `search` is `q`, 1 to 200 characters, marked `x-pii` with `personal_data`. A derived filter is its `name`, listing its values. `{ field, as: date }` and a `date` field are `<field>_from` and `<field>_to` with the shared `Date`.

**Types.** `decimal` is `type: number`, `scale` is `multipleOf`. `time` is a string with the pattern `HH:MM`. An input entry `{ name, field, of }` is the body key `name` with the schema of `field`, its items those of `of`.

**Failure statuses.** An operation declares exactly these, plus the status of every code in the action's `errors`:

| Status | Declared when |
| --- | --- |
| `400` | there is a request body, query parameters or filters, `If-Match` or `Idempotency-Key`, or the module accepts both `cookie` and `bearer` and the action is not public (a request with both is refused, HDR-003) |
| `401` | the action is not public |
| `403` | every kind except `get`: a write checks `Origin` (HDR-003) and permission, a list or summary can be refused as a whole (not a public one); an item the caller may not read is a `404` |
| `404` | the path has the item's id (and on `GET /jobs/{job_id}`) |
| `409` | `nfr.critical: true` (`Idempotency-Key` reused or in progress, HDR-004) |
| `412` | the operation takes `If-Match` (HDR-005) |
| `413`, `422` | there is a request body |
| `429` | `nfr.rate_per_minute` is set; use the shared `TooManyRequests`, which has `Retry-After` |

`500` and `503` can come from any operation and are not declared.

```bash
python3 <api-standards>/ontology/check_conformance.py orders.ontology.yaml orders.openapi.yaml
```

Exit 0 they match, 1 they differ, 2 the comparison could not run or the module uses something it does not support yet (a filter on an id, integer or boolean field, a list of scalars, a public job).

## Running the check

```bash
python3 <api-standards>/ontology/check_ontology.py ontology/
python3 <api-standards>/ontology/check_ontology.py ontology/ --emit findings/framework.ontology.jsonl   # for gate.py
```

Exit 0 no findings, 1 findings, 2 the check could not run (`ENG-001`). In a directory, every module file is named `<name>.ontology.yaml`: another `.yaml` or `.yml` file, a file with `.ontology` in its name, a subdirectory that is a symbolic link or cannot be read: each is reported as `ENG-001` instead of being passed over. Hidden files, `*~` files and specs the generator wrote are left alone. Needs only PyYAML. Tests: `python3 -m pytest ontology/ -q`.

## Boundary

This is tier 2 code. It may use tier 1 (`scripts/engine.py`, `errors/catalog.yaml`, `schemas/v1/common.yaml`); tier 1 never imports it ([design.md](../docs/design.md), section 12; `scripts/test_repo_boundaries.py`).

## Using it in a service

Needs a release after `v1.9.0`: `v1.9.0` has no generator and refuses the `ontology` key (exit 2).

1. Put the modules in `ontology/` and name the directory in `api-standards/config.yaml`:
   ```yaml
   specs:
     - name: orders
       path: api/orders.openapi.yaml      # every generated spec is listed, so tier 1 checks it
   ontology:
     dir: ontology
     out: api                             # default
   ```
2. Generate, and commit what it writes (the specs, and the modules' error codes in `api-standards/errors.yaml`):
   ```bash
   python3 <api-standards>/generator/generate.py --service .
   ```
3. Run `check.py` as before. With the key it has one more stage, `base.generate`, required, locally and in `api-checks.yml`: the ontology is valid (`ONT-xxx`), and every generated spec is exactly what the ontology gives (`GEN-001`: a hand edit, a stale file, a missing file, a file no module gives any more, a file not listed under `specs`, a module error code missing from the catalog).

To change the API, change the ontology and run step 2 again. A spec that was not generated (an integration API, old code) stays hand-written beside them; the generator never overwrites a file without its header. [generator/examples/orders.openapi.yaml](../generator/examples/orders.openapi.yaml) is what the sample module generates; after a change to the generator or the sample, write it again:

```bash
python3 generator/generate.py ontology/examples/orders.ontology.yaml --out generator/examples --common schemas/v1/common.yaml
```

## Not done yet

- `init.py` setting up the `ontology` key.
- `gate.py` reading `critical` and `sensitive` from the ontology to raise Group 2 and 3 to Group 1.
- Token issuers (`x-token-issuer`): login, refresh and logout are not actions of a module yet.
- Cross-field rules (`color_name` exactly when `main_color` is `OTHER`), state machines (which status allows which command) and computed values stay in prose (`condition`, `description`); the generator does not produce them.

## Trial on a real module (2026-12-14)

The orders module of a real service (single tenant, 10 actions with a public feedback link, a summary, search, decimals) was written in this meta-schema. It closed eight gaps of the first draft: several permissions with an own/all scope per action, several purposes, tenancy and deletion, input shapes that differ from the stored entity, public actions addressed by a secret, summaries, search and derived filters, and the `time` and `decimal` types with `pattern` and `format`. Its one finding, a free-text search over customer names and phones in the query string, led to a narrow API-08 exception (ONT-005: a search declared with `personal_data`, PII only, covered by the action's purposes, `q` masked in logs); with it the module passes.
