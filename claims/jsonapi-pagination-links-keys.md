---
id: "jsonapi-pagination-links-keys"
title: "In JSON:API pagination, an unavailable link is shown by omitting its key or giving it a nu"
object_type: "claim"
status: "active"
statement: "In JSON:API pagination, an unavailable link is shown by omitting its key or giving it a null value."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["r2-58"]
evidence:
  - atom: "r2-58"
    run: "api-design-261130"
    source: "jsonapi-org-format"
    evidence_uri: "_evidence/api-design-261130/sources/jsonapi-format.txt"
    quote: "Keys MUST either be omitted or have a null value to indicate that a\nparticular link is unavailable."
link_types:
  - link_type: "supported-by"
    target_id: "jsonapi-org-format"
---

## Statement

In JSON:API pagination, an unavailable link is shown by omitting its key or giving it a null value.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
