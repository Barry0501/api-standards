---
id: "http-if-match-lost-update"
title: "If-Match is mostly used with state-changing methods to prevent parallel user agents from o"
object_type: "claim"
status: "active"
statement: "If-Match is mostly used with state-changing methods to prevent parallel user agents from overwriting each other, the lost update problem."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["a25"]
evidence:
  - atom: "a25"
    run: "api-design-261130"
    source: "www-rfc-editor-org-rfc-rfc9110-html"
    evidence_uri: "_evidence/api-design-261130/sources/rfc9110.txt"
    quote: "If-Match is most often used with state-changing methods (e.g., POST, PUT,\nDELETE) to prevent accidental overwrites when multiple user agents might be\nacting in parallel on the same resource (i.e., to prevent the \"lost update\"\nproblem)."
link_types:
  - link_type: "supported-by"
    target_id: "www-rfc-editor-org-rfc-rfc9110-html"
---

## Statement

If-Match is mostly used with state-changing methods to prevent parallel user agents from overwriting each other, the lost update problem.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
