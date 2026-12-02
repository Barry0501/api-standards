---
id: "rfc9110-200-post-status-or-result"
title: "In RFC 9110, 200 response content for POST represents the status of, or results obtained f"
object_type: "claim"
status: "deprecated"
statement: "In RFC 9110, 200 response content for POST represents the status of, or results obtained from, the action; for PUT and DELETE it represents the status of the action."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["r2-07"]
evidence:
  - atom: "r2-07"
    run: "api-design-261130"
    source: "www-rfc-editor-org-rfc-rfc9110-html"
    evidence_uri: "_evidence/api-design-261130/sources/rfc9110.txt"
    quote: "POST\nthe status of, or results obtained from, the action\nPUT, DELETE\nthe status of the action"
link_types:
  - link_type: "supported-by"
    target_id: "www-rfc-editor-org-rfc-rfc9110-html"
superseded_by: "rfc9110-200-content-by-method"
---

## Statement

In RFC 9110, 200 response content for POST represents the status of, or results obtained from, the action; for PUT and DELETE it represents the status of the action.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
