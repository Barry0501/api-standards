---
id: "oasdiff-detects-breaking-changes-r3"
title: "oasdiff describes itself as a command-line tool that compares OpenAPI specs and detects br"
object_type: "claim"
status: "deprecated"
statement: "oasdiff describes itself as a command-line tool that compares OpenAPI specs and detects breaking changes. Its documentation says a check's severity can be raised or lowered and a check can be disabled, so results depend on that configuration."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["q15", "q15b"]
evidence:
  - atom: "q15"
    run: "api-gaps-261201b"
    source: "raw-githubusercontent-com-oasdiff-oasdiff"
    evidence_uri: "_evidence/api-gaps-261201b/sources/oasdiff-readme.txt"
    quote: "Command-line tool to compare and detect breaking changes in OpenAPI specs."
  - atom: "q15b"
    run: "api-gaps-261201b"
    source: "raw-githubusercontent-com-oasdiff-oasdiff"
    evidence_uri: "_evidence/api-gaps-261201b/sources/oasdiff-readme.txt"
    quote: "[Customize severity levels](SEVERITY-LEVELS.md): raise, lower or disable a check"
link_types:
  - link_type: "supported-by"
    target_id: "raw-githubusercontent-com-oasdiff-oasdiff"
superseded_by: "oasdiff-detects-breaking-changes-v4"
---

## Statement

oasdiff describes itself as a command-line tool that compares OpenAPI specs and detects breaking changes. Its documentation says a check's severity can be raised or lowered and a check can be disabled, so results depend on that configuration.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
