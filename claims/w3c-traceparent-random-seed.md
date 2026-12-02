---
id: "w3c-traceparent-random-seed"
title: "Trace Context says random number generators for traceparent MUST NOT rely on potentially u"
object_type: "claim"
status: "active"
statement: "Trace Context says random number generators for traceparent MUST NOT rely on potentially user-identifiable information, because seed state such as an IP address may be exposed."
claim_type: "FAILURE_MODE"
confidence: "HIGH"
atom_ids: ["q13", "b3-q13"]
evidence:
  - atom: "q13"
    run: "api-gaps-261201b"
    source: "www-w3-org-tr-trace-context"
    evidence_uri: "_evidence/api-gaps-261201b/sources/w3c-trace-context.txt"
    quote: "The traceparent field is comprised of randomly-generated numbers. If a random number generator leverages any user identifiable information like IP address as seed state, this information may be exposed. Random number generators MUST NOT rely on any information that can potentially be user-identifiable."
  - atom: "b3-q13"
    run: "api-design-261130"
    source: "www-w3-org-tr-trace-context"
    evidence_uri: "_evidence/api-design-261130/sources/w3c-trace-context.txt"
    quote: "The traceparent field is comprised of randomly-generated numbers. If a random number generator leverages any user identifiable information like IP address as seed state, this information may be exposed. Random number generators MUST NOT rely on any information that can potentially be user-identifiable."
link_types:
  - link_type: "supported-by"
    target_id: "www-w3-org-tr-trace-context"
---

## Statement

Trace Context says random number generators for traceparent MUST NOT rely on potentially user-identifiable information, because seed state such as an IP address may be exposed.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
