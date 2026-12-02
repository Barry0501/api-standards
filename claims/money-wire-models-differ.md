---
id: "money-wire-models-differ"
title: "Zalando chose a decimal amount for money, which differs from google.type.Money with separa"
object_type: "claim"
status: "deprecated"
statement: "Zalando chose a decimal amount for money, which differs from google.type.Money with separate integer units and nanos; the two are different wire models."
claim_type: "CONTRADICTION"
confidence: "HIGH"
atom_ids: ["c2"]
evidence:
  - atom: "c2"
    run: "api-gaps-261201b"
    source: "opensource-zalando-com-restful-api-guidelines"
    evidence_uri: "_evidence/api-gaps-261201b/sources/zalando-guidelines.txt"
    quote: "After discussing the pros and cons we’ve decided on \"decimal\" as our amount\nformat. It is not a standard OpenAPI format, but should help us to avoid parsing\nnumbers as float / doubles."
link_types:
  - link_type: "supported-by"
    target_id: "opensource-zalando-com-restful-api-guidelines"
  - link_type: "contradicts"
    target_id: "google-money-units-nanos-r2"
resolution: "Alternative designs from two publishers. A client written for one shape cannot read the other without conversion. The pack chooses neither; that is a team decision."
superseded_by: "money-models-precision-inference"
---

## Statement

Zalando chose a decimal amount for money, which differs from google.type.Money with separate integer units and nanos; the two are different wire models.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
