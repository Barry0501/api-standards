---
id: "http-idempotent-methods"
title: "A method is idempotent when several identical requests have the same intended server effec"
object_type: "claim"
status: "active"
statement: "A method is idempotent when several identical requests have the same intended server effect as one; in RFC 9110, PUT, DELETE and the safe methods are idempotent."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["a24"]
evidence:
  - atom: "a24"
    run: "api-design-261130"
    source: "www-rfc-editor-org-rfc-rfc9110-html"
    evidence_uri: "_evidence/api-design-261130/sources/rfc9110.txt"
    quote: "considered \"idempotent\"\nif the intended effect on the server of multiple identical requests with\nthat method is the same as the effect for a single such request.\nOf the request methods defined by this\nspecification, PUT, DELETE, and safe request\nmethods are idempotent."
link_types:
  - link_type: "supported-by"
    target_id: "www-rfc-editor-org-rfc-rfc9110-html"
---

## Statement

A method is idempotent when several identical requests have the same intended server effect as one; in RFC 9110, PUT, DELETE and the safe methods are idempotent.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
