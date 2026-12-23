---
name: query-first
description: Use before editing a project's ontology (adding a field, an action or an entity to an API built from *.ontology.yaml) - ask the graph which rules, names and places the change touches, then write.
---

# Query before you write

For a change to a module of the ontology. Run it from the service repo root, before the first edit. It does not replace reading `docs/rules.md`, the project's own rules or the check.

1. Build the graph, and again after every edit of a source (a stale graph is refused):

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/graph/graph.py" build --service .
   ```

2. Ask the question of your change. Names match exactly. Put the queries on your task list as its first step, before any edit.

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/graph/graph.py" query add-field Order --type money --service .
   python3 "${CLAUDE_PLUGIN_ROOT}/graph/graph.py" query add-action Invoice --kind command --critical --service .
   python3 "${CLAUDE_PLUGIN_ROOT}/graph/graph.py" query add-entity Coupon --module operations --service .
   ```

   Pass `--type` (and `--of` for a list) and `--class PII` or `SECRET` when you know them. A new entity: ask `add-entity`, declare it, build, then ask `add-action` for each action.

3. Read the rule text of **every** code in the answer: `docs/rules.md`, `ontology/rules.md`, `docs/framework.md`, and for the project's codes the `doc` of `project_rules`. The list gives titles only. Also check the codes under "not linked". Codes under "Left out" are rules about other entities: read one only if your change reaches its entity after all.
4. Before you write, note for each rule of the project and each Group 1 rule how your change meets it. A rule you cannot meet, or a request that a rule forbids, goes to the user; do not drop either silently.
5. Edit the ontology, then regenerate and check as the `api-workflow` skill says.

In your report, give each query command you ran and its exit code, or say why none ran.

Exit 2 means no answer (no graph, a stale graph, an unknown name): fix the call. If it cannot work, say so in your report and go on without it.
