# pcn-triage

Reads change notices from electronic component manufacturers (PCN, EOL, PDN) and turns them into the
fields a buyer acts on: which part numbers, what kind of change, last time buy, last shipment. Runs on
Azure OpenAI in Sweden Central with Entra ID only. There is no API key anywhere: locally it uses
`az login`, in Azure a managed identity.

The model is not trusted on its own. Every part number and date it returns is checked against the
notice text. Anything it cannot find there, and every end of life notice without a last time buy date,
goes to a person.

It is the extraction step that sits on top of [wattvik-signals](https://github.com/farrebutterfly-rgb/wattvik-signals),
which collects the notices.

## What is measured

24 labelled notices in `evals/cases.jsonl`. The manufacturers are invented; the formats are the ones
real notices use: dates written four ways, replacement parts listed next to affected parts, EOL without
a date, dates in a table, a part named as "not affected".

The number that matters is **wrong and unflagged**: a field a buyer acts on is wrong, and the check still
let it through without review.

| Extractor | Fully correct | Part precision / recall | LTB correct | Sent to review | Wrong and unflagged |
| --- | --- | --- | --- | --- | --- |
| Regex baseline (`rules`) | 13 / 24 | 0.91 / 0.97 | 21 / 24 | 7 | **7** |
| Azure OpenAI `gpt-4.1-mini` | not run yet | | | | |

What the baseline run shows about the check itself: it catches anything **invented** (a test adds a fake
part to every notice and all 24 are flagged), but it cannot catch a part that is **in** the text and
misread, such as a replacement part taken for an affected one. Those 7 are why the model has to beat
the baseline, and why the review queue stays.

Run the model yourself:

```bash
az login
export AZURE_OPENAI_ENDPOINT=https://<your-resource>.openai.azure.com
export AZURE_OPENAI_DEPLOYMENT=gpt-4.1-mini
uv run python evals/run.py --azure
```

The result is written to `evals/results/`. The live result file is not committed.

## Run it

```bash
uv sync
uv run pytest -q                 # 14 tests, no network
uv run python evals/run.py       # offline baseline
uv run uvicorn pcn_triage.api:app --app-dir src --port 8000
curl -s localhost:8000/triage -H 'content-type: application/json' \
  -d '{"text":"End of life\nFrom: Kallvik Microdevices\nKM3300-12 is discontinued. Contact sales for last time buy terms."}'
```

```json
{"extraction": {"manufacturer": "Kallvik Microdevices", "notice_type": "EOL", "affected_parts": ["KM3300-12"],
 "last_time_buy": null, "last_shipment": null, "summary": "End of life"},
 "needs_review": true, "reasons": ["end of life without a last time buy date"], "model": "rules"}
```

Without `AZURE_OPENAI_*` set, the service uses the offline baseline, so it runs anywhere.

## Deploy to Azure

`infra/main.bicep` creates, in one resource group:

- Azure OpenAI in Sweden Central with `disableLocalAuth: true`, so keys cannot be used
- a `gpt-4.1-mini` deployment
- a user-assigned managed identity with only the *Cognitive Services OpenAI User* role on that account
- Container Apps (scale to zero) running the API as that identity, with Log Analytics

```bash
az group create -n rg-pcn-triage -l swedencentral
az deployment group create -g rg-pcn-triage -f infra/main.bicep -p image=<registry>/pcn-triage:<tag>
```

CI compiles the Bicep, builds the image, lints, runs the tests and the offline eval on every push.

## Layout

| Path | What |
| --- | --- |
| `src/pcn_triage/schema.py` | The structured output the model fills |
| `src/pcn_triage/extract.py` | Regex baseline and the Azure OpenAI extractor (structured outputs, temperature 0) |
| `src/pcn_triage/grounding.py` | The check against the source text |
| `src/pcn_triage/api.py` | FastAPI: `POST /triage`, `GET /healthz` |
| `evals/` | Cases, the generator that writes them, the scorer |
| `infra/main.bicep` | Azure resources |

## Not done yet

- The live run against Azure OpenAI. The table above gets the row when it has been run.
- Real notices. The 24 cases are synthetic; a real set needs notices from manufacturers whose terms allow it.
- Private networking for the OpenAI account (`publicNetworkAccess` is on; access still requires Entra ID).
