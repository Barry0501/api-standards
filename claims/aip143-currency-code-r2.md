---
id: "aip143-currency-code-r2"
title: "AIP-143 requires fields representing currency to use ISO-4217 currency codes and to be nam"
object_type: "claim"
status: "active"
statement: "AIP-143 requires fields representing currency to use ISO-4217 currency codes and to be named currency_code."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["p5", "b3-p5"]
evidence:
  - atom: "p5"
    run: "api-gaps-261201b"
    source: "google-aip-dev-143"
    evidence_uri: "_evidence/api-gaps-261201b/sources/aip-143.txt"
    quote: "Fields representing currency must use ISO-4217 currency codes,\nsuch as USD or CHF, and the field must be called currency_code."
  - atom: "b3-p5"
    run: "api-design-261130"
    source: "google-aip-dev-143"
    evidence_uri: "_evidence/api-design-261130/sources/aip-143.txt"
    quote: "Fields representing currency must use ISO-4217 currency codes,\nsuch as USD or CHF, and the field must be called currency_code."
link_types:
  - link_type: "supported-by"
    target_id: "google-aip-dev-143"
---

## Statement

AIP-143 requires fields representing currency to use ISO-4217 currency codes and to be named currency_code.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
