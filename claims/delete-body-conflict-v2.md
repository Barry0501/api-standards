---
id: "delete-body-conflict-v2"
title: "The Heroku-derived guide says to always provide the full resource on 200 and 201 responses"
object_type: "claim"
status: "deprecated"
statement: "The Heroku-derived guide says to always provide the full resource on 200 and 201 responses, including for DELETE, which conflicts with the Azure rule to answer DELETE with 204 and no body."
claim_type: "CONTRADICTION"
confidence: "HIGH"
atom_ids: ["r3-07"]
evidence:
  - atom: "r3-07"
    run: "api-design-261130"
    source: "raw-githubusercontent-com-interagent-http-api-design"
    evidence_uri: "_evidence/api-design-261130/sources/heroku-full-resources.txt"
    quote: "Provide the full resource representation (i.e. the object with all\nattributes) whenever possible in the response. Always provide the full\nresource on 200 and 201 responses, including `PUT`/`PATCH` and `DELETE`"
link_types:
  - link_type: "supported-by"
    target_id: "raw-githubusercontent-com-interagent-http-api-design"
  - link_type: "contradicts"
    target_id: "azure-delete-204-even-if-missing"
resolution: "Both stand as different guides' conventions: the Heroku-derived guide returns the full resource on 200 for DELETE, Azure's data-plane guidelines return 204 with no body. RFC 9110 recommends 204 when nothing more is to be supplied and 200 when the response describes the status. The pack picks no winner."
superseded_by: "heroku-full-resource-v2"
---

## Statement

The Heroku-derived guide says to always provide the full resource on 200 and 201 responses, including for DELETE, which conflicts with the Azure rule to answer DELETE with 204 and no body.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
