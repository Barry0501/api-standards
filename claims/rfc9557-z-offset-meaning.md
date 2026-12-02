---
id: "rfc9557-z-offset-meaning"
title: "RFC 9557 changes the meaning of the offset Z in RFC 3339: Z now means the same as -00:00, "
object_type: "claim"
status: "deprecated"
statement: "RFC 9557 changes the meaning of the offset Z in RFC 3339: Z now means the same as -00:00, the UTC time is known but the local offset is unknown."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["n4"]
evidence:
  - atom: "n4"
    run: "api-gaps-261201"
    source: "www-rfc-editor-org-rfc-rfc9557-txt"
    evidence_uri: "_evidence/api-gaps-261201/sources/rfc9557.txt"
    quote: "This specification updates Section 4.3 of [RFC3339], aligning it with\n   the actual practice of interpreting the offset Z to mean the same as\n   -00:00"
link_types:
  - link_type: "supported-by"
    target_id: "www-rfc-editor-org-rfc-rfc9557-txt"
superseded_by: "rfc9557-z-offset-meaning-r2"
---

## Statement

RFC 9557 changes the meaning of the offset Z in RFC 3339: Z now means the same as -00:00, the UTC time is known but the local offset is unknown.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
