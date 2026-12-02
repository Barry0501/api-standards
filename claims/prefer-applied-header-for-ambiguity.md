---
id: "prefer-applied-header-for-ambiguity"
title: "RFC 7240 notes that a client might not be able to tell from the payload whether a return p"
object_type: "claim"
status: "active"
statement: "RFC 7240 notes that a client might not be able to tell from the payload whether a return preference was applied; the Preference-Applied response header can be used in that case."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["r2-24"]
evidence:
  - atom: "r2-24"
    run: "api-design-261130"
    source: "www-rfc-editor-org-rfc-rfc7240-html"
    evidence_uri: "_evidence/api-design-261130/sources/rfc7240.txt"
    quote: "when using either the\n\"return=representation\" or \"return=minimal\" preferences, a client\napplication might not be capable of reliably determining if the\npreference was (or was not) applied simply by examining the payload\nof the response. In such a case, the Preference-Applied header field\ncan be used."
link_types:
  - link_type: "supported-by"
    target_id: "www-rfc-editor-org-rfc-rfc7240-html"
---

## Statement

RFC 7240 notes that a client might not be able to tell from the payload whether a return preference was applied; the Preference-Applied response header can be used in that case.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
