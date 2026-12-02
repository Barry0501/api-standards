---
id: "rfc8144-412-conditional-representation"
title: "RFC 8144, which is written for WebDAV, says that when a conditional state-changing request"
object_type: "claim"
status: "active"
statement: "RFC 8144, which is written for WebDAV, says that when a conditional state-changing request carries return=representation and its condition evaluates to false, the server SHOULD include the current state of the resource in the 412 (Precondition Failed) response."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["r3-05"]
evidence:
  - atom: "r3-05"
    run: "api-design-261130"
    source: "www-rfc-editor-org-rfc-rfc8144-html"
    evidence_uri: "_evidence/api-design-261130/sources/rfc8144.txt"
    quote: "When a conditional state-changing request contains a Prefer header\nfield with a preference of \"return=representation\", and the specified\ncondition evaluates to false, the server SHOULD include an entity\nrepresenting the current state of the resource in the resulting 412\n(Precondition Failed) [RFC7232] response."
link_types:
  - link_type: "supported-by"
    target_id: "www-rfc-editor-org-rfc-rfc8144-html"
---

## Statement

RFC 8144, which is written for WebDAV, says that when a conditional state-changing request carries return=representation and its condition evaluates to false, the server SHOULD include the current state of the resource in the 412 (Precondition Failed) response.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
