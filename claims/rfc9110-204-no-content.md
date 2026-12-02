---
id: "rfc9110-204-no-content"
title: "A 204 (No Content) response ends with the header section and cannot contain content or tra"
object_type: "claim"
status: "active"
statement: "A 204 (No Content) response ends with the header section and cannot contain content or trailers."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["r2-08"]
evidence:
  - atom: "r2-08"
    run: "api-design-261130"
    source: "www-rfc-editor-org-rfc-rfc9110-html"
    evidence_uri: "_evidence/api-design-261130/sources/rfc9110.txt"
    quote: "A 204 response is terminated by the end of the header section;\nit cannot contain content or trailers."
link_types:
  - link_type: "supported-by"
    target_id: "www-rfc-editor-org-rfc-rfc9110-html"
---

## Statement

A 204 (No Content) response ends with the header section and cannot contain content or trailers.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
