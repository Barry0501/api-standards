---
id: "utc-notation-tension-inference"
title: "Inference from two sources: Zalando recommends writing UTC as ...Z, calls this a time with"
object_type: "claim"
status: "active"
statement: "Inference from two sources: Zalando recommends writing UTC as ...Z, calls this a time without offset, and prefers it to +00:00. Under RFC 9557, which updates RFC 3339, Z means the UTC time is known but the local offset is unknown, while +00:00 implies that UTC is the preferred reference point. A writer who means the latter cannot rely on Zalando's wording to express it with Z."
claim_type: "INFERENCE"
confidence: "MEDIUM"
atom_ids: ["q4", "q4b", "b3-q4", "b3-q4b", "g-24b"]
evidence:
  - atom: "q4"
    run: "api-gaps-261201b"
    source: "opensource-zalando-com-restful-api-guidelines"
    evidence_uri: "_evidence/api-gaps-261201b/sources/zalando-guidelines.txt"
    quote: "However, we recommend to only use times without offsets, for example 2015-05-28T14:07:17Z\ninstead of 2015-05-28T14:07:17+00:00 or 2015-05-28T13:07:17+01:00."
  - atom: "q4b"
    run: "api-gaps-261201b"
    source: "www-rfc-editor-org-rfc-rfc9557-txt"
    evidence_uri: "_evidence/api-gaps-261201b/sources/rfc9557.txt"
    quote: "This specification updates Section 4.3 of [RFC3339], aligning it with\nthe actual practice of interpreting the offset Z to mean the same as\n-00:00: \"the time in UTC is known, but the offset to local time is\nunknown\".\nSection 4.3 of [RFC3339] is revised to read as follows:\n| If the time in UTC is known, but the offset to local time is\n| unknown, this can be represented with an offset of \"Z\". (The\n| original version of this specification provided -00:00 for this\n| purpose, which is not allowed by [ISO8601:2000] and therefore is\n| less interoperable; Section 3.3 of [RFC5322] describes a related\n| convention for email, which does not have this problem). This\n| differs semantically from an offset of +00:00, which implies that\n| UTC is the preferred reference point for the specified time.\n2.3. Notes"
  - atom: "b3-q4"
    run: "api-design-261130"
    source: "opensource-zalando-com-restful-api-guidelines"
    evidence_uri: "_evidence/api-design-261130/sources/zalando-guidelines-r2.txt"
    quote: "However, we recommend to only use times without offsets, for example 2015-05-28T14:07:17Z\ninstead of 2015-05-28T14:07:17+00:00 or 2015-05-28T13:07:17+01:00."
  - atom: "b3-q4b"
    run: "api-design-261130"
    source: "www-rfc-editor-org-rfc-rfc9557-txt"
    evidence_uri: "_evidence/api-design-261130/sources/rfc9557.txt"
    quote: "This specification updates Section 4.3 of [RFC3339], aligning it with\nthe actual practice of interpreting the offset Z to mean the same as\n-00:00: \"the time in UTC is known, but the offset to local time is\nunknown\".\nSection 4.3 of [RFC3339] is revised to read as follows:\n| If the time in UTC is known, but the offset to local time is\n| unknown, this can be represented with an offset of \"Z\". (The\n| original version of this specification provided -00:00 for this\n| purpose, which is not allowed by [ISO8601:2000] and therefore is\n| less interoperable; Section 3.3 of [RFC5322] describes a related\n| convention for email, which does not have this problem). This\n| differs semantically from an offset of +00:00, which implies that\n| UTC is the preferred reference point for the specified time.\n2.3. Notes"
  - atom: "g-24b"
    run: "api-design-261130"
    source: "opensource-zalando-com-restful-api-guidelines"
    evidence_uri: "_evidence/api-design-261130/sources/zalando-guidelines-r2.txt"
    quote: "As defined by the standard, time and date-time relates to UTC and may be optionally\nequipped with an offset.However, we recommend to only use times without offsets, for example 2015-05-28T14:07:17Z\ninstead of 2015-05-28T14:07:17+00:00 or 2015-05-28T13:07:17+01:00.\nIn particular, we recommend storing all dates consistently in UTC without offset."
link_types:
  - link_type: "supported-by"
    target_id: "opensource-zalando-com-restful-api-guidelines"
  - link_type: "supported-by"
    target_id: "www-rfc-editor-org-rfc-rfc9557-txt"
---

## Statement

Inference from two sources: Zalando recommends writing UTC as ...Z, calls this a time without offset, and prefers it to +00:00. Under RFC 9557, which updates RFC 3339, Z means the UTC time is known but the local offset is unknown, while +00:00 implies that UTC is the preferred reference point. A writer who means the latter cannot rely on Zalando's wording to express it with Z.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
