---
id: "w3c-traceparent-correlation-risk"
title: "Trace Context says traceparent still lets a downstream service correlate requests of one t"
object_type: "claim"
status: "active"
statement: "Trace Context says traceparent still lets a downstream service correlate requests of one transaction and make assumptions about the caller. It calls these concerns theoretical rather than practical; services MAY restart a traceparent, vendors SHOULD minimize restarts, and services may instead define trust boundaries."
claim_type: "FAILURE_MODE"
confidence: "HIGH"
atom_ids: ["p14", "b3-p14"]
evidence:
  - atom: "p14"
    run: "api-gaps-261201b"
    source: "www-w3-org-tr-trace-context"
    evidence_uri: "_evidence/api-gaps-261201b/sources/w3c-trace-context.txt"
    quote: "Another privacy risk of the traceparent field is the ability to correlate requests made as part of a single transaction. A downstream service may track and correlate two or more requests made in a single transaction and may make assumptions about the identity of the caller of a request based on information from another request.\nNote that these privacy concerns of the traceparent field are theoretical rather than practical. Some services initiating or receiving a request MAY choose to restart a traceparent field to eliminate those risks completely. Vendors SHOULD find a way to minimize the number of distributed trace restarts to promote interoperability of tracing vendors. Instead of restarts, different techniques may be used. For example, services may define trust boundaries of upstream and downstream connections and the level of exposure that any requests may bring."
  - atom: "b3-p14"
    run: "api-design-261130"
    source: "www-w3-org-tr-trace-context"
    evidence_uri: "_evidence/api-design-261130/sources/w3c-trace-context.txt"
    quote: "Another privacy risk of the traceparent field is the ability to correlate requests made as part of a single transaction. A downstream service may track and correlate two or more requests made in a single transaction and may make assumptions about the identity of the caller of a request based on information from another request.\nNote that these privacy concerns of the traceparent field are theoretical rather than practical. Some services initiating or receiving a request MAY choose to restart a traceparent field to eliminate those risks completely. Vendors SHOULD find a way to minimize the number of distributed trace restarts to promote interoperability of tracing vendors. Instead of restarts, different techniques may be used. For example, services may define trust boundaries of upstream and downstream connections and the level of exposure that any requests may bring."
link_types:
  - link_type: "supported-by"
    target_id: "www-w3-org-tr-trace-context"
---

## Statement

Trace Context says traceparent still lets a downstream service correlate requests of one transaction and make assumptions about the caller. It calls these concerns theoretical rather than practical; services MAY restart a traceparent, vendors SHOULD minimize restarts, and services may instead define trust boundaries.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
