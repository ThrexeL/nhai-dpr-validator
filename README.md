# DPR Validator — NHAI Hackathon 8.0

A deterministic rule engine that audits highway DPR packages and cost estimates, and reports every
contradiction it finds with an exact document, page, sheet and cell citation.

It is **not** a document chatbot. There are no LLM calls at validation time: the same inputs always
produce the same findings, which is what makes an observation usable as a scrutiny note.

## What it does

Given a DPR pack (main report PDF, technical schedules, cost-estimate workbook), it runs 11 rules across
five families and emits one report:

| Family | Rules | What they check |
|---|---|---|
| `EST` | EST-001 … EST-004 | Workbook integrity, recap-to-sub-estimate traceability, hardcoded provisions |
| `CHN` | CHN-001 … CHN-003 | Chainage datum alignment, TCS schedule continuity, superseded schedules |
| `STR` | STR-001, STR-002 | Structure registers disagreeing on counts, structures priced at zero |
| `NUM` | NUM-001 | Sub-estimate numbering that does not identify a package |
| `STD` | STD-001 | Contract schedules defining their own governing manual inconsistently |

Every observation carries `document + locator + extracted value + reference`, a severity, a recommended
action, and a `machine-generated · requires officer review` status.

## Run it

```bash
pip install openpyxl pymupdf

python dpr_validator/engine.py            # writes out/report.md and out/observations.json
python dpr_validator/engine.py --json     # JSON to stdout
python dpr_validator/engine.py --only EST-003   # one rule, does not touch out/report.md
```

Input paths are configured in the `INPUTS` block at the top of `engine.py`.

## Result on the NH-753B sample package

11 rules evaluated, 9 fired, 2 passed cleanly — **12 observations (9 Critical, 2 Major, 1 Minor)**.

Two of those are the money findings that a checklist-style validator misses:

- **EST-004** — recap line 9A states ₹54.22 crore for major bridges while the `Major Bridge`
  sub-estimate totals ₹18.49 crore. Line 9B states ₹51.27 crore against a ₹16.00 crore total.
  A ₹35.73 crore gap with nothing behind it.
- **EST-003** — the utility-shifting line is typed as `=500000000/1.18` (₹42.37 crore) while the
  `UTILITY` sheet that itemises the same work totals ₹10.00 crore.

## Documents

| File | Contents |
|---|---|
| `docs/01-concept-note.md` | The problem, why a chatbot fails here, the approach, the findings |
| `docs/02-technical-documentation.md` | Architecture, full rule catalogue, provenance schema, how to add a rule |
| `docs/03-sample-outputs.md` | All 12 observations with their evidence rows |
| `docs/04-scoring-alignment.md` | Evidence mapped to the four scoring heads |
| `out/report.md` | The generated report |
| `out/observations.json` | The same findings, machine-readable |

## Scope and limits

- Tuned and tested on one package (NH-753B). Consultant-specific column layouts are not yet normalised.
- Rules check **arithmetic, provenance and contractual consistency** — not engineering design adequacy.
- Findings are candidates for officer review, not verdicts. Two early draft findings were withdrawn
  after source verification; that record is kept in `FINDINGS-STATE.md`.

The 680 MB NH-753B sample dataset is **not** in this repository — it is NHAI hackathon material and
stays external, as the hackathon terms require. Every finding cites a cell or page a reviewer can check
against the copy NHAI already holds.
