---
id: "w3c-traceparent-propagation-r2"
title: "A vendor receiving traceparent MUST send it on outgoing requests and MAY mutate it only in"
object_type: "claim"
status: "deprecated"
statement: "A vendor receiving traceparent MUST send it on outgoing requests and MAY mutate it only in the listed ways (such as updating parent-id or the sampled flag, restarting the trace, or downgrading the version); other mutations are forbidden. If traceparent is unchanged, tracestate MUST NOT be modified."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["p12", "b3-p12"]
evidence:
  - atom: "p12"
    run: "api-gaps-261201b"
    source: "www-w3-org-tr-trace-context"
    evidence_uri: "_evidence/api-gaps-261201b/sources/w3c-trace-context.txt"
    quote: "A vendor receiving a traceparent request header MUST send it to outgoing requests. It MAY mutate the value of this header before passing it to outgoing requests.\nIf the value of the traceparent field wasn't changed before propagation, tracestate MUST NOT be modified as well. Unmodified header propagation is typically implemented in pass-through services like proxies. This behavior may also be implemented in a service which currently does not collect distributed tracing information.\nFollowing is the list of allowed mutations:\nUpdate parent-id: The value of the parent-id field can be set to the new value representing the ID of the current operation. This is the most typical mutation and should be considered a default.\nUpdate sampled: The value of the sampled field reflects the caller's recording behavior: either trace data was dropped or may have been recorded out-of-band. This can be indicated by toggling the flag in both directions. This mutation gives the downstream vendor information about the likelihood that its parent's information was recorded. The parent-id field MUST be set to a new value with the sampled flag update.\nRestart trace: All properties (trace-id, parent-id, trace-flags) are regenerated. This mutation is used in services that are defined as a front gate into secure networks and eliminates a potential denial-of-service attack surface. Vendors SHOULD clean up tracestate collection on traceparent restart. There are rare cases when the original tracestate entries must be preserved after a restart. This typically happens when the trace-id is reverted back at some point of the trace flow, for instance, when it leaves the secure network. However, it SHOULD be an explicit decision, and not the default behavior.\nDowngrade the version: This version of the specification (00) defines the behavior for a vendor that receives a traceparent header of a higher version. In this case, the first mutation is to downgrade the version of the header. Other mutations are allowed in combination with this one.\nVendors MUST NOT make any other mutations to the traceparent header."
  - atom: "b3-p12"
    run: "api-design-261130"
    source: "www-w3-org-tr-trace-context"
    evidence_uri: "_evidence/api-design-261130/sources/w3c-trace-context.txt"
    quote: "A vendor receiving a traceparent request header MUST send it to outgoing requests. It MAY mutate the value of this header before passing it to outgoing requests.\nIf the value of the traceparent field wasn't changed before propagation, tracestate MUST NOT be modified as well. Unmodified header propagation is typically implemented in pass-through services like proxies. This behavior may also be implemented in a service which currently does not collect distributed tracing information.\nFollowing is the list of allowed mutations:\nUpdate parent-id: The value of the parent-id field can be set to the new value representing the ID of the current operation. This is the most typical mutation and should be considered a default.\nUpdate sampled: The value of the sampled field reflects the caller's recording behavior: either trace data was dropped or may have been recorded out-of-band. This can be indicated by toggling the flag in both directions. This mutation gives the downstream vendor information about the likelihood that its parent's information was recorded. The parent-id field MUST be set to a new value with the sampled flag update.\nRestart trace: All properties (trace-id, parent-id, trace-flags) are regenerated. This mutation is used in services that are defined as a front gate into secure networks and eliminates a potential denial-of-service attack surface. Vendors SHOULD clean up tracestate collection on traceparent restart. There are rare cases when the original tracestate entries must be preserved after a restart. This typically happens when the trace-id is reverted back at some point of the trace flow, for instance, when it leaves the secure network. However, it SHOULD be an explicit decision, and not the default behavior.\nDowngrade the version: This version of the specification (00) defines the behavior for a vendor that receives a traceparent header of a higher version. In this case, the first mutation is to downgrade the version of the header. Other mutations are allowed in combination with this one.\nVendors MUST NOT make any other mutations to the traceparent header."
link_types:
  - link_type: "supported-by"
    target_id: "www-w3-org-tr-trace-context"
superseded_by: "w3c-traceparent-propagation-v3"
---

## Statement

A vendor receiving traceparent MUST send it on outgoing requests and MAY mutate it only in the listed ways (such as updating parent-id or the sampled flag, restarting the trace, or downgrading the version); other mutations are forbidden. If traceparent is unchanged, tracestate MUST NOT be modified.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
