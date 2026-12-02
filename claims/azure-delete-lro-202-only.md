---
id: "azure-delete-lro-202-only"
title: "In Azure's long-running DELETE and action patterns, the initial request should return 202 "
object_type: "claim"
status: "deprecated"
statement: "In Azure's long-running DELETE and action patterns, the initial request should return 202 with a status monitor, and no other 2xx, even if processing finished before it returned."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["r2-42"]
evidence:
  - atom: "r2-42"
    run: "api-design-261130"
    source: "raw-githubusercontent-com-microsoft-api-guidelines"
    evidence_uri: "_evidence/api-design-261130/sources/azure-guidelines.txt"
    quote: "**YOU SHOULD NOT** return any other `2xx` status code from the initial request of an LRO -- return `202-Accepted` and a status monitor even if processing was completed before the initiating request returns."
link_types:
  - link_type: "supported-by"
    target_id: "raw-githubusercontent-com-microsoft-api-guidelines"
superseded_by: "azure-delete-lro-202-v2"
---

## Statement

In Azure's long-running DELETE and action patterns, the initial request should return 202 with a status monitor, and no other 2xx, even if processing finished before it returned.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
