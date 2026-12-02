---
id: "http-safe-methods"
title: "A request method is safe when its defined semantics are essentially read-only, so the clie"
object_type: "claim"
status: "active"
statement: "A request method is safe when its defined semantics are essentially read-only, so the client neither requests nor expects a state change on the origin server."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["a28"]
evidence:
  - atom: "a28"
    run: "api-design-261130"
    source: "www-rfc-editor-org-rfc-rfc9110-html"
    evidence_uri: "_evidence/api-design-261130/sources/rfc9110.txt"
    quote: "Request methods are considered \"safe\" if\ntheir defined semantics are essentially read-only; i.e., the client does\nnot request, and does not expect, any state change on the origin server\nas a result of applying a safe method to a target resource."
link_types:
  - link_type: "supported-by"
    target_id: "www-rfc-editor-org-rfc-rfc9110-html"
---

## Statement

A request method is safe when its defined semantics are essentially read-only, so the client neither requests nor expects a state change on the origin server.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
