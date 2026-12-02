---
id: "aip132-list-response-one-repeated-field"
title: "AIP-132 requires a List response message to include one repeated field for the returned re"
object_type: "claim"
status: "active"
statement: "AIP-132 requires a List response message to include one repeated field for the returned resources, and says it should have no other repeated fields unless another AIP describes them."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["r2-59"]
evidence:
  - atom: "r2-59"
    run: "api-design-261130"
    source: "google-aip-dev-132"
    evidence_uri: "_evidence/api-design-261130/sources/aip-132.txt"
    quote: "The response message must include one repeated field corresponding to the\nresources being returned, and should not include any other repeated\nfields unless described in another AIP"
link_types:
  - link_type: "supported-by"
    target_id: "google-aip-dev-132"
---

## Statement

AIP-132 requires a List response message to include one repeated field for the returned resources, and says it should have no other repeated fields unless another AIP describes them.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
