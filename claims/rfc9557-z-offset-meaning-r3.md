---
id: "rfc9557-z-offset-meaning-r3"
title: "RFC 9557 updates section 4.3 of RFC 3339: the offset Z now means the same as -00:00, that "
object_type: "claim"
status: "active"
statement: "RFC 9557 updates section 4.3 of RFC 3339: the offset Z now means the same as -00:00, that the UTC time is known but the local offset is unknown. This differs from +00:00, whose meaning is unchanged and implies that UTC is the preferred reference point. The -00:00 syntax is not formally deprecated, but Z should now be used in its place."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["q1", "b3-q1"]
evidence:
  - atom: "q1"
    run: "api-gaps-261201b"
    source: "www-rfc-editor-org-rfc-rfc9557-txt"
    evidence_uri: "_evidence/api-gaps-261201b/sources/rfc9557.txt"
    quote: "This specification updates Section 4.3 of [RFC3339], aligning it with\nthe actual practice of interpreting the offset Z to mean the same as\n-00:00: \"the time in UTC is known, but the offset to local time is\nunknown\".\nSection 4.3 of [RFC3339] is revised to read as follows:\n| If the time in UTC is known, but the offset to local time is\n| unknown, this can be represented with an offset of \"Z\". (The\n| original version of this specification provided -00:00 for this\n| purpose, which is not allowed by [ISO8601:2000] and therefore is\n| less interoperable; Section 3.3 of [RFC5322] describes a related\n| convention for email, which does not have this problem). This\n| differs semantically from an offset of +00:00, which implies that\n| UTC is the preferred reference point for the specified time.\n2.3. Notes\nNote that the semantics of the local offset +00:00 is not updated;\nthis retains the implication that UTC is the preferred reference\npoint for the specified time.\nAlso note that the fact that [ISO8601:2000] and later do not allow\n-00:00 as a local offset reduces the level of interoperability that\ncan be achieved in using this feature; however, the present\nspecification does not formally deprecate this syntax. With the\nupdate to [RFC3339], the local offset Z should now be used in its\nplace."
  - atom: "b3-q1"
    run: "api-design-261130"
    source: "www-rfc-editor-org-rfc-rfc9557-txt"
    evidence_uri: "_evidence/api-design-261130/sources/rfc9557.txt"
    quote: "This specification updates Section 4.3 of [RFC3339], aligning it with\nthe actual practice of interpreting the offset Z to mean the same as\n-00:00: \"the time in UTC is known, but the offset to local time is\nunknown\".\nSection 4.3 of [RFC3339] is revised to read as follows:\n| If the time in UTC is known, but the offset to local time is\n| unknown, this can be represented with an offset of \"Z\". (The\n| original version of this specification provided -00:00 for this\n| purpose, which is not allowed by [ISO8601:2000] and therefore is\n| less interoperable; Section 3.3 of [RFC5322] describes a related\n| convention for email, which does not have this problem). This\n| differs semantically from an offset of +00:00, which implies that\n| UTC is the preferred reference point for the specified time.\n2.3. Notes\nNote that the semantics of the local offset +00:00 is not updated;\nthis retains the implication that UTC is the preferred reference\npoint for the specified time.\nAlso note that the fact that [ISO8601:2000] and later do not allow\n-00:00 as a local offset reduces the level of interoperability that\ncan be achieved in using this feature; however, the present\nspecification does not formally deprecate this syntax. With the\nupdate to [RFC3339], the local offset Z should now be used in its\nplace."
link_types:
  - link_type: "supported-by"
    target_id: "www-rfc-editor-org-rfc-rfc9557-txt"
---

## Statement

RFC 9557 updates section 4.3 of RFC 3339: the offset Z now means the same as -00:00, that the UTC time is known but the local offset is unknown. This differs from +00:00, whose meaning is unchanged and implies that UTC is the preferred reference point. The -00:00 syntax is not formally deprecated, but Z should now be used in its place.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
