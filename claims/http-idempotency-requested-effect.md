---
id: "http-idempotency-requested-effect"
title: "RFC 9110 applies idempotency only to what the user requested; a server may still log each "
object_type: "claim"
status: "active"
statement: "RFC 9110 applies idempotency only to what the user requested; a server may still log each request, keep revision history, or have other non-idempotent side effects."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["f2"]
evidence:
  - atom: "f2"
    run: "api-design-261130"
    source: "www-rfc-editor-org-rfc-rfc9110-html"
    evidence_uri: "_evidence/api-design-261130/sources/rfc9110.txt"
    quote: "Like the definition of safe, the idempotent property only applies to\nwhat has been requested by the user; a server is free to log each request\nseparately, retain a revision control history, or implement other\nnon-idempotent side effects for each idempotent request."
link_types:
  - link_type: "supported-by"
    target_id: "www-rfc-editor-org-rfc-rfc9110-html"
---

## Statement

RFC 9110 applies idempotency only to what the user requested; a server may still log each request, keep revision history, or have other non-idempotent side effects.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
