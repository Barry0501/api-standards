---
id: "prefer-return-preferences-mutually-exclusive"
title: "RFC 7240 says return=minimal and return=representation are mutually exclusive, and a reque"
object_type: "claim"
status: "active"
statement: "RFC 7240 says return=minimal and return=representation are mutually exclusive, and a request containing both can be treated as though neither were specified."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["r2-93"]
evidence:
  - atom: "r2-93"
    run: "api-design-261130"
    source: "www-rfc-editor-org-rfc-rfc7240-html"
    evidence_uri: "_evidence/api-design-261130/sources/rfc7240.txt"
    quote: "The \"return=minimal\" and \"return=representation\" preferences are\nmutually exclusive directives. It is anticipated that there will\nnever be a situation where it will make sense for a single request to\ninclude both preferences. Any such requests will likely be the\nresult of a coding error within the client. As such, a request\ncontaining both preferences can be treated as though neither were\nspecified."
link_types:
  - link_type: "supported-by"
    target_id: "www-rfc-editor-org-rfc-rfc7240-html"
---

## Statement

RFC 7240 says return=minimal and return=representation are mutually exclusive, and a request containing both can be treated as though neither were specified.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
