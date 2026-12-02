---
id: "w3c-traceparent-invalid-parent-id-v2"
title: "Trace Context says a parent-id of all zero bytes is an invalid value, and vendors MUST ign"
object_type: "claim"
status: "active"
statement: "Trace Context says a parent-id of all zero bytes is an invalid value, and vendors MUST ignore the traceparent when the parent-id is invalid, for example if it contains non-lowercase hex characters."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["g-02"]
evidence:
  - atom: "g-02"
    run: "api-design-261130"
    source: "www-w3-org-tr-trace-context"
    evidence_uri: "_evidence/api-design-261130/sources/w3c-trace-context.txt"
    quote: "This is the ID of this request as known by the caller (in some tracing systems, this is known as the span-id, where a span is the execution of a client request). It is represented as an 8-byte array, for example, 00f067aa0ba902b7. All bytes as zero (0000000000000000) is considered an invalid value.\nVendors MUST ignore the traceparent when the parent-id is invalid (for example, if it contains non-lowercase hex characters)."
link_types:
  - link_type: "supported-by"
    target_id: "www-w3-org-tr-trace-context"
---

## Statement

Trace Context says a parent-id of all zero bytes is an invalid value, and vendors MUST ignore the traceparent when the parent-id is invalid, for example if it contains non-lowercase hex characters.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
