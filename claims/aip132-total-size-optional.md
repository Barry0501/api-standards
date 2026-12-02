---
id: "aip132-total-size-optional"
title: "AIP-132 permits an optional total_size field in a List response."
object_type: "claim"
status: "active"
statement: "AIP-132 permits an optional total_size field in a List response."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["r2-61"]
evidence:
  - atom: "r2-61"
    run: "api-design-261130"
    source: "google-aip-dev-132"
    evidence_uri: "_evidence/api-design-261130/sources/aip-132.txt"
    quote: "The message may include a int32 total_size (or int64 total_size)\nfield with the number of items in the collection."
link_types:
  - link_type: "supported-by"
    target_id: "google-aip-dev-132"
---

## Statement

AIP-132 permits an optional total_size field in a List response.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
