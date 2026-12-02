---
id: "azure-write-returns-resource-state-v2"
title: "The Azure guidelines require 202 when a PUT, POST or DELETE completes asynchronously, and,"
object_type: "claim"
status: "active"
statement: "The Azure guidelines require 202 when a PUT, POST or DELETE completes asynchronously, and, separately, return of the resource state with 200 or 201 after a PUT, PATCH, POST or GET operation."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["f-01"]
evidence:
  - atom: "f-01"
    run: "api-design-261130"
    source: "raw-githubusercontent-com-microsoft-api-guidelines"
    evidence_uri: "_evidence/api-design-261130/sources/azure-guidelines.txt"
    quote: "**DO** return status code `202-Accepted` and follow the guidance in [Long-Running Operations & Jobs](#long-running-operations--jobs) when a PUT, POST, or DELETE method completes asynchronously.\n:white_check_mark: **DO** treat method names as case sensitive and should always be in uppercase\n:white_check_mark: **DO** return the state of the resource after a PUT, PATCH, POST, or GET operation with a `200-OK` or `201-Created`."
link_types:
  - link_type: "supported-by"
    target_id: "raw-githubusercontent-com-microsoft-api-guidelines"
---

## Statement

The Azure guidelines require 202 when a PUT, POST or DELETE completes asynchronously, and, separately, return of the resource state with 200 or 201 after a PUT, PATCH, POST or GET operation.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
