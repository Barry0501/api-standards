---
id: "delete-body-conflict"
title: "The Heroku-derived guide shows a synchronous DELETE answered with 200 and the full resourc"
object_type: "claim"
status: "deprecated"
statement: "The Heroku-derived guide shows a synchronous DELETE answered with 200 and the full resource, which conflicts with the Azure rule to answer DELETE with 204 and no body."
claim_type: "CONTRADICTION"
confidence: "HIGH"
atom_ids: ["r2-38"]
evidence:
  - atom: "r2-38"
    run: "api-design-261130"
    source: "raw-githubusercontent-com-interagent-http-api-design"
    evidence_uri: "_evidence/api-design-261130/sources/heroku-full-resources.txt"
    quote: "$ curl -X DELETE \\\nhttps://service.com/apps/1f9b/domains/0fd4\nHTTP/1.1 200 OK\nContent-Type: application/json;charset=utf-8\n...\n{\n\"created_at\": \"2012-01-01T12:00:00Z\",\n\"hostname\": \"subdomain.example.com\","
link_types:
  - link_type: "supported-by"
    target_id: "raw-githubusercontent-com-interagent-http-api-design"
  - link_type: "contradicts"
    target_id: "azure-delete-204-even-if-missing"
resolution: "Both stand as different guides' conventions: the Heroku-derived guide returns the full resource with 200, Azure returns 204 with no body. RFC 9110 recommends 204 when no further information is to be supplied and 200 when the response describes the status. The pack picks no winner."
superseded_by: "delete-body-conflict-v2"
---

## Statement

The Heroku-derived guide shows a synchronous DELETE answered with 200 and the full resource, which conflicts with the Azure rule to answer DELETE with 204 and no body.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
