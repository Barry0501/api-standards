---
id: "stripe-list-has-more"
title: "In Stripe's v1 list response format, has_more says whether more elements follow; false mea"
object_type: "claim"
status: "active"
statement: "In Stripe's v1 list response format, has_more says whether more elements follow; false means the end of the list."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["r2-67"]
evidence:
  - atom: "r2-67"
    run: "api-design-261130"
    source: "docs-stripe-com-api-pagination"
    evidence_uri: "_evidence/api-design-261130/sources/stripe-pagination.txt"
    quote: "Whether or not there are more elements available after this set. If false, this set comprises the end of the list."
link_types:
  - link_type: "supported-by"
    target_id: "docs-stripe-com-api-pagination"
---

## Statement

In Stripe's v1 list response format, has_more says whether more elements follow; false means the end of the list.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
