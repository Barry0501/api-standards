---
id: "capec111-json-hijacking-mechanism"
title: "CAPEC-111 describes JSON hijacking as stealing data returned in a JSON object by using the"
object_type: "claim"
status: "deprecated"
statement: "CAPEC-111 describes JSON hijacking as stealing data returned in a JSON object by using the fact that the browser's Same Origin Policy does not stop script from one site being included and run in another site's context."
claim_type: "FAILURE_MODE"
confidence: "HIGH"
atom_ids: ["r2-68"]
evidence:
  - atom: "r2-68"
    run: "api-design-261130"
    source: "capec-mitre-org-data-definitions-111-html"
    evidence_uri: "_evidence/api-design-261130/sources/capec-111.txt"
    quote: "by taking advantage of the loophole in the browser's Same Origin Policy that does not prohibit JavaScript from one website to be included and executed in the context of another website."
link_types:
  - link_type: "supported-by"
    target_id: "capec-mitre-org-data-definitions-111-html"
superseded_by: "capec111-json-hijacking-mechanism-v2"
---

## Statement

CAPEC-111 describes JSON hijacking as stealing data returned in a JSON object by using the fact that the browser's Same Origin Policy does not stop script from one site being included and run in another site's context.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
