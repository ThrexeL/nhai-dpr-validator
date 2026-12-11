# DPR Validator — NHAI Hackathon 8.0

A deterministic rule engine that audits highway DPR packages and cost estimates, and reports every
contradiction it finds with an exact document, page, sheet and cell citation.

It is **not** a document chatbot. There are no LLM calls at validation time: the same inputs always
produce the same findings, which is what makes an observation usable as a scrutiny note.

The same shape — no finding without a citable source, no action without a verified actor — is what
production agent platforms are converging on. See [why this pattern travels beyond
highways](#why-this-pattern-travels-beyond-highways).

## Why this pattern travels beyond highways

This is the discipline production agent systems are converging on: no action without a verified
actor, no finding without evidence, every output traceable to a rule and a source.

Uber's Vibe platform describes the same shape — *"Vibe refuses a call that carries no verified
person"*, and destructive actions run only after a human confirms. Their answer is an
authorisation boundary; this engine's answer is a validation boundary. In both, the check is
deterministic and cannot be talked out of a finding by a persuasive model.

The domain here is highway documents. The engineering is a validator that either cites a cell or
says nothing.

## What it does

Given a DPR pack (main report PDF, technical schedules, design reports, cost-estimate workbook), it runs
16 rules across six families and emits one report:

| Family | Rules | What they check |
|---|---|---|
| `EST` | EST-001 … EST-004 | Workbook integrity, recap-to-sub-estimate traceability, hardcoded provisions |
| `CHN` | CHN-001 … CHN-003 | Chainage datum alignment, TCS schedule continuity, superseded schedules |
| `STR` | STR-001, STR-002 | Structure registers disagreeing on counts, structures priced at zero |
| `NUM` | NUM-001 | Sub-estimate numbering that does not identify a package |
| `STD` | STD-001, STD-002 | Contract schedules defining their own governing manual inconsistently; schedules describing a scope the project does not build |
| `PAV` | PAV-001 … PAV-004 | Design crust below the contract's stated minimum; pavement type contrary to the contract; investigations outside the project extent; drawings borrowed from another project |

Every observation carries `document + locator + extracted value + reference`, a severity, a recommended
action, and a `machine-generated · requires officer review` status.

## Run it

```bash
pip install openpyxl pymupdf

export DPR_DATA=/path/to/extracted     # folder holding PATSC Documents/, Reports/, ...
python dpr_validator/engine.py            # writes out/report.md and out/observations.json
python dpr_validator/engine.py --json     # JSON to stdout
python dpr_validator/engine.py --only EST-003   # one rule, does not touch out/report.md
```

The data path is taken from the `DPR_DATA` environment variable, or from the `DATA` default at the
top of `engine.py` if that is unset. The 680 MB sample pack is not shipped here, so a run without it
exits cleanly and tells you which files it looked for rather than raising a traceback. `out/report.md`
and `out/observations.json` in this repository are the committed output of the real run, so the
findings can be read without re-running anything.

## Result on the NH-753B sample package

16 rules evaluated, 14 fired, 2 passed cleanly — **18 observations (7 Critical, 9 Major, 2 Minor)**.

The strongest findings are the ones a checklist-style validator misses — some because they are about
whether the estimate can be traced at all, and some because they compare two documents against each
other rather than comparing one number against a threshold:

- **EST-004** — recap line 9A states ₹54.22 crore for major bridges, and that figure traces
  correctly to `Bridge!K39`. But the sheet actually named `Major Bridge` totals ₹18.49 crore and
  lists five bridges on chainages 15,428–77,200 m — outside the project's own 116,670–172,900 m
  extent. The recap and the sub-estimate price different structures. Same pattern on line 9B.
- **EST-003** — the utility-shifting line is typed as `=500000000/1.18` (₹42.37 crore) while the
  `UTILITY` sheet that should itemise it totals ₹10.00 crore and prices only electrical utilities.
  Reported as *detail does not reconcile*, not as over-provision: the DPR itself states the same
  ₹42.37 crore on page 51 and lists utilities the worksheet never prices.
- **STD-002** — the workbook's hidden `TCS Schedule` sheet carries 35 rows that mention six
  lanes (22,666 m), 18 of them described as *"widening the existing 4-lane carriageway to
  6-lane"* (17,843 m). The issued 126-row TCS schedule contains no six-lane wording at all,
  76 of its rows describing a four-lane carriageway. The project is 2-lane to 4-lane.
- **PAV-001** — Schedule B cl.5.3.1 says layer thicknesses "shall in no case be less than" BC 50 mm;
  the Pavement Design Report's Table 9-1 designs 40 mm. Rigid sections get a 200 mm GSB against a
  300 mm contractual floor. The contract closes the argument the design opens.
- **PAV-004** — page 131 of the pavement report is a reinforcement drawing whose title block reads
  "Preparation of DPR for Widening of Pipli–Bhavnagar-Section", PIU Bhavnagar, inside an NH-753B report.
- **EST-001** — 912 cells display `#REF!` across 33 sheets (386 are formulas containing a broken
  reference; the rest inherit it). Both numbers are reported because both are real measurements.

## Documents

| File | Contents |
|---|---|
| `docs/01-concept-note.md` | The problem, why a chatbot fails here, the approach, the findings |
| `docs/02-technical-documentation.md` | Architecture, full rule catalogue, provenance schema, how to add a rule |
| `docs/03-sample-outputs.md` | All 18 observations with their evidence rows |
| `docs/04-scoring-alignment.md` | Evidence mapped to the four scoring heads |
| `out/report.md` | The generated report |
| `out/observations.json` | The same findings, machine-readable |

## Scope and limits

- Tuned and tested on one package (NH-753B). Consultant-specific column layouts are not yet normalised.
- Rules check **arithmetic, provenance and contractual consistency**. The `PAV` family compares the
  design against minimums the contract itself states (Schedule B) — it does not judge whether a design
  is adequate beyond what the documents already require.
- Findings are candidates for officer review, not verdicts. Two early draft findings were withdrawn
  after source verification; that record is kept in `docs/03-sample-outputs.md`.

The 680 MB NH-753B sample dataset is **not** in this repository — it is NHAI hackathon material and
stays external, as the hackathon terms require. Every finding cites a cell or page a reviewer can check
against the copy NHAI already holds.

## Demo walkthrough

`demo/demo-nhai-dpr-validator.mp4` in the submission package — 3:09 (188.9 s), 1080p, 8 narrated
slides. Every number and citation drawn on screen is read from `out/observations.json` at render
time; nothing is typed by hand. Regenerate with `python tools/make_video.py` (needs `edge-tts` and
`ffmpeg` on PATH). The mp4 is not committed here — it ships inside the submitted zip.
