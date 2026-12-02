---
id: "google-money-units-nanos"
title: "google.type.Money has whole currency units as int64 plus a second field of nano units."
object_type: "claim"
status: "deprecated"
statement: "google.type.Money has whole currency units as int64 plus a second field of nano units."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["n7"]
evidence:
  - atom: "n7"
    run: "api-gaps-261201"
    source: "raw-githubusercontent-com-googleapis-googleapis"
    evidence_uri: "_evidence/api-gaps-261201/sources/google-type-money.proto"
    quote: "// The whole units of the amount.\n  // For example if `currencyCode` is `\"USD\"`, then 1 unit is one US dollar.\n  int64 units = 2;\n\n  // Number of nano (10^-9) units of the amount."
link_types:
  - link_type: "supported-by"
    target_id: "raw-githubusercontent-com-googleapis-googleapis"
superseded_by: "google-money-units-nanos-r2"
---

## Statement

google.type.Money has whole currency units as int64 plus a second field of nano units.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
