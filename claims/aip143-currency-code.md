---
id: "aip143-currency-code"
title: "AIP-143 requires fields representing currency to use ISO-4217 codes and to be named curren"
object_type: "claim"
status: "deprecated"
statement: "AIP-143 requires fields representing currency to use ISO-4217 codes and to be named currency_code."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["n5"]
evidence:
  - atom: "n5"
    run: "api-gaps-261201"
    source: "google-aip-dev-143"
    evidence_uri: "_evidence/api-gaps-261201/sources/aip-143.txt"
    quote: "Fields representing currency must use ISO-4217 currency codes,\nsuch as USD or CHF, and the field must be called currency_code."
link_types:
  - link_type: "supported-by"
    target_id: "google-aip-dev-143"
superseded_by: "aip143-currency-code-r2"
---

## Statement

AIP-143 requires fields representing currency to use ISO-4217 codes and to be named currency_code.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
