"""Two extractors behind one interface.

RuleExtractor is a regex baseline that runs offline. It is what the model has to beat.
AzureExtractor calls Azure OpenAI with structured outputs. It authenticates with Entra ID
(DefaultAzureCredential: managed identity in Azure, `az login` locally), so no API key exists.
"""

from __future__ import annotations

import os
import re
from datetime import date, datetime
from typing import Protocol

from .schema import Extraction, NoticeType

SYSTEM = (
    "You read change notices from electronic component manufacturers for a purchasing team. "
    "Fill the schema from the notice only. Copy part numbers exactly as written. "
    "Leave a field empty if the notice does not state it; never infer a date. "
    "notice_type: EOL or PDN when parts are discontinued, PCN for any other change, OTHER if neither."
)


class Extractor(Protocol):
    name: str

    def extract(self, text: str) -> Extraction: ...


# ---------- baseline ----------

_PART = re.compile(r"\b(?=[A-Z0-9\-]*\d)(?=[A-Z0-9\-]*[A-Z])[A-Z0-9][A-Z0-9\-]{4,}[A-Z0-9]\b")
_NOT_PARTS = {"PCN", "EOL", "PDN", "ISO", "RoHS", "REACH", "AEC-Q100", "AEC-Q101", "AEC-Q200"}
_DATE_PATTERNS = [
    (re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b"), "%Y-%m-%d"),
    (re.compile(r"\b(\d{1,2}) (January|February|March|April|May|June|July|August|September|October|"
                r"November|December) (\d{4})\b", re.IGNORECASE), "%d %B %Y"),
    (re.compile(r"\b(January|February|March|April|May|June|July|August|September|October|November|"
                r"December) (\d{1,2}), (\d{4})\b", re.IGNORECASE), "%B %d, %Y"),
]


def _first_date_after(label: re.Pattern[str], text: str) -> date | None:
    m = label.search(text)
    if not m:
        return None
    tail = text[m.end(): m.end() + 80]
    for rx, fmt in _DATE_PATTERNS:
        d = rx.search(tail)
        if d:
            try:
                return datetime.strptime(d.group(0), fmt).date()
            except ValueError:
                return None
    return None


class RuleExtractor:
    name = "rules"

    def extract(self, text: str) -> Extraction:
        low = text.lower()
        if re.search(r"end[- ]of[- ]life|\beol\b|discontinu|obsolete", low):
            kind = NoticeType.PDN if "pdn" in low or "discontinuance notice" in low else NoticeType.EOL
        elif re.search(r"\bpcn\b|change notification|process change|site change|transfer", low):
            kind = NoticeType.PCN
        else:
            kind = NoticeType.OTHER
        parts: list[str] = []
        for p in _PART.findall(text):
            if p not in _NOT_PARTS and p not in parts and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", p):
                parts.append(p)
        mfr = re.search(r"^(?:From|Manufacturer|Issued by):\s*(.+)$", text, re.MULTILINE | re.IGNORECASE)
        return Extraction(
            manufacturer=mfr.group(1).strip() if mfr else None,
            notice_type=kind,
            affected_parts=parts,
            last_time_buy=_first_date_after(re.compile(r"last[- ]time[- ]buy|\bLTB\b|last order", re.IGNORECASE), text),
            last_shipment=_first_date_after(re.compile(r"last[- ]time[- ]ship|last shipment|\bLTS\b", re.IGNORECASE), text),
            summary=text.strip().splitlines()[0][:280] if text.strip() else "",
        )


# ---------- Azure OpenAI ----------

class AzureExtractor:
    """Needs AZURE_OPENAI_ENDPOINT and AZURE_OPENAI_DEPLOYMENT. Auth is Entra ID only."""

    def __init__(self, endpoint: str | None = None, deployment: str | None = None,
                 api_version: str = "2024-10-21") -> None:
        from azure.identity import DefaultAzureCredential, get_bearer_token_provider
        from openai import AzureOpenAI

        self.endpoint = endpoint or os.environ["AZURE_OPENAI_ENDPOINT"]
        self.deployment = deployment or os.environ["AZURE_OPENAI_DEPLOYMENT"]
        self.name = f"azure:{self.deployment}"
        token = get_bearer_token_provider(DefaultAzureCredential(), "https://cognitiveservices.azure.com/.default")
        self.client = AzureOpenAI(azure_endpoint=self.endpoint, azure_ad_token_provider=token,
                                  api_version=api_version)

    def extract(self, text: str) -> Extraction:
        chat = self.client.beta.chat.completions if hasattr(self.client, "beta") else self.client.chat.completions
        r = chat.parse(
            model=self.deployment,
            temperature=0,
            messages=[{"role": "system", "content": SYSTEM}, {"role": "user", "content": text}],
            response_format=Extraction,
        )
        msg = r.choices[0].message
        if msg.parsed is None:
            raise RuntimeError(f"model refused or returned no structure: {msg.refusal}")
        return msg.parsed


def from_env() -> Extractor:
    """Azure when it is configured, otherwise the offline baseline."""
    if os.environ.get("AZURE_OPENAI_ENDPOINT") and os.environ.get("AZURE_OPENAI_DEPLOYMENT"):
        return AzureExtractor()
    return RuleExtractor()
