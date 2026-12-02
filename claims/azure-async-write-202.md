---
id: "azure-async-write-202"
title: "The Azure guidelines require 202 and their long-running-operation guidance when a PUT, POS"
object_type: "claim"
status: "active"
statement: "The Azure guidelines require 202 and their long-running-operation guidance when a PUT, POST or DELETE completes asynchronously."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["r2-40"]
evidence:
  - atom: "r2-40"
    run: "api-design-261130"
    source: "raw-githubusercontent-com-microsoft-api-guidelines"
    evidence_uri: "_evidence/api-design-261130/sources/azure-guidelines.txt"
    quote: "**DO** return status code `202-Accepted` and follow the guidance in [Long-Running Operations & Jobs](#long-running-operations--jobs) when a PUT, POST, or DELETE method completes asynchronously."
link_types:
  - link_type: "supported-by"
    target_id: "raw-githubusercontent-com-microsoft-api-guidelines"
---

## Statement

The Azure guidelines require 202 and their long-running-operation guidance when a PUT, POST or DELETE completes asynchronously.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
