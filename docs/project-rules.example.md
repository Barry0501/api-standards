# ACME API rules (project rules)

Place in the service repo inside `project_rules.dir`, e.g. `standards/project/rules.md`, and name it in
`project_rules.doc` of `api-standards.config.yaml`. These rules are added to the api-standards conventions (`docs/rules.md` of api-standards);
they never replace, relax or turn off one of them. When this file and `docs/rules.md` differ, `docs/rules.md` wins:
change or drop the rule here, or propose the change to api-standards.

Every rule has a heading with its code (`<prefix>-NNN`, the prefix from `project_rules.prefix`), and every code has an
entry in the project registry (`project_rules.registry`), which sets its group and who scans it. The check fails
(exit 2) when the two differ.

### ACM-001 Every operation has a summary

**Scan:** CI (the project's Spectral ruleset, rule `acm-001`)

Every operation in the spec has a non-empty `summary`, written as a short imperative phrase ("Cancel an order").

### ACM-002 A list endpoint states its default sort order

**Scan:** AI

The `description` of every list operation says which order the items come in when the client sends no `sort`.
The independent review grades it; no command checks it.
