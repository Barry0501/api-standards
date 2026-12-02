---
id: "oasdiff-judges-declared-contract-r2"
title: "oasdiff judges changes against the contract the OpenAPI definition declares, not what a se"
object_type: "claim"
status: "deprecated"
statement: "oasdiff judges changes against the contract the OpenAPI definition declares, not what a server accepts: a change is breaking if a consumer that followed the old contract can stop working under the new one."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["p24", "p24b"]
evidence:
  - atom: "p24"
    run: "api-gaps-261201b"
    source: "raw-githubusercontent-com-oasdiff-oasdiff-2"
    evidence_uri: "_evidence/api-gaps-261201b/sources/oasdiff-what-is-breaking.txt"
    quote: "oasdiff judges a change against the API contract your OpenAPI definition declares, not against what a particular server happens to accept. A change is breaking if a consumer that followed the old contract can stop working under the new one."
  - atom: "p24b"
    run: "api-gaps-261201b"
    source: "raw-githubusercontent-com-oasdiff-oasdiff-2"
    evidence_uri: "_evidence/api-gaps-261201b/sources/oasdiff-what-is-breaking.txt"
    quote: "`WARN` is reserved for changes where the definition genuinely does not contain enough information to decide, such as a change to an object parameter whose serialization the definition leaves unspecified. It is not used for changes that break some setups and not others; those are errors."
link_types:
  - link_type: "supported-by"
    target_id: "raw-githubusercontent-com-oasdiff-oasdiff-2"
superseded_by: "oasdiff-judges-declared-contract-r3"
---

## Statement

oasdiff judges changes against the contract the OpenAPI definition declares, not what a server accepts: a change is breaking if a consumer that followed the old contract can stop working under the new one.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
