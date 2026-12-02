---
id: "prefer-vary-star-blocks-proxy-cache"
title: "RFC 7240 warns that the Vary: * alternative makes it impossible for a proxy to cache the r"
object_type: "claim"
status: "active"
statement: "RFC 7240 warns that the Vary: * alternative makes it impossible for a proxy to cache the response."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["r2-72"]
evidence:
  - atom: "r2-72"
    run: "api-design-261130"
    source: "www-rfc-editor-org-rfc-rfc7240-html"
    evidence_uri: "_evidence/api-design-261130/sources/rfc7240.txt"
    quote: "Note, however,\nthat use of the \"Vary: *\" header will make it impossible for a proxy\nto cache the response."
link_types:
  - link_type: "supported-by"
    target_id: "www-rfc-editor-org-rfc-rfc7240-html"
---

## Statement

RFC 7240 warns that the Vary: * alternative makes it impossible for a proxy to cache the response.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
