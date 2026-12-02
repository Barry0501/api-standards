---
id: "prefer-return-minimal-successful-v2"
title: "RFC 7240 says return=minimal indicates that the client wants only a minimal response to a "
object_type: "claim"
status: "active"
statement: "RFC 7240 says return=minimal indicates that the client wants only a minimal response to a successful request, typically 204 though other codes such as 200 with a zero-length body MAY be used, and that what is appropriate is solely at the server's discretion."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["d-08"]
evidence:
  - atom: "d-08"
    run: "api-design-261130"
    source: "www-rfc-editor-org-rfc-rfc7240-html"
    evidence_uri: "_evidence/api-design-261130/sources/rfc7240.txt"
    quote: "The \"return=minimal\" preference, on the other hand, indicates that\nthe client wishes the server to return only a minimal response to a\nsuccessful request. Typically, such responses would utilize the 204\n(No Content) status, but other codes MAY be used as appropriate, such\nas a 200 (OK) status with a zero-length response entity. The\ndetermination of what constitutes an appropriate minimal response is\nsolely at the discretion of the server."
link_types:
  - link_type: "supported-by"
    target_id: "www-rfc-editor-org-rfc-rfc7240-html"
---

## Statement

RFC 7240 says return=minimal indicates that the client wants only a minimal response to a successful request, typically 204 though other codes such as 200 with a zero-length body MAY be used, and that what is appropriate is solely at the server's discretion.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
