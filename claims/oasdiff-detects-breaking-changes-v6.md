---
id: "oasdiff-detects-breaking-changes-v6"
title: "oasdiff documents ways to change what a run reports: raise, lower or disable a check, igno"
object_type: "claim"
status: "deprecated"
statement: "oasdiff documents ways to change what a run reports: raise, lower or disable a check, ignore specific accepted breaking changes, exclude kinds of changes, opt in to reporting changes in x-* fields, and exclude specific extension names when extensions are tracked."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["g-05"]
evidence:
  - atom: "g-05"
    run: "api-design-261130"
    source: "raw-githubusercontent-com-oasdiff-oasdiff"
    evidence_uri: "_evidence/api-design-261130/sources/oasdiff-readme.txt"
    quote: "[Customize severity levels](SEVERITY-LEVELS.md): raise, lower or disable a check\n- [Ignore specific breaking changes](IGNORING-CHANGES.md): list the changes you accept in a file\n- [Exclude certain kinds of changes](DIFF.md#excluding-specific-kinds-of-changes): e.g. ignore description-only edits\n- [Track OpenAPI extensions](DIFF.md#openapi-extensions): opt in to reporting changes in `x-*` fields\n- [Exclude specific extension names](DIFF.md#excluding-specific-extension-names): when extensions are tracked, skip ones you don't care about"
link_types:
  - link_type: "supported-by"
    target_id: "raw-githubusercontent-com-oasdiff-oasdiff"
superseded_by: "oasdiff-detects-breaking-changes-v7"
---

## Statement

oasdiff documents ways to change what a run reports: raise, lower or disable a check, ignore specific accepted breaking changes, exclude kinds of changes, opt in to reporting changes in x-* fields, and exclude specific extension names when extensions are tracked.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
