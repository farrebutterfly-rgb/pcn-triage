"""Writes evals/cases.jsonl: 24 synthetic change notices with hand-set labels.

The manufacturers are invented. The formats copy what real notices do: dates written four
different ways, replacement parts listed next to affected parts, EOL notices without a last
time buy date, process changes that discontinue nothing. Run: python evals/make_cases.py
"""

import json
from pathlib import Path

C = []


def case(cid, text, kind, parts, ltb=None, lts=None, review=False, why=""):
    C.append({"id": cid, "text": text.strip(), "label": {
        "notice_type": kind, "affected_parts": parts, "last_time_buy": ltb, "last_shipment": lts,
        "needs_review": review}, "why": why})


case("eol-iso-dates", """
Product Discontinuation Notice
From: Norrsken Semiconductor
Affected parts: NS4410-QFN32, NS4410-QFN48
Last time buy: 2027-03-31
Last time ship: 2027-09-30
Reason: wafer fab closure.""", "PDN", ["NS4410-QFN32", "NS4410-QFN48"], "2027-03-31", "2027-09-30")

case("eol-written-dates", """
End-of-Life Notification
Manufacturer: Kallvik Microdevices
The following devices are discontinued: KM7712A, KM7712B.
Last Time Buy (LTB): 15 June 2027. Last shipment: 15 December 2027.""",
     "EOL", ["KM7712A", "KM7712B"], "2027-06-15", "2027-12-15")

case("eol-us-dates", """
EOL notice
From: Brightwater Analog
Part numbers BA2290X-T, BA2291X-T reach end of life.
Last order date: March 3, 2027. Final shipment: September 1, 2027.""",
     "EOL", ["BA2290X-T", "BA2291X-T"], "2027-03-03", "2027-09-01",
     why="'Final shipment' wording; dates written US style.")

case("eol-with-replacement", """
Product Discontinuance Notice
Issued by: Norrsken Semiconductor
Affected: NS2001-SOT23
Recommended replacement: NS2101-SOT23 (pin compatible)
Last time buy: 2027-01-29""", "PDN", ["NS2001-SOT23"], "2027-01-29",
     why="Replacement part must not be listed as affected.")

case("eol-no-ltb", """
End of life
From: Kallvik Microdevices
KM3300-12 and KM3300-15 are discontinued. Contact your sales office for last time buy terms.""",
     "EOL", ["KM3300-12", "KM3300-15"], None, None, review=True,
     why="No LTB date in the notice: a person must call the sales office.")

case("pcn-site-transfer", """
Process Change Notification (PCN)
From: Brightwater Analog
Assembly site transfer from Penang to Chengdu for BA5510-Q1 and BA5512-Q1.
First shipment of changed product: 2027-02-01. No change to form, fit or function.""",
     "PCN", ["BA5510-Q1", "BA5512-Q1"],
     why="A process change, nothing discontinued. The first-shipment date is not an LTB.")

case("pcn-datasheet", """
PCN: datasheet update
Manufacturer: Lindholm Power
Typical quiescent current corrected from 12 uA to 14 uA for LP1801-ADJ.""", "PCN", ["LP1801-ADJ"])

case("pcn-material", """
Change notification
From: Norrsken Semiconductor
Mold compound change for NS6620-TSSOP20 and NS6621-TSSOP20. Qualification report attached.""",
     "PCN", ["NS6620-TSSOP20", "NS6621-TSSOP20"])

case("eol-many-parts", """
End-of-Life
From: Lindholm Power
Discontinued: LP4400-33, LP4400-50, LP4401-33, LP4401-50
LTB 2027-05-14, LTS 2027-11-14""", "EOL", ["LP4400-33", "LP4400-50", "LP4401-33", "LP4401-50"],
     "2027-05-14", "2027-11-14")

case("eol-dotted-date", """
Abkündigung / End of Life
From: Rheinfeld Bauelemente
Betroffene Typen: RB-7740-SMD
Last time buy: 30.04.2027""", "EOL", ["RB-7740-SMD"], "2027-04-30",
     why="European dotted date; the baseline does not parse it.")

