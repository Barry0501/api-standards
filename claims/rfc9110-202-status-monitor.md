---
id: "rfc9110-202-status-monitor"
title: "RFC 9110 says a 202 response's representation ought to describe the request's current stat"
object_type: "claim"
status: "active"
statement: "RFC 9110 says a 202 response's representation ought to describe the request's current status and point to or embed a status monitor."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["r2-33"]
evidence:
  - atom: "r2-33"
    run: "api-design-261130"
    source: "www-rfc-editor-org-rfc-rfc9110-html"
    evidence_uri: "_evidence/api-design-261130/sources/rfc9110.txt"
    quote: "The representation sent with this\nresponse ought to describe the request's current status and point to\n(or embed) a status monitor that can provide the user with an estimate of\nwhen the request will be fulfilled."
link_types:
  - link_type: "supported-by"
    target_id: "www-rfc-editor-org-rfc-rfc9110-html"
---

## Statement

RFC 9110 says a 202 response's representation ought to describe the request's current status and point to or embed a status monitor.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
