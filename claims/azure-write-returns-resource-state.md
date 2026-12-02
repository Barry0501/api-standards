---
id: "azure-write-returns-resource-state"
title: "The Azure guidelines require returning the state of the resource after a PUT, PATCH, POST "
object_type: "claim"
status: "deprecated"
statement: "The Azure guidelines require returning the state of the resource after a PUT, PATCH, POST or GET operation, with 200 or 201."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["r2-15"]
evidence:
  - atom: "r2-15"
    run: "api-design-261130"
    source: "raw-githubusercontent-com-microsoft-api-guidelines"
    evidence_uri: "_evidence/api-design-261130/sources/azure-guidelines.txt"
    quote: "**DO** return the state of the resource after a PUT, PATCH, POST, or GET operation with a `200-OK` or `201-Created`."
link_types:
  - link_type: "supported-by"
    target_id: "raw-githubusercontent-com-microsoft-api-guidelines"
superseded_by: "azure-write-returns-resource-state-v2"
---

## Statement

The Azure guidelines require returning the state of the resource after a PUT, PATCH, POST or GET operation, with 200 or 201.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
