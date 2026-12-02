---
id: "azure-no-total-count"
title: "The Azure guidelines say not to return a count of all objects in a collection, because it "
object_type: "claim"
status: "deprecated"
statement: "The Azure guidelines say not to return a count of all objects in a collection, because it may be expensive to compute."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["r2-65"]
evidence:
  - atom: "r2-65"
    run: "api-design-261130"
    source: "raw-githubusercontent-com-microsoft-api-guidelines"
    evidence_uri: "_evidence/api-design-261130/sources/azure-guidelines.txt"
    quote: "**YOU SHOULD NOT** return a `count` of all objects in the collection as this may be expensive to compute."
link_types:
  - link_type: "supported-by"
    target_id: "raw-githubusercontent-com-microsoft-api-guidelines"
superseded_by: "azure-no-total-count-v2"
---

## Statement

The Azure guidelines say not to return a count of all objects in a collection, because it may be expensive to compute.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
