---
id: "heroku-full-resource-v2"
title: "The Heroku-derived guide says to provide the full resource representation whenever possibl"
object_type: "claim"
status: "active"
statement: "The Heroku-derived guide says to provide the full resource representation whenever possible, and always on 200 and 201 responses including PUT, PATCH and DELETE, and shows a DELETE answered with 200 OK and the resource's attributes."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["d-06"]
evidence:
  - atom: "d-06"
    run: "api-design-261130"
    source: "raw-githubusercontent-com-interagent-http-api-design"
    evidence_uri: "_evidence/api-design-261130/sources/heroku-full-resources.txt"
    quote: "Provide the full resource representation (i.e. the object with all\nattributes) whenever possible in the response. Always provide the full\nresource on 200 and 201 responses, including `PUT`/`PATCH` and `DELETE`\nrequests, e.g.:\n```bash\n$ curl -X DELETE \\\nhttps://service.com/apps/1f9b/domains/0fd4\nHTTP/1.1 200 OK\nContent-Type: application/json;charset=utf-8\n...\n{\n\"created_at\": \"2012-01-01T12:00:00Z\",\n\"hostname\": \"subdomain.example.com\","
link_types:
  - link_type: "supported-by"
    target_id: "raw-githubusercontent-com-interagent-http-api-design"
---

## Statement

The Heroku-derived guide says to provide the full resource representation whenever possible, and always on 200 and 201 responses including PUT, PATCH and DELETE, and shows a DELETE answered with 200 OK and the resource's attributes.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
