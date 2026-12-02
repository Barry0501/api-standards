---
id: "capec111-json-hijacking-mechanism-v2"
title: "CAPEC-111 describes JSON hijacking: an attacker targets a system that uses JSON as a trans"
object_type: "claim"
status: "active"
statement: "CAPEC-111 describes JSON hijacking: an attacker targets a system that uses JSON as a transport between client and server and steals possibly confidential information in the JSON object by exploiting the loophole that the browser's Same Origin Policy does not stop JavaScript from one website being included and executed in the context of another."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["r3-09"]
evidence:
  - atom: "r3-09"
    run: "api-design-261130"
    source: "capec-mitre-org-data-definitions-111-html"
    evidence_uri: "_evidence/api-design-261130/sources/capec-111.txt"
    quote: "An attacker targets a system that uses JavaScript Object Notation (JSON) as a transport mechanism between the client and the server (common in Web 2.0 systems using AJAX) to steal possibly confidential information transmitted from the server back to the client inside the JSON object by taking advantage of the loophole in the browser's Same Origin Policy that does not prohibit JavaScript from one website to be included and executed in the context of another website."
link_types:
  - link_type: "supported-by"
    target_id: "capec-mitre-org-data-definitions-111-html"
---

## Statement

CAPEC-111 describes JSON hijacking: an attacker targets a system that uses JSON as a transport between client and server and steals possibly confidential information in the JSON object by exploiting the loophole that the browser's Same Origin Policy does not stop JavaScript from one website being included and executed in the context of another.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
