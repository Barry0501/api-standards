---
id: "aip133-create-verb-post"
title: "AIP-133 requires the HTTP verb of a Create to be POST, with the collection mapped to the U"
object_type: "claim"
status: "active"
statement: "AIP-133 requires the HTTP verb of a Create to be POST, with the collection mapped to the URI path."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["r2-76"]
evidence:
  - atom: "r2-76"
    run: "api-design-261130"
    source: "google-aip-dev-133"
    evidence_uri: "_evidence/api-design-261130/sources/aip-133.txt"
    quote: "The HTTP verb must be POST.\nThe collection where the resource is being added should map to the URI\npath."
link_types:
  - link_type: "supported-by"
    target_id: "google-aip-dev-133"
---

## Statement

AIP-133 requires the HTTP verb of a Create to be POST, with the collection mapped to the URI path.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
