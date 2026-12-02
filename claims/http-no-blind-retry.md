---
id: "http-no-blind-retry"
title: "A client should not automatically retry a non-idempotent request unless it knows the reque"
object_type: "claim"
status: "active"
statement: "A client should not automatically retry a non-idempotent request unless it knows the request is actually idempotent or can detect that the original was never applied."
claim_type: "FAILURE_MODE"
confidence: "HIGH"
atom_ids: ["a27"]
evidence:
  - atom: "a27"
    run: "api-design-261130"
    source: "www-rfc-editor-org-rfc-rfc9110-html"
    evidence_uri: "_evidence/api-design-261130/sources/rfc9110.txt"
    quote: "A client SHOULD NOT automatically retry a request with a non-idempotent\nmethod unless it has some means to know that the request semantics are\nactually idempotent, regardless of the method, or some means to detect that\nthe original request was never applied."
link_types:
  - link_type: "supported-by"
    target_id: "www-rfc-editor-org-rfc-rfc9110-html"
---

## Statement

A client should not automatically retry a non-idempotent request unless it knows the request is actually idempotent or can detect that the original was never applied.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
