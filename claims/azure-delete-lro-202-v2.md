---
id: "azure-delete-lro-202-v2"
title: "In Azure's DELETE LRO pattern, DO return 202 Accepted when processing was successfully ini"
object_type: "claim"
status: "active"
statement: "In Azure's DELETE LRO pattern, DO return 202 Accepted when processing was successfully initiated, and YOU SHOULD NOT return any other 2xx from the initial request: return 202 and a status monitor even if processing completed before the initiating request returned."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["g-15", "g-16"]
evidence:
  - atom: "g-15"
    run: "api-design-261130"
    source: "raw-githubusercontent-com-microsoft-api-guidelines"
    evidence_uri: "_evidence/api-design-261130/sources/azure-guidelines.txt"
    quote: "**DO** return a `202-Accepted` status code from the request that initiates an LRO if the processing of the operation was successfully initiated.\n:warning: **YOU SHOULD NOT** return any other `2xx` status code from the initial request of an LRO -- return `202-Accepted` and a status monitor even if processing was completed before the initiating request returns."
  - atom: "g-16"
    run: "api-design-261130"
    source: "raw-githubusercontent-com-microsoft-api-guidelines"
    evidence_uri: "_evidence/api-design-261130/sources/azure-guidelines.txt"
    quote: "**DO** return a `202-Accepted` status code from the request that initiates an LRO action on a resource if the processing of the operation was successfully initiated.\n:warning: **YOU SHOULD NOT** return any other `2xx` status code from the initial request of an LRO -- return `202-Accepted` and a status monitor even if processing was completed before the initiating request returns."
link_types:
  - link_type: "supported-by"
    target_id: "raw-githubusercontent-com-microsoft-api-guidelines"
---

## Statement

In Azure's DELETE LRO pattern, DO return 202 Accepted when processing was successfully initiated, and YOU SHOULD NOT return any other 2xx from the initial request: return 202 and a status monitor even if processing completed before the initiating request returned.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
