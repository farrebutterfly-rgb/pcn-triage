"""What one change notice turns into. The model fills this; the grounding check decides if a person must look."""

from __future__ import annotations

from datetime import date
from enum import StrEnum

from pydantic import BaseModel, Field


class NoticeType(StrEnum):
    PCN = "PCN"  # product change: process, site, material, datasheet
    EOL = "EOL"  # end of life / discontinuation
    PDN = "PDN"  # product discontinuation notice, used by some manufacturers instead of EOL
    OTHER = "OTHER"


class Extraction(BaseModel):
    """Fields a buyer acts on. Anything not stated in the notice stays empty."""

    manufacturer: str | None = Field(None, description="Manufacturer issuing the notice, as written in it.")
    notice_type: NoticeType
    affected_parts: list[str] = Field(default_factory=list, description="Manufacturer part numbers, copied verbatim.")
    last_time_buy: date | None = Field(None, description="Last time buy date if the notice states one.")
    last_shipment: date | None = Field(None, description="Last shipment date if the notice states one.")
    summary: str = Field(..., max_length=280, description="One sentence: what changes for the buyer.")


class Result(BaseModel):
    extraction: Extraction
    needs_review: bool
    reasons: list[str] = Field(default_factory=list)
    model: str
