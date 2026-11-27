"""Runs an extractor over evals/cases.jsonl and scores it against the labels.

The number that matters is `wrong_and_unflagged`: notices where a field a buyer acts on
(type, parts, LTB, LTS) is wrong and the grounding check still let it through without review.
Everything else is convenience.

  python evals/run.py               # offline baseline
  python evals/run.py --azure       # Azure OpenAI, needs AZURE_OPENAI_ENDPOINT/DEPLOYMENT and az login
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from pcn_triage.extract import AzureExtractor, Extractor, RuleExtractor
from pcn_triage.grounding import check

HERE = Path(__file__).parent


def _n(p: str) -> str:
    return "".join(ch for ch in p.upper() if ch.isalnum())


def _d(v: date | str | None) -> str | None:
    return v.isoformat() if isinstance(v, date) else v


def score(ex: Extractor, cases: list[dict]) -> dict:
    rows, tp, fp, fn = [], 0, 0, 0
    for c in cases:
        lab = c["label"]
        t0 = time.perf_counter()
        try:
            x = ex.extract(c["text"])
            err = None
        except Exception as e:  # counted, never hidden
            x, err = None, f"{type(e).__name__}: {e}"
        ms = round((time.perf_counter() - t0) * 1000)
        if x is None:
            rows.append({"id": c["id"], "error": err, "ms": ms, "wrong": True, "review": True})
            continue
        got, want = {_n(p) for p in x.affected_parts}, {_n(p) for p in lab["affected_parts"]}
        tp, fp, fn = tp + len(got & want), fp + len(got - want), fn + len(want - got)
        reasons = check(x, c["text"])
        wrong = {
            "type": x.notice_type.value != lab["notice_type"],
            "parts": got != want,
            "ltb": _d(x.last_time_buy) != lab["last_time_buy"],
            "lts": _d(x.last_shipment) != lab["last_shipment"],
        }
        rows.append({"id": c["id"], "ms": ms, "wrong_fields": [k for k, v in wrong.items() if v],
                     "wrong": any(wrong.values()), "review": bool(reasons), "reasons": reasons,
                     "expected_review": lab["needs_review"]})
    n = len(rows)
    unflagged = [r["id"] for r in rows if r["wrong"] and not r["review"]]
    return {
        "model": ex.name,
        "cases": n,
        "fully_correct": sum(not r["wrong"] for r in rows),
        "part_precision": round(tp / (tp + fp), 3) if tp + fp else None,
        "part_recall": round(tp / (tp + fn), 3) if tp + fn else None,
        "ltb_correct": sum("ltb" not in r.get("wrong_fields", ["ltb"]) for r in rows),
        "sent_to_review": sum(r["review"] for r in rows),
        "wrong_and_unflagged": len(unflagged),
        "wrong_and_unflagged_ids": unflagged,
        "errors": sum("error" in r for r in rows),
        "p50_ms": sorted(r["ms"] for r in rows)[n // 2],
        "rows": rows,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--azure", action="store_true")
    a = ap.parse_args()
    cases = [json.loads(line) for line in (HERE / "cases.jsonl").read_text(encoding="utf-8").splitlines() if line]
    ex: Extractor = AzureExtractor() if a.azure else RuleExtractor()
    res = score(ex, cases)
    out = HERE / "results" / (f"{ex.name.replace(':', '-')}{'.live' if a.azure else ''}.json")
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(res, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in res.items() if k != "rows"}, indent=2))


if __name__ == "__main__":
    main()
