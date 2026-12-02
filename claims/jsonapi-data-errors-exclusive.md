---
id: "jsonapi-data-errors-exclusive"
title: "JSON:API forbids the top-level data and errors members from appearing in the same document"
object_type: "claim"
status: "active"
statement: "JSON:API forbids the top-level data and errors members from appearing in the same document."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["r2-56"]
evidence:
  - atom: "r2-56"
    run: "api-design-261130"
    source: "jsonapi-org-format"
    evidence_uri: "_evidence/api-design-261130/sources/jsonapi-format.txt"
    quote: "The members data and errors MUST NOT coexist in the same document."
link_types:
  - link_type: "supported-by"
    target_id: "jsonapi-org-format"
---

## Statement

JSON:API forbids the top-level data and errors members from appearing in the same document.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
