---
id: "zalando-datetime-upper-case-r2"
title: "Zalando says APIs MUST use upper-case T and Z when generating time or date-time, except in"
object_type: "claim"
status: "deprecated"
statement: "Zalando says APIs MUST use upper-case T and Z when generating time or date-time, except in standard protocol headers. Offsets remain allowed, but it recommends times without offsets, such as 2015-05-28T14:07:17Z, and storing dates consistently in UTC without offset."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["p10"]
evidence:
  - atom: "p10"
    run: "api-gaps-261201b"
    source: "opensource-zalando-com-restful-api-guidelines"
    evidence_uri: "_evidence/api-gaps-261201b/sources/zalando-guidelines.txt"
    quote: "APIs MUST use the upper-case T as a separator between date and time and\nupper-case Z at the end when generating time or date-time — as opposed to lower-case t,\nz which are also accepted in RFC 3339.\nException: For passing date/time information via standard protocol headers,\nHTTP RFC 7231 requires to\nfollow the date and time specification used by the Internet Message Format\nRFC 5322.\nAs defined by the standard, time and date-time relates to UTC and may be optionally\nequipped with an offset.However, we recommend to only use times without offsets, for example 2015-05-28T14:07:17Z\ninstead of 2015-05-28T14:07:17+00:00 or 2015-05-28T13:07:17+01:00.\nIn particular, we recommend storing all dates consistently in UTC without offset."
link_types:
  - link_type: "supported-by"
    target_id: "opensource-zalando-com-restful-api-guidelines"
superseded_by: "zalando-datetime-upper-case-v3"
---

## Statement

Zalando says APIs MUST use upper-case T and Z when generating time or date-time, except in standard protocol headers. Offsets remain allowed, but it recommends times without offsets, such as 2015-05-28T14:07:17Z, and storing dates consistently in UTC without offset.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
