---
id: "owasp-sensitive-flow-excess"
title: "API6:2023: excessive access to some business flows may harm the business; an endpoint is v"
object_type: "claim"
status: "active"
statement: "API6:2023: excessive access to some business flows may harm the business; an endpoint is vulnerable if it exposes such a sensitive flow without appropriately restricting access to it."
claim_type: "FAILURE_MODE"
confidence: "HIGH"
atom_ids: ["f1"]
evidence:
  - atom: "f1"
    run: "api-design-261130"
    source: "owasp-org-api-security-editions-2023-en-0xa6-unrestricted"
    evidence_uri: "_evidence/api-design-261130/sources/owasp-api6-flows.txt"
    quote: "When creating an API Endpoint, it is important to understand which business flow\nit exposes. Some business flows are more sensitive than others, in the sense\nthat excessive access to them may harm the business.\nCommon examples of sensitive business flows and risk of excessive access\nassociated with them:\nPurchasing a product flow - an attacker can buy all the stock of a high-demand\nitem at once and resell for a higher price (scalping)\nCreating a comment/post flow - an attacker can spam the system\nMaking a reservation - an attacker can reserve all the available time slots\nand prevent other users from using the system\nThe risk of excessive access might change between industries and businesses.\nFor example - creation of posts by a script might be considered as a risk of\nspam by one social network, but encouraged by another social network.\nAn API Endpoint is vulnerable if it exposes a sensitive business flow, without\nappropriately restricting the access to it."
link_types:
  - link_type: "supported-by"
    target_id: "owasp-org-api-security-editions-2023-en-0xa6-unrestricted"
---

## Statement

API6:2023: excessive access to some business flows may harm the business; an endpoint is vulnerable if it exposes such a sensitive flow without appropriately restricting access to it.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
