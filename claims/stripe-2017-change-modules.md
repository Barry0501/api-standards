---
id: "stripe-2017-change-modules"
title: "Stripe's 2017 post says each backwards-incompatible change is encapsulated in a version ch"
object_type: "claim"
status: "active"
statement: "Stripe's 2017 post says each backwards-incompatible change is encapsulated in a version change module defining its documentation, a transformation and the eligible resource types."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["a36"]
evidence:
  - atom: "a36"
    run: "api-design-261130"
    source: "stripe-com-blog-api-versioning"
    evidence_uri: "_evidence/api-design-261130/sources/stripe-versioning.txt"
    quote: "When we need to make a backwards-incompatible change, we encapsulate it in a version change module which defines documentation about the change, a transformation, and the set of API resource types that are eligible to be modified:"
link_types:
  - link_type: "supported-by"
    target_id: "stripe-com-blog-api-versioning"
---

## Statement

Stripe's 2017 post says each backwards-incompatible change is encapsulated in a version change module defining its documentation, a transformation and the eligible resource types.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
