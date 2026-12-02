---
id: "http-no-retry-of-failed-retry"
title: "RFC 9110 says a client should not automatically retry a failed automatic retry."
object_type: "claim"
status: "active"
statement: "RFC 9110 says a client should not automatically retry a failed automatic retry."
claim_type: "FAILURE_MODE"
confidence: "HIGH"
atom_ids: ["g1"]
evidence:
  - atom: "g1"
    run: "api-design-261130"
    source: "www-rfc-editor-org-rfc-rfc9110-html"
    evidence_uri: "_evidence/api-design-261130/sources/rfc9110.txt"
    quote: "A client SHOULD NOT automatically retry a failed automatic retry."
link_types:
  - link_type: "supported-by"
    target_id: "www-rfc-editor-org-rfc-rfc9110-html"
---

## Statement

RFC 9110 says a client should not automatically retry a failed automatic retry.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
