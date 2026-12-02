---
id: "http-202-noncommittal"
title: "A 202 Accepted response does not promise that the request will be acted on, and HTTP has n"
object_type: "claim"
status: "active"
statement: "A 202 Accepted response does not promise that the request will be acted on, and HTTP has no way to send a later status code for the asynchronous operation."
claim_type: "FAILURE_MODE"
confidence: "HIGH"
atom_ids: ["a22"]
evidence:
  - atom: "a22"
    run: "api-design-261130"
    source: "www-rfc-editor-org-rfc-rfc9110-html"
    evidence_uri: "_evidence/api-design-261130/sources/rfc9110.txt"
    quote: "The request might or might not eventually be acted upon, as it\nmight be disallowed when processing actually takes place. There is no\nfacility in HTTP for re-sending a status code from an asynchronous\noperation."
link_types:
  - link_type: "supported-by"
    target_id: "www-rfc-editor-org-rfc-rfc9110-html"
---

## Statement

A 202 Accepted response does not promise that the request will be acted on, and HTTP has no way to send a later status code for the asynchronous operation.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
