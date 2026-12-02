---
id: "zalando-datetime-utc-without-offset"
title: "Zalando says time and date-time relate to UTC and may optionally have an offset, recommend"
object_type: "claim"
status: "active"
statement: "Zalando says time and date-time relate to UTC and may optionally have an offset, recommends times without offsets such as 2015-05-28T14:07:17Z rather than +00:00, and recommends storing all dates consistently in UTC without offset."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["g-24"]
evidence:
  - atom: "g-24"
    run: "api-design-261130"
    source: "opensource-zalando-com-restful-api-guidelines"
    evidence_uri: "_evidence/api-design-261130/sources/zalando-guidelines-r2.txt"
    quote: "As defined by the standard, time and date-time relates to UTC and may be optionally\nequipped with an offset.However, we recommend to only use times without offsets, for example 2015-05-28T14:07:17Z\ninstead of 2015-05-28T14:07:17+00:00 or 2015-05-28T13:07:17+01:00.\nIn particular, we recommend storing all dates consistently in UTC without offset."
link_types:
  - link_type: "supported-by"
    target_id: "opensource-zalando-com-restful-api-guidelines"
---

## Statement

Zalando says time and date-time relate to UTC and may optionally have an offset, recommends times without offsets such as 2015-05-28T14:07:17Z rather than +00:00, and recommends storing all dates consistently in UTC without offset.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
