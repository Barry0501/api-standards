---
id: "aip132-next-page-token-presence"
title: "AIP-132 requires next_page_token to be set when there are further pages and not set on the"
object_type: "claim"
status: "active"
statement: "AIP-132 requires next_page_token to be set when there are further pages and not set on the final page."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["r2-60"]
evidence:
  - atom: "r2-60"
    run: "api-design-261130"
    source: "google-aip-dev-132"
    evidence_uri: "_evidence/api-design-261130/sources/aip-132.txt"
    quote: "It must be set if there are subsequent\npages, and must not be set if the response represents the final page."
link_types:
  - link_type: "supported-by"
    target_id: "google-aip-dev-132"
---

## Statement

AIP-132 requires next_page_token to be set when there are further pages and not set on the final page.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
