---
id: "stripe-2017-breaking-fields"
title: "Stripe's 2017 post calls replacing a response field that clients depend on backwards-incom"
object_type: "claim"
status: "active"
statement: "Stripe's 2017 post calls replacing a response field that clients depend on backwards-incompatible, and says Stripe avoids this: existing fields should stay, with the same type and name."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["a35"]
evidence:
  - atom: "a35"
    run: "api-design-261130"
    source: "stripe-com-blog-api-versioning"
    evidence_uri: "_evidence/api-design-261130/sources/stripe-versioning.txt"
    quote: "This type of change is backwards-incompatible, and we avoid making them. Fields that were present before should stay present, and fields should always preserve their same type and name."
link_types:
  - link_type: "supported-by"
    target_id: "stripe-com-blog-api-versioning"
---

## Statement

Stripe's 2017 post calls replacing a response field that clients depend on backwards-incompatible, and says Stripe avoids this: existing fields should stay, with the same type and name.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
