# Purpose

**Help coding agents write APIs that follow a project's API conventions and ontology, instead of generic defaults.** (R-063)

> Onboard your project's APIs into one standard ontology, then let agents build APIs on it.

This is the target, not the current state: of step 1 below only an inventory and the owner's questions exist (`scripts/onboard.py`), step 2 is not built, the ontology and the generator are drafts, and the skills run on Claude Code only. Design and decisions: [design.md](design.md). Next steps: [roadmap.md](roadmap.md).

## The problem

Given the same request, an agent writes it differently each time: resource names, error codes, pagination, authorization. An agent follows a rule that exists only as text some of the time, and no person reads every line.

## The core

| | API conventions | Ontology |
|---|---|---|
| Answers | What the API **looks like** | What the API **does** |
| Holds | URLs, methods, statuses, errors, data, pagination, headers | Resources, actions, data types, who may call, which data is exposed |
| Scope | Shared by every project: the floor | One per project, extending the `base` ontology |

The ontology decides **what**, the conventions decide the **shape**, and the generator puts the two together into the spec.

## How: three steps

1. **Read what the project already has:** code, OpenAPI specs, error codes, migrations, its API standard, its terms.
2. **Compile it into one source of truth:** the ontology, the error catalog, the configuration and the project's own rules (what its APIs always do and never do). The AI proposes, a person approves.
3. **Let the agent work from that source:** it loads the context before each task, uses the names in the ontology, has the generator build the frame, writes the business logic, passes the gate, and a second agent reviews the result.

## Principles

- **Knowledge and tools are separate.** The model reads Markdown. The checking tools call no model, and the same input gives the same result.
- **A rule that blocks a merge has a machine check.** What code can generate, code generates.
- **Nobody edits a generated file by hand.** Change the source and generate again.
- **The AI proposes, a person decides.** An agent does not change a rule, add a waiver or approve an ontology on its own.
- **Be honest.** A step that did not run is not a pass. Checking a spec does not prove authorization or security.

## Not goals

- Writing the spec by hand first.
- Having many rules or many tools.
- Letting a project replace the shared conventions with its own. A project may only add rules.

## Measure of success

On a real project: one module is onboarded into the ontology, an agent adds a new action that passes the gate without a person fixing it by hand, and the number of violations in the running API goes down.
