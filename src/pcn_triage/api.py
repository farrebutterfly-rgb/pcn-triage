"""HTTP service. POST a notice, get the fields and whether a person must review it."""

from __future__ import annotations

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from .extract import Extractor, from_env
from .grounding import check
from .schema import Result


class Notice(BaseModel):
    text: str = Field(..., min_length=20, max_length=50_000)


def create_app(extractor: Extractor | None = None) -> FastAPI:
    app = FastAPI(title="pcn-triage", version="0.1.0")
    ex = extractor or from_env()

    @app.get("/healthz")
    def healthz() -> dict[str, str]:
        return {"status": "ok", "model": ex.name}

    @app.post("/triage", response_model=Result)
    def triage(n: Notice) -> Result:
        try:
            x = ex.extract(n.text)
        except Exception as e:  # the caller gets a clear 502, the notice goes to a person
            raise HTTPException(status_code=502, detail=f"extraction failed: {type(e).__name__}") from e
        reasons = check(x, n.text)
        return Result(extraction=x, needs_review=bool(reasons), reasons=reasons, model=ex.name)

    return app


app = create_app()