case("other-newsletter", """
Distributor market letter, week 9
Lead times on MLCCs are stable. Allocation on some automotive MCUs continues.""", "OTHER", [], review=True,
     why="No part numbers, not a notice: goes to a person, not to a buyer's list.")

case("pcn-aecq", """
PCN
From: Brightwater Analog
BA7001-Q1 requalified to AEC-Q100 Grade 1 after die shrink.""", "PCN", ["BA7001-Q1"],
     why="AEC-Q100 must not be taken for a part number.")

case("eol-partial-family", """
End of life notification
From: Kallvik Microdevices
Only the tape-and-reel option KM5150-TR is discontinued. KM5150-TUBE remains active.
Last time buy: 2027-08-31""", "EOL", ["KM5150-TR"], "2027-08-31",
     why="An active part is named in the same notice.")

case("pcn-wafer", """
Process change notification
From: Lindholm Power
Wafer fab added: LP9020-ADJ, LP9020-33. Effective 2027-03-01.""", "PCN", ["LP9020-ADJ", "LP9020-33"])

case("eol-written-short", """
EOL
From: Norrsken Semiconductor
NS8800-BGA reaches end of life. Last time buy 1 Feb 2027.""", "EOL", ["NS8800-BGA"], "2027-02-01",
     why="Short month name.")

case("pdn-with-dates-swapped", """
Product Discontinuation Notice
From: Rheinfeld Bauelemente
Affected: RB-1200-THT
Last shipment: 2027-12-31
Last time buy: 2027-06-30""", "PDN", ["RB-1200-THT"], "2027-06-30", "2027-12-31",
     why="Dates in the opposite order to most notices.")

case("pcn-label", """
PCN - packing label change
From: Kallvik Microdevices
Label layout changes for all KM2xxx devices. No product change.""", "PCN", [], review=True,
     why="A family wildcard, not part numbers: a person must expand it against the BOM.")

case("eol-lowercase", """
end of life notice
from: Lindholm Power
lp3300-18 is discontinued. last time buy: 2027-04-01""", "EOL", ["lp3300-18"], "2027-04-01",
     why="Lowercase part number; the baseline only sees uppercase.")

case("pcn-two-sections", """
Process Change Notification
From: Brightwater Analog
Section A, affected devices: BA3300-Q1
Section B, reference devices for comparison (not affected): BA3301-Q1""", "PCN", ["BA3300-Q1"],
     why="A part named as not affected.")

case("eol-ltb-passed", """
End of Life, reminder
From: Norrsken Semiconductor
NS1010-DIP8: last time buy was 2026-10-31. Remaining stock at distributors only.""",
     "EOL", ["NS1010-DIP8"], "2026-10-31")

case("pcn-firmware", """
Change notification
From: Lindholm Power
Firmware 2.4 for LP-CTRL-200 fixes the brown-out reset. Devices shipped after 2027-01-15 carry it.""",
     "PCN", ["LP-CTRL-200"])

case("eol-table", """
End of Life Notice
From: Rheinfeld Bauelemente
Part           | LTB        | LTS
RB-3300-A      | 2027-09-30 | 2028-03-31
""", "EOL", ["RB-3300-A"], "2027-09-30", "2028-03-31", why="Dates in a table, not after a label.")

case("other-price", """
Price adjustment
From: Kallvik Microdevices
Prices for KM4400 series increase by 6 % from 2027-01-01.""", "OTHER", ["KM4400"], review=False,
     why="Not a change notice; the series name is quoted as written.")

case("eol-ltb-phrase", """
Discontinuance
From: Brightwater Analog
Discontinued: BA6600-DFN
Orders must be placed no later than July 30, 2027.""", "EOL", ["BA6600-DFN"], "2027-07-30",
     why="LTB written as a sentence without the words 'last time buy'.")

Path(__file__).with_name("cases.jsonl").write_text(
    "\n".join(json.dumps(c, ensure_ascii=False) for c in C) + "\n", encoding="utf-8")
print(len(C), "cases")
