---
id: "oasdiff-detects-breaking-changes-v7"
title: "oasdiff describes itself as a command-line tool to compare and detect breaking changes in "
object_type: "claim"
status: "active"
statement: "oasdiff describes itself as a command-line tool to compare and detect breaking changes in OpenAPI specs, and its documentation lists ways to change what a run reports: raise, lower or disable a check, ignore accepted breaking changes, exclude kinds of changes, opt in to reporting changes in x-* fields, and exclude specific extension names when extensions are tracked."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["g-29", "g-31"]
evidence:
  - atom: "g-29"
    run: "api-design-261130"
    source: "raw-githubusercontent-com-oasdiff-oasdiff"
    evidence_uri: "_evidence/api-design-261130/sources/oasdiff-readme.txt"
    quote: "Command-line tool to compare and detect breaking changes in OpenAPI specs."
  - atom: "g-31"
    run: "api-design-261130"
    source: "raw-githubusercontent-com-oasdiff-oasdiff"
    evidence_uri: "_evidence/api-design-261130/sources/oasdiff-readme.txt"
    quote: "[Customize severity levels](SEVERITY-LEVELS.md): raise, lower or disable a check\n- [Ignore specific breaking changes](IGNORING-CHANGES.md): list the changes you accept in a file\n- [Exclude certain kinds of changes](DIFF.md#excluding-specific-kinds-of-changes): e.g. ignore description-only edits\n- [Track OpenAPI extensions](DIFF.md#openapi-extensions): opt in to reporting changes in `x-*` fields\n- [Exclude specific extension names](DIFF.md#excluding-specific-extension-names): when extensions are tracked, skip ones you don't care about"
link_types:
  - link_type: "supported-by"
    target_id: "raw-githubusercontent-com-oasdiff-oasdiff"
---

## Statement

oasdiff describes itself as a command-line tool to compare and detect breaking changes in OpenAPI specs, and its documentation lists ways to change what a run reports: raise, lower or disable a check, ignore accepted breaking changes, exclude kinds of changes, opt in to reporting changes in x-* fields, and exclude specific extension names when extensions are tracked.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
