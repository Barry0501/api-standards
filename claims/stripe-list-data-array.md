---
id: "stripe-list-data-array"
title: "In Stripe's v1 list response format, the data member is an array holding the response elem"
object_type: "claim"
status: "active"
statement: "In Stripe's v1 list response format, the data member is an array holding the response elements, paginated by the request parameters."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["r2-66"]
evidence:
  - atom: "r2-66"
    run: "api-design-261130"
    source: "docs-stripe-com-api-pagination"
    evidence_uri: "_evidence/api-design-261130/sources/stripe-pagination.txt"
    quote: "An array containing the actual response elements, paginated by any request parameters."
link_types:
  - link_type: "supported-by"
    target_id: "docs-stripe-com-api-pagination"
---

## Statement

In Stripe's v1 list response format, the data member is an array holding the response elements, paginated by the request parameters.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
