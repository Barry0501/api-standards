---
id: "oasdiff-judges-declared-contract-v4"
title: "oasdiff reserves WARN for changes where the definition genuinely does not contain enough i"
object_type: "claim"
status: "active"
statement: "oasdiff reserves WARN for changes where the definition genuinely does not contain enough information to decide; it is not used for changes that break some setups and not others, which are errors."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["g-04"]
evidence:
  - atom: "g-04"
    run: "api-design-261130"
    source: "raw-githubusercontent-com-oasdiff-oasdiff-2"
    evidence_uri: "_evidence/api-design-261130/sources/oasdiff-what-is-breaking.txt"
    quote: "`WARN` is reserved for changes where the definition genuinely does not contain enough information to decide, such as a change to an object parameter whose serialization the definition leaves unspecified. It is not used for changes that break some setups and not others; those are errors."
link_types:
  - link_type: "supported-by"
    target_id: "raw-githubusercontent-com-oasdiff-oasdiff-2"
---

## Statement

oasdiff reserves WARN for changes where the definition genuinely does not contain enough information to decide; it is not used for changes that break some setups and not others, which are errors.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
