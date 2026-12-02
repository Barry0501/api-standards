---
id: "oasdiff-detects-breaking-changes-v4"
title: "oasdiff describes itself as a command-line tool that compares OpenAPI specs and detects br"
object_type: "claim"
status: "deprecated"
statement: "oasdiff describes itself as a command-line tool that compares OpenAPI specs and detects breaking changes. Its documentation lists ways to change what a run reports: raise, lower or disable a check's severity, list accepted changes to ignore, exclude kinds of changes, and opt in to tracking x-* extensions."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["b4-11", "b4-12", "r2-83"]
evidence:
  - atom: "b4-11"
    run: "api-design-261130"
    source: "raw-githubusercontent-com-oasdiff-oasdiff"
    evidence_uri: "_evidence/api-design-261130/sources/oasdiff-readme.txt"
    quote: "Command-line tool to compare and detect breaking changes in OpenAPI specs."
  - atom: "b4-12"
    run: "api-design-261130"
    source: "raw-githubusercontent-com-oasdiff-oasdiff"
    evidence_uri: "_evidence/api-design-261130/sources/oasdiff-readme.txt"
    quote: "[Customize severity levels](SEVERITY-LEVELS.md): raise, lower or disable a check"
  - atom: "r2-83"
    run: "api-design-261130"
    source: "raw-githubusercontent-com-oasdiff-oasdiff"
    evidence_uri: "_evidence/api-design-261130/sources/oasdiff-readme.txt"
    quote: "[Ignore specific breaking changes](IGNORING-CHANGES.md): list the changes you accept in a file\n- [Exclude certain kinds of changes](DIFF.md#excluding-specific-kinds-of-changes): e.g. ignore description-only edits\n- [Track OpenAPI extensions](DIFF.md#openapi-extensions): opt in to reporting changes in `x-*` fields"
link_types:
  - link_type: "supported-by"
    target_id: "raw-githubusercontent-com-oasdiff-oasdiff"
superseded_by: "oasdiff-detects-breaking-changes-v6"
---

## Statement

oasdiff describes itself as a command-line tool that compares OpenAPI specs and detects breaking changes. Its documentation lists ways to change what a run reports: raise, lower or disable a check's severity, list accepted changes to ignore, exclude kinds of changes, and opt in to tracking x-* extensions.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
