# Graph (tier 2, roadmap phase 3)

A graph built by a machine from the sources people write: the project's `*.ontology.yaml`, the base layer, `rules/registry.yaml`, `CONTEXT.md` and the active rulings of `rulings.json`. An agent asks it what a change touches before it writes.

```bash
python3 <api-standards>/graph/graph.py build --ontology ontology/
python3 <api-standards>/graph/graph.py lint  --ontology ontology/
python3 <api-standards>/graph/graph.py query add-field Order --type money --ontology ontology/
python3 <api-standards>/graph/graph.py query add-action Order --kind command --critical --ontology ontology/
python3 <api-standards>/graph/graph.py query add-entity Invoice --module orders --ontology ontology/
python3 <api-standards>/graph/graph.py query show rule:DAT-005 --ontology ontology/
```

The graph is written to `.api-standards/graph.json`, with `--service` to the service's output folder (`--graph` for another place). Exit 0 done, 1 findings (an invalid ontology, a broken link), 2 no answer (no graph, a stale or hand-edited graph, an unknown name).

`add-field` answers with: the actions of the entity, and of every entity that embeds it, with where the field could go; the rules selected by the targets of the change; the rules of those operations by action kind; the rules that no target links, listed so they are not lost; the terms; the rulings on the selected rules.

- `--type list --of money` says what a list holds. `--class SECRET` or `PII` removes the places `ONT-005` refuses.
- Names match exactly. `order` and `Orders` are not `Order`.
- A query builds the graph again and compares: any difference is refused.
- Which targets a change selects, and which terms it uses (`TERMS`), are fixed in `graph.py`. They are a choice, not something the sources say.

## Service and project rules

With `--service <root>` the ontology directory comes from the service's config and its project rules are in the answers. A project rule is selected when its registry entry has `applies_to` with targets of `rules/registry.yaml`; otherwise it is listed as not linked.

## Rules about some entities

A project rule with `entities: [Order, ...]` in its registry is left out of a question about other entities, and the answer lists its code under "Left out". The entities of a question are the one asked about, those that hold it (`add-field`) or that it holds (`add-action`), and those of the actions the change touches, sends or returns. Where the change may hold a value object that is not named yet (a `list` or `object` field without `--of`, a new write or summary action), the rules of every embedded entity stay. A name no module declares keeps the rule in every answer, and `lint` says it. Rules of api-standards are about every entity.

## Not done yet

- The `ENG` rules have no `applies_to`: they are about the check, not about an API.
- The skill that makes an agent query before it writes is phase 4.
