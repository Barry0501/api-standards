---
id: "jsonapi-primary-data-shape"
title: "JSON:API requires a logical collection of resources to be an array, even when it has one i"
object_type: "claim"
status: "active"
statement: "JSON:API requires a logical collection of resources to be an array, even when it has one item or none."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["r2-57"]
evidence:
  - atom: "r2-57"
    run: "api-design-261130"
    source: "jsonapi-org-format"
    evidence_uri: "_evidence/api-design-261130/sources/jsonapi-format.txt"
    quote: "A logical collection of resources MUST be represented as an array, even if\nit only contains one item or is empty."
link_types:
  - link_type: "supported-by"
    target_id: "jsonapi-org-format"
---

## Statement

JSON:API requires a logical collection of resources to be an array, even when it has one item or none.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
