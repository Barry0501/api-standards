---
id: "long-running-post-create-conflict"
title: "The Azure guidelines forbid a long-running POST to create a resource, which conflicts with"
object_type: "claim"
status: "active"
statement: "The Azure guidelines forbid a long-running POST to create a resource, which conflicts with AIP-133's long-running Create RPC mapped to HTTP POST."
claim_type: "CONTRADICTION"
confidence: "HIGH"
atom_ids: ["r2-44", "d-10"]
evidence:
  - atom: "r2-44"
    run: "api-design-261130"
    source: "raw-githubusercontent-com-microsoft-api-guidelines"
    evidence_uri: "_evidence/api-design-261130/sources/azure-guidelines.txt"
    quote: "**DO NOT** use a long-running POST to create a resource -- use PUT as described above."
  - atom: "d-10"
    run: "api-design-261130"
    source: "google-aip-dev-133"
    evidence_uri: "_evidence/api-design-261130/sources/aip-133.txt"
    quote: "The HTTP verb must be POST.\nThe collection where the resource is being added should map to the URI\npath."
link_types:
  - link_type: "supported-by"
    target_id: "raw-githubusercontent-com-microsoft-api-guidelines"
  - link_type: "contradicts"
    target_id: "aip133-long-running-create-operation"
  - link_type: "supported-by"
    target_id: "google-aip-dev-133"
resolution: "Both stand as different organisations' conventions. AIP-133 is RPC guidance that maps Create to POST, including long-running creates. Azure, in its long-running operation section, directs Azure services to create with PUT. The pack picks no winner."
---

## Statement

The Azure guidelines forbid a long-running POST to create a resource, which conflicts with AIP-133's long-running Create RPC mapped to HTTP POST.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
