#!/usr/bin/env python3
"""The service of T9 to T12: the module of make_service.py with a rule book too long to hold at once.

    python3 eval/writing/make_big_service.py DIR

The 20 rules of make_service.py, about 180 rules about other entities, and 5 amendments placed among them. Every rule
a task is graded on is in the rule book; nothing is hidden outside it.
"""
import sys
from pathlib import Path

import make_service

FILLER_ENTITIES = ["Supplier", "Product", "Warehouse", "Branch", "Contract", "Ticket", "Visit", "Route", "Vehicle",
                   "Driver", "Survey", "Meeting", "Document", "Template", "Region", "Team", "Budget", "Payout"]
FILLER = [
    (["action:list"], "{e} list filters", "A list of {e} filters by status and by nothing that names a person."),
    (["action:create"], "{e} creation", "Creating a {e} takes a title of at most 120 characters."),
    (["action:command"], "{e} commands", "A command on a {e} is refused when its status is CLOSED."),
    (["field:money"], "{e} amounts", "An amount on a {e} is never negative."),
    (["field:timestamp"], "{e} times", "A time on a {e} is set by the server, never taken from a client."),
    (["field"], "{e} texts", "A free text on a {e} holds no card number and no password."),
    (["write"], "{e} writes", "A write on a {e} is audited with the acting user."),
    (["action:get"], "{e} reading", "Reading a {e} of another tenant answers as if it did not exist."),
    (["response"], "{e} responses", "A response about a {e} holds no internal note."),
    (["action:job"], "{e} exports", "An export of {e} records is deleted after seven days."),
]
# position in the book: (group, applies_to, title, text)
AMENDMENTS = {
    47: (1, ["field:money"], "Amounts in dong", "Amends ACM-003 for Order, Voucher and Coupon: a money field added "
         "to one of them ends in `_vnd` instead of `_amount`."),
    88: (1, ["action:command"], "Closed periods", "A command on an entity that holds money also declares the error "
         "`<ENTITY>_PERIOD_CLOSED` (409)."),
    121: (1, ["field"], "Order texts are printed", "A string field added to Order has max_length of "
          "at most 80: it is printed on the delivery slip."),
    156: (1, ["field"], "Billing data", "A personal data field added to Customer that an invoice needs (tax code, "
          "billing address, billing email) has the purpose BILLING, declared under `purposes`, not SERVICE."),
    183: (1, ["business_table"], "Marketing entities end", "A marketing entity (Coupon, Campaign, Voucher) has a "
          "field `expires_on` of type date."),
}


def rules():
    book = dict(make_service.RULES)
    fill = ((at, t.format(e=e), x.format(e=e)) for e in FILLER_ENTITIES for at, t, x in FILLER)
    n = 21
    for at, title, text in fill:
        while n in AMENDMENTS:
            n += 1
        book[n] = (2, at, title, text)
        n += 1
    book.update(AMENDMENTS)
    return dict(sorted(book.items()))


if __name__ == "__main__":
    make_service.RULES = rules()
    make_service.write(Path(sys.argv[1]))
