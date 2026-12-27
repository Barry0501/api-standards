# Ontology rules ONT-001 to ONT-008

Draft, phase 1 (2026-12-13; extended 2026-12-14 after a trial on a real module). These rules grade the ontology itself, not the API generated from it: a module file that breaks one cannot feed the generator. `ontology/check_ontology.py` checks all eight; every code is Group 1 (`rules/registry.yaml`, `policy: ontology`) and can never be waived. The shape of a file is [meta-schema.yaml](meta-schema.yaml); the shared layer is [base/base.ontology.yaml](base/base.ontology.yaml); the worked sample is [examples/orders.ontology.yaml](examples/orders.ontology.yaml).

The check sees whether the ontology is complete and consistent. Whether it is **true** (the right permission, the right class for a field, the right `critical` flag) is for the human ontology review (framework, "Protecting the control system itself").

<a id="ont-001"></a>
### ONT-001 The file matches the meta-schema

Every module file has `ontology: 1`, `layer: module`, `extends: base` and the keys of `$defs.module` in [meta-schema.yaml](meta-schema.yaml), with no unknown key. Names follow tier 1's case rules: module code three capitals (`ORD`), entities PascalCase, fields, action names and module name `snake_case`, purposes, classes, enum values and error codes `UPPER_SNAKE_CASE`, resources plural kebab-case, action ids `<CODE>-ACT-<nnn>`. The module states its `tenancy` (`multi` or `single`). Every field has a `type` and a `class`; every action has `name`, `kind`, `entity`, `access`, `exposure`, `nfr.critical` and `description`.

A file that breaks ONT-001 is not checked further.

<a id="ont-002"></a>
### ONT-002 Every id and name is unique

Across every file of the project: module codes, entity names, resources, action ids and action names are unique. An action id starts with its module's code. A resource entity never declares a base system field (`id`, `tenant_id`, `created_at`, `created_by`, `updated_at`, `updated_by`, `deleted_at`, `version`): the generator adds them (REL-002), `tenant_id` only with `tenancy: multi` and `deleted_at` only with `deletion: soft`.

An action id is what waivers, findings and traces name (`ontology.action_id`, API-32); once released, it is never reused for another action.

<a id="ont-003"></a>
### ONT-003 Every reference resolves

A field's `type` is a base type or `list`/`object`; `list` and `object` name an embedded entity (or, for `list`, a base type) in `of`; an `enum` has `values`; a limit (`max_length`, `pattern`, `format`, `minimum`, `maximum`, `scale`, `values`) is used only on a type that takes it, and a `pattern` compiles. Only base system fields take `only_when`. A field is `required: true` only where a client can send it: not a `read_only` or `internal` field, and not a field of an embedded entity that no request body contains.

A resource entity has `resource` and `deletion` (`soft`, `hard` or `never`); its `owner`, when set, is a read-only `id` field. An embedded entity has none of `resource`, `deletion`, `owner`, `versioned`; its `role` is `both` (default), `input` (only sent: never the `of` of a stored field) or `output` (only returned, through `returns`).

An action's `kind` is a base action kind, its `entity` a declared resource entity, and every field in `input`, `output`, `sort` and `filters` a field of that entity (with the system fields that apply). An input entry `{ name, field, of }` sends `field` under the body key `name`, and `of` replaces the field's own `of` by an embedded entity a client may send. A filter is a field, `{ field, as: date }` on a timestamp, `{ search: [string fields] }` (the shared `q`), or `{ name, derived: [VALUES] }` whose name is not a field. `returns` names an embedded entity that may be returned; `purposes` are declared purposes; `addressed_by` names a `SECRET` `string` field.

<a id="ont-004"></a>
### ONT-004 Every action has a permission and an exposure

`access` is `public` or a list of `{ permission, scope, condition? }`. Each permission is declared (API-02) and listed once per action; each scope is a base scope: `all` reaches every item of the tenant, `own` only the items whose `owner` field is the caller, so `own` needs an `owner` on the entity (API-05). Every declared permission is used.

A `public` action needs no session: it sets `nfr.rate_per_minute`, its limit per client (API-15), and is never on `mcp`. Only a public action is `addressed_by` a secret (a `SECRET` `string` field); every other action addresses an item by its id.

Every action is exposed on at least one base channel (`rest`, `mcp`) (API-01). A write exposed on `mcp` sets `mcp_confirmation: true`, so the MCP client asks the user before it runs.

<a id="ont-005"></a>
### ONT-005 Personal data is classified and tied to a purpose

