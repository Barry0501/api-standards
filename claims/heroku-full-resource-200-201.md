---
id: "heroku-full-resource-200-201"
title: "The Heroku-derived HTTP API design guide says to always provide the full resource on 200 a"
object_type: "claim"
status: "deprecated"
statement: "The Heroku-derived HTTP API design guide says to always provide the full resource on 200 and 201 responses, including for PUT, PATCH and DELETE."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["r2-19"]
evidence:
  - atom: "r2-19"
    run: "api-design-261130"
    source: "raw-githubusercontent-com-interagent-http-api-design"
    evidence_uri: "_evidence/api-design-261130/sources/heroku-full-resources.txt"
    quote: "Always provide the full\nresource on 200 and 201 responses, including `PUT`/`PATCH` and `DELETE`\nrequests"
link_types:
  - link_type: "supported-by"
    target_id: "raw-githubusercontent-com-interagent-http-api-design"
superseded_by: "heroku-full-resource-v2"
---

## Statement

The Heroku-derived HTTP API design guide says to always provide the full resource on 200 and 201 responses, including for PUT, PATCH and DELETE.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
