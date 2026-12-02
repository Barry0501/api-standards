---
id: "azure-no-total-count-v2"
title: "The Azure guidelines say a service should not return a count of all objects in the collect"
object_type: "claim"
status: "active"
statement: "The Azure guidelines say a service should not return a count of all objects in the collection, as this may be expensive to compute."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["g-20"]
evidence:
  - atom: "g-20"
    run: "api-design-261130"
    source: "raw-githubusercontent-com-microsoft-api-guidelines"
    evidence_uri: "_evidence/api-design-261130/sources/azure-guidelines.txt"
    quote: "**YOU SHOULD NOT** return a `count` of all objects in the collection as this may be expensive to compute."
link_types:
  - link_type: "supported-by"
    target_id: "raw-githubusercontent-com-microsoft-api-guidelines"
---

## Statement

The Azure guidelines say a service should not return a count of all objects in the collection, as this may be expensive to compute.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
