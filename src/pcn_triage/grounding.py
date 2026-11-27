"""Checks the extraction against the notice text. Nothing the model writes is trusted without it.

A part number or a date that is not in the source sends the notice to a person. So does an EOL
without a last time buy date, because that is the one field a buyer cannot do without.
"""

from __future__ import annotations

import re
from datetime import date

from .schema import Extraction, NoticeType

_MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august",
           "september", "october", "november", "december"]


def _norm(s: str) -> str:
    return re.sub(r"[\s\-_/.]", "", s).upper()


def date_forms(d: date) -> list[str]:
    """The ways a date is commonly written in notices."""
    m = _MONTHS[d.month - 1]
    return [
        d.isoformat(),
        f"{d.year}/{d.month:02d}/{d.day:02d}",
        f"{d.day:02d}.{d.month:02d}.{d.year}",
        f"{d.month:02d}/{d.day:02d}/{d.year}",
        f"{d.day:02d}/{d.month:02d}/{d.year}",
        f"{d.day} {m} {d.year}",
        f"{d.day} {m[:3]} {d.year}",
        f"{m} {d.day}, {d.year}",
        f"{m[:3]} {d.day}, {d.year}",
        f"{d.day}-{m[:3]}-{d.year}",
    ]


def date_in_text(d: date, text: str) -> bool:
    low = text.lower()
    return any(f in low for f in date_forms(d))


def check(x: Extraction, text: str) -> list[str]:
    """Returns the reasons a person must review this notice. Empty means it can pass without review."""
    reasons: list[str] = []
    flat = _norm(text)
    for p in x.affected_parts:
        if _norm(p) not in flat:
            reasons.append(f"part number not in source: {p}")
    for name in ("last_time_buy", "last_shipment"):
        d = getattr(x, name)
        if d is not None and not date_in_text(d, text):
            reasons.append(f"{name} not in source: {d.isoformat()}")
    if x.notice_type in (NoticeType.EOL, NoticeType.PDN) and x.last_time_buy is None:
        reasons.append("end of life without a last time buy date")
    if not x.affected_parts:
        reasons.append("no part numbers found")
    if x.manufacturer and x.manufacturer.lower() not in text.lower():
        reasons.append(f"manufacturer not in source: {x.manufacturer}")
    return reasons
