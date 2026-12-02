---
id: "azure-nextlink-omitted-last-page"
title: "The Azure guidelines require nextLink to be absent on the last page of a collection."
object_type: "claim"
status: "deprecated"
statement: "The Azure guidelines require nextLink to be absent on the last page of a collection."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["r2-64"]
evidence:
  - atom: "r2-64"
    run: "api-design-261130"
    source: "raw-githubusercontent-com-microsoft-api-guidelines"
    evidence_uri: "_evidence/api-design-261130/sources/azure-guidelines.txt"
    quote: "**DO NOT** return the `nextLink` field at all when returning the last page of the collection."
link_types:
  - link_type: "supported-by"
    target_id: "raw-githubusercontent-com-microsoft-api-guidelines"
superseded_by: "azure-nextlink-omitted-last-page-v2"
---

## Statement

The Azure guidelines require nextLink to be absent on the last page of a collection.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
