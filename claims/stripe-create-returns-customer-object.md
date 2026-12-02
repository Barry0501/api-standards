---
id: "stripe-create-returns-customer-object"
title: "Stripe's API reference says that creating a customer returns a customer object if the call"
object_type: "claim"
status: "active"
statement: "Stripe's API reference says that creating a customer returns a customer object if the call succeeds."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["r2-20"]
evidence:
  - atom: "r2-20"
    run: "api-design-261130"
    source: "docs-stripe-com-api-customers-create"
    evidence_uri: "_evidence/api-design-261130/sources/stripe-create-customer.txt"
    quote: "Returns a customer object if the call succeeded."
link_types:
  - link_type: "supported-by"
    target_id: "docs-stripe-com-api-customers-create"
---

## Statement

Stripe's API reference says that creating a customer returns a customer object if the call succeeds.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
