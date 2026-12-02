---
id: "azure-nextlink-absolute-url"
title: "The Azure guidelines require a nextLink field holding an absolute URL that the client can "
object_type: "claim"
status: "active"
statement: "The Azure guidelines require a nextLink field holding an absolute URL that the client can GET for the next page."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["r2-62"]
evidence:
  - atom: "r2-62"
    run: "api-design-261130"
    source: "raw-githubusercontent-com-microsoft-api-guidelines"
    evidence_uri: "_evidence/api-design-261130/sources/azure-guidelines.txt"
    quote: "**DO** return a `nextLink` field with an absolute URL that the client can GET in order to retrieve the next page of the collection."
link_types:
  - link_type: "supported-by"
    target_id: "raw-githubusercontent-com-microsoft-api-guidelines"
---

## Statement

The Azure guidelines require a nextLink field holding an absolute URL that the client can GET for the next page.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
