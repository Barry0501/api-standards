---
id: "zalando-z-tension-with-rfc9557"
title: "Zalando recommends times without offsets and writes UTC as ...Z rather than +00:00, while "
object_type: "claim"
status: "deprecated"
statement: "Zalando recommends times without offsets and writes UTC as ...Z rather than +00:00, while RFC 9557 gives Z the meaning that the local offset is unknown and reserves for +00:00 the implication that UTC is the preferred reference point."
claim_type: "CONTRADICTION"
confidence: "HIGH"
atom_ids: ["c1"]
evidence:
  - atom: "c1"
    run: "api-gaps-261201b"
    source: "opensource-zalando-com-restful-api-guidelines"
    evidence_uri: "_evidence/api-gaps-261201b/sources/zalando-guidelines.txt"
    quote: "However, we recommend to only use times without offsets, for example 2015-05-28T14:07:17Z\ninstead of 2015-05-28T14:07:17+00:00 or 2015-05-28T13:07:17+01:00."
link_types:
  - link_type: "supported-by"
    target_id: "opensource-zalando-com-restful-api-guidelines"
  - link_type: "contradicts"
    target_id: "rfc9557-z-offset-meaning-r2"
resolution: "Not reconciled by either source. RFC 9557 is the Standards Track update of RFC 3339 for the meaning of Z; Zalando states a design recommendation for its own APIs. The pack records both and chooses neither: a rule that picks a UTC notation must state which meaning it relies on."
superseded_by: "utc-notation-tension-inference"
---

## Statement

Zalando recommends times without offsets and writes UTC as ...Z rather than +00:00, while RFC 9557 gives Z the meaning that the local offset is unknown and reserves for +00:00 the implication that UTC is the preferred reference point.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