Every field has a base `class`. A field of a class with `pii: true` (`PII`, `SENSITIVE`) lists the declared `purposes` it may serve; any other field lists none. An action whose `input`, `output` or `returns` reaches a personal data field, directly or inside an embedded entity, declares `purposes`; every such field allows at least one of them, and every one of them covers at least one such field, so an action lists no purpose it does not need (API-07). An action that reaches no personal data lists no purposes.

A personal data or `SECRET` field is never in `filters`, `sort` or a `search`, because those become query parameters (API-08). A `SECRET` field (a link token) is never in a response, the `returns` of a summary included.

**Exception: searching personal data.** A `search` may read `PII` fields when it says so: `{ search: [...], personal_data: { reason } }`. Then every searched personal field is of class `PII` (never `SENSITIVE` or `SECRET`), the action is not `public`, and the searched fields count as personal data the action touches, so its `purposes` must cover them. The generator marks the `q` parameter `x-pii: true`, so log redaction masks it in logs and traces (API-08, logs part). The risk accepted: the search text still passes through the URL, so browser history and any proxy that logs URLs can see it. Decided 2026-12-14 for staff screens that find a customer by name or phone.

`gate.py` will read `sensitive` from here to raise an action's Group 2 and 3 criteria to Group 1 (not built yet).

<a id="ont-006"></a>
### ONT-006 Error codes come from the catalog or the module

Every code in an action's `errors` is a shared code of `errors/catalog.yaml` or a code in the module's `errors`. A module code starts with the name of one of its entities in `UPPER_SNAKE_CASE` (`ORDER_...`, ERR-002), does not redefine a shared code, and is used by at least one action. The generator writes module codes into the service's `errors/catalog.yaml`; the shared codes each action kind needs (`VALIDATION_FAILED`, `NOT_FOUND`, `VERSION_CONFLICT` and so on) come from the kind and are not listed.

<a id="ont-007"></a>
### ONT-007 An action's shape matches its kind

The base `action_kinds` say what each kind takes and returns:

| Kind | Input | Output |
| --- | --- | --- |
| `list`, `get` | none | the fields in `output` (`list`: paginated) |
| `create`, `update` | at least one writable field | the fields in `output` |
| `replace` | every writable field (MTH-005) | the fields in `output` |
| `delete` | none | nothing (204) |
| `command` | the fields it names, `[]` for none; needs `verb` (URL-007) | the fields in `output` |
| `job` | the fields it names; needs `verb` and `nfr.async: true` (REL-006) | the shared Job |
| `summary` | none; needs `verb` | the embedded entity in `returns` |

`input` and `output` are allowlists (API-06): listed, never implied. A `create` takes every writable field marked `required: true`. A `get` returns `version` only from an entity with `versioned: true`, since HDR-005 then asks for `ETag` and `If-Match`. A client never sends a `read_only` or `internal` field; a response never holds an `internal` one (API-03). Every string a client can send has `max_length` and every list `max_items` (API-14). A body key appears once, and a field is set by one body key. Only a `list` or `summary` takes `filters`, only a `list` takes `sort`, only an item kind is `addressed_by`. An entity with `deletion: never` has no `delete` action. A read is never `critical`; `nfr.async` is true exactly for a `job`.

<a id="ont-008"></a>
### ONT-008 Every action declares the auth schemes it accepts

An action that is not public declares `auth`: the base auth schemes it accepts (`cookie`, `bearer`), each listed once (HDR-003). A public action declares none. Each base channel names the schemes its callers can send: `rest` both, `mcp` only `bearer`, since an MCP server is not a browser. For every channel in `exposure` the action accepts at least one scheme of that channel, so an action on `mcp` accepts `bearer`; and every scheme in `auth` can be sent on at least one exposed channel. `cookie` alone means the action takes no bearer token; add `bearer` only when a mobile app, an MCP server or another service calls it.

Which scheme a request may carry, and how it is checked on the wire, is tier 1's HDR-003. There is no key that turns bearer on: an action accepts it by listing `bearer`.

## Names that tier 1 would refuse

Not an ONT rule: the checker also reports, under tier 1's own codes and pointing at the ontology, the names that the generated spec would be refused for: `URL-003`, `URL-004`, `MTH-003`, `HDR-003`, `RES-004`, `GEN-002`, `COL-003`, `COL-005`, `DAT-002`, `DAT-003`, `DAT-005`, `DAT-006`. `plural_allowlist` and `session_cookie_name` come from the service's config (`--config`, else the one in the current directory). Not every tier 1 finding can be foreseen this way: the check of the generated spec still runs.
