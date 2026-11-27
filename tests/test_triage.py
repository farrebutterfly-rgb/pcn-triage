import json
import sys
from datetime import date
from pathlib import Path

from fastapi.testclient import TestClient

from pcn_triage.api import create_app
from pcn_triage.extract import RuleExtractor
from pcn_triage.grounding import check, date_in_text
from pcn_triage.schema import Extraction, NoticeType

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "evals"))
import run as evalrun  # noqa: E402

NOTICE = """End-of-Life Notification
Manufacturer: Kallvik Microdevices
The following devices are discontinued: KM7712A, KM7712B.
Last Time Buy (LTB): 15 June 2027."""


class Scripted:
    """Returns a fixed extraction. Stands in for the model in tests."""

    def __init__(self, x: Extraction, name: str = "scripted"):
        self.x, self.name = x, name

    def extract(self, text: str) -> Extraction:
        return self.x


def ok(**kw) -> Extraction:
    base = dict(manufacturer="Kallvik Microdevices", notice_type=NoticeType.EOL,
                affected_parts=["KM7712A", "KM7712B"], last_time_buy=date(2027, 6, 15), summary="EOL")
    base.update(kw)
    return Extraction(**base)


def test_grounded_extraction_passes():
    assert check(ok(), NOTICE) == []


def test_invented_part_goes_to_review():
    r = check(ok(affected_parts=["KM7712A", "KM7712C"]), NOTICE)
    assert any("KM7712C" in x for x in r)


def test_invented_date_goes_to_review():
    r = check(ok(last_time_buy=date(2027, 6, 16)), NOTICE)
    assert any("last_time_buy" in x for x in r)


def test_eol_without_ltb_goes_to_review():
    assert "end of life without a last time buy date" in check(ok(last_time_buy=None), NOTICE)


def test_part_numbers_match_across_formatting():
    assert check(ok(affected_parts=["km 7712-a", "KM7712B"]), NOTICE) == []


def test_date_forms():
    assert date_in_text(date(2027, 3, 3), "Last order date: March 3, 2027.")
    assert date_in_text(date(2027, 4, 30), "Last time buy: 30.04.2027")
    assert not date_in_text(date(2027, 4, 30), "Last time buy: 2027-04-29")


def test_api_flags_hallucinated_part():
    c = TestClient(create_app(Scripted(ok(affected_parts=["KM9999"]))))
    r = c.post("/triage", json={"text": NOTICE}).json()
    assert r["needs_review"] is True
    assert any("KM9999" in x for x in r["reasons"])


def test_api_returns_502_when_model_fails():
    class Broken:
        name = "broken"

        def extract(self, text):
            raise TimeoutError("upstream")

    r = TestClient(create_app(Broken())).post("/triage", json={"text": NOTICE})
    assert r.status_code == 502


def test_api_rejects_empty_notice():
    assert TestClient(create_app(Scripted(ok()))).post("/triage", json={"text": "x"}).status_code == 422


def test_healthz_names_model():
    assert TestClient(create_app(Scripted(ok(), "azure:gpt-test"))).get("/healthz").json()["model"] == "azure:gpt-test"


def _cases():
    return [json.loads(x) for x in (ROOT / "evals" / "cases.jsonl").read_text(encoding="utf-8").splitlines() if x]


def test_eval_set_labels_are_grounded():
    """Every labelled part and date must be findable in its own notice, or the label is wrong."""
    for c in _cases():
        lab = c["label"]
        x = Extraction(manufacturer=None, notice_type=lab["notice_type"], affected_parts=lab["affected_parts"],
                       last_time_buy=lab["last_time_buy"], last_shipment=lab["last_shipment"], summary="-")
        bad = [r for r in check(x, c["text"]) if "not in source" in r]
        assert bad == [], (c["id"], bad)


def test_eval_set_review_labels_match_the_rule():
    """With a perfect extraction, the grounding check must flag exactly the cases labelled for review."""
    for c in _cases():
        lab = c["label"]
        x = Extraction(manufacturer=None, notice_type=lab["notice_type"], affected_parts=lab["affected_parts"],
                       last_time_buy=lab["last_time_buy"], last_shipment=lab["last_shipment"], summary="-")
        assert bool(check(x, c["text"])) == lab["needs_review"], c["id"]


def test_baseline_score_is_stable():
    """Locks the baseline so a change to the rules or the checker shows up as a diff, not a surprise."""
    res = evalrun.score(RuleExtractor(), _cases())
    assert (res["cases"], res["fully_correct"], res["wrong_and_unflagged"]) == (24, 13, 7)


def test_eval_catches_a_lying_model():
    """A model that invents one extra part on every notice must never pass unflagged."""
    class Liar(RuleExtractor):
        name = "liar"

        def extract(self, text):
            x = super().extract(text)
            return x.model_copy(update={"affected_parts": x.affected_parts + ["ZZ9999-FAKE"]})

    res = evalrun.score(Liar(), _cases())
    assert res["wrong_and_unflagged"] == 0
