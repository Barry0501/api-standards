---
id: "azure-nextlink-omitted-last-page-v2"
title: "The Azure guidelines say not to return the nextLink field at all on the last page of a col"
object_type: "claim"
status: "active"
statement: "The Azure guidelines say not to return the nextLink field at all on the last page of a collection, and not to return nextLink with a null value."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["g-19"]
evidence:
  - atom: "g-19"
    run: "api-design-261130"
    source: "raw-githubusercontent-com-microsoft-api-guidelines"
    evidence_uri: "_evidence/api-design-261130/sources/azure-guidelines.txt"
    quote: "**DO NOT** return the `nextLink` field at all when returning the last page of the collection.\n:no_entry: **DO NOT** return the `nextLink` field with a value of null."
link_types:
  - link_type: "supported-by"
    target_id: "raw-githubusercontent-com-microsoft-api-guidelines"
---

## Statement

The Azure guidelines say not to return the nextLink field at all on the last page of a collection, and not to return nextLink with a null value.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
