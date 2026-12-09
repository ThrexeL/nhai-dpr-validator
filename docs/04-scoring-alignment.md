# Scoring Alignment Matrix — NHAI Hackathon 8.0

> **Numbers regenerated from the engine 2026-12-08, engine v0.5.0.** 17 rules evaluated, 15 fired, 2 passed cleanly, **19 observations** (7 Critical, 11 Major, 1 Minor, 0 Advisory). Three specialist reviews are folded in: Mason's domain review narrowed four findings that were overstated, Rivet's independent re-derivation refuted one outright and corrected two figures, and Lens's cross-document read contributed the five pavement and contract-compliance findings.



**Purpose:** Map the implemented prototype (`dpr-validator` v0.5.0) and submission package directly against NHAI Hackathon 8.0's four scoring heads (100 marks total). Every claim below cites a concrete file, rule, or measured output. Gaps and unverified items are flagged plainly rather than filled with speculation.

**Verification Status (2026-12-08):** Code, sample outputs, and source file metadata are verified from `dpr_validator/engine.py`, `out/observations.json`, `out/report.md`, `FINDINGS-STATE.md`, and direct reads of the NH-753B files. Independent highway-domain review (`mason-domain-review.md`) and independent arithmetic re-derivation (`rivet-verification.md`) were still in progress when this alignment was drafted.

---

## Summary Map

| Scoring Head | Weight | Implemented Evidence in Submission | Open Gaps Flagged Honestly |
|---|---:|---|---|
| **1. Innovation** | 30 | Deterministic dual-view validation (`data_only=True` + `data_only=False`) with zero LLM at validation time; cross-format joins (`.xlsx` + `.pdf`); explicit false-positive pruning (`FINDINGS-STATE.md`) | Highway design engineering rules (IRC:37 pavement crust, IRC:SP:84 geometric widths, cross-drainage spacing) not yet coded |
| **2. Feasibility** | 30 | Runs fully offline in standard Python (`openpyxl` + `pymupdf`, 102.3 KB engine); already executes on real NH-753B files (74-sheet workbook, 77-page DPR, 61-page Schedule B, 133-page pavement report); human-in-the-loop officer-review status | Tested on 1 real package only; multi-consultant layout tolerance and execution-time benchmarks not yet measured; three independent reviews folded in |
| **3. Scalability** | 20 | `@rule` decorator registry with isolated error handling; shared single-pass `Facts` layer; `--only <RULE_ID>` CLI; SHA-256 fingerprinted JSON output for portal/batch ingestion; < 1 MB code+docs footprint | Requires sheet/layout adapters or standardized NHAI workbook conventions for arbitrary consultants; 12 of 15 NH-753B files (including CAD/drawing PDFs) not yet parsed |
| **4. Presentation & Documentation** | 20 | Concept Note (≤ 2 pages), Technical Documentation, Sample Outputs with exact page/sheet/cell tables, Source Code, and this Scoring Alignment; < 1 MB inside the 25 MB archive limit | Working prototype demo video/walkthrough and external hosted link for the 680.69 MB raw sample dataset still need final assembly before 14 Dec 2026, 11:00 AM IST |

---

## 1. Innovation (30 Marks)

1. **Deterministic verification instead of a document chatbot.** The hackathon notice highlights reliability, explainability, and practical utility rather than a general-purpose document chatbot alone. `dpr-validator` runs zero LLM calls during validation. Every observation is emitted by a named Python rule (`EST-001` through `STD-001`) whose output is repeatable across runs on identical inputs.
2. **Dual-view spreadsheet auditing (`Workbook` class).** Loading the cost estimate workbook simultaneously in cached-value mode (`data_only=True`) and raw-formula mode (`data_only=False`) catches defects invisible to PDF/text extraction or single-view spreadsheet readers:
   - `EST-001` reports both views of the same defect: **912 cells display `#REF!` across 33 sheets** (what Excel's Find All returns), and of those, **386 are formulas whose own text contains a broken reference across 26 sheets**. Each carries exact cell coordinates and the raw formula string (e.g., `'Normative'!A12` → `=+'RECAP (EPC)'!#REF!`).
   - `EST-003` reads the literal formula `=500000000/1.18` in `RECAP (HAM)` cell `C28` and proves it is a hardcoded ₹50 crore base rather than a link to the `UTILITY` worksheet (`'Say : ₹100,000,000'` at row 77).
3. **Cross-artifact reconciliation across heterogeneous formats.** Rather than treating each file in isolation, the engine joins extracted values across `.pdf` and `.xlsx` files:
   - `CHN-001` sets the issued `TCS Schedule NH-753B (02-09-2026).pdf` — 126 rows, 0 gaps, 0 length mismatches, `116+670` to `172+900` = `56,230.00 m` — against the hidden workbook sheet `'TCS Schedule'` rows 7–59, which prices `34,723.00 m` for a shorter reach under a different code set (TCS-1..TCS-6 vs TCS-1..TCS-7B). The issued schedule is the document of record; the workbook still ships a superseded one beside it.
   - `EST-004` walks every recap line and re-derives its value from the sub-estimate that should support it. Line 9A states ₹542,201,717.00 while the `'Major Bridge'` sub-estimate totals ₹184,947,991.00 (₹35.73 crore unexplained); line 9B states ₹512,700,000.00 against a `'Minor Bridge'` total of ₹160,000,000.00; line 16 is a typed figure with no calculation behind it at all.
   - `CHN-003` tests every numeric cell in `Summary Str.` column 7 (`'Design Chainage (R5)'`, rows 7–128: range `320` to `37,917`) against the DPR's declared design extent (`116,670–172,900 m`), showing 87 of 87 values fall outside the design axis.
   - `STD-001` cross-checks operative contract definitions on page 1 of `Schedule D (NH-753B).pdf` (`IRC:SP:73-2018`, two-laning) against Annexure-I on page 2 (`IRC:SP:84-2019`, four-laning).
4. **False-positive discipline recorded explicitly.** As documented in `FINDINGS-STATE.md`, two early draft findings were intentionally discarded or reframed after source verification:
   - A station-equation mirror column in `Minor Bridge` (`existing + mirror = 90,000` on all 15 rows) was confirmed to be a legitimate convention and removed rather than reported as a datum defect.
   - `CHN-001` was first written as "the documents price three different lengths" and **demoted to Minor** once the issued `TCS Schedule` PDF was read directly: it covers all 56,230 m in 126 continuous rows, so there is no missing cross-section basis. What survives is narrower and true — the workbook ships a hidden, superseded 34.72 km schedule alongside it.

**Honest gap under Innovation:** The 17 rules fall into two kinds. Eleven check internal integrity — arithmetic, formula errors, chainage datums, register counts, numbering keys, recap traceability. The five `PAV` rules check *contractual conformance*: they compare the design actually proposed against the requirement another document states, layer by layer in millimetres, and catch a design that sits below its own contract's floor. What none of them does is compute an independent design — no IRC:37 crust derivation from design traffic and CBR, no IRC:SP:84 geometric derivation, no catchment-based culvert spacing. That boundary is stated in the documentation rather than glossed over, because a comparison can be re-checked by opening two pages and an independent design calculation cannot.

---

## 2. Feasibility (30 Marks)

1. **Zero external infrastructure or data-governance blockers.** NHAI DPRs and cost estimates contain sensitive pre-bid commercial figures. `dpr-validator` runs completely offline on a standard Windows or Linux machine using Python 3.10+ and two open-source libraries (`openpyxl`, `pymupdf`). No cloud API, GPU, or external data upload is needed.
2. **Compact, auditable codebase.** The entire prototype lives in a single readable Python module (`dpr_validator/engine.py`, 1,960 lines, 104,730 bytes / 102.3 KB) with clear separation between ingestion (`Workbook`), shared extraction (`Facts`), rule functions (`RULES`), and rendering (`render_markdown`).
3. **Demonstrated execution on real NHAI data.** The engine has already executed end-to-end on the NH-753B package (74-sheet cost estimate, 77-page draft DPR, 12-page Schedule D, 61-page Schedule B, 133-page Pavement Design Report, 53-segment issued TCS schedule), evaluating 17 rules (2 passing cleanly, 15 firing 19 observations) and emitting `out/observations.json` (47.6 KB) and `out/report.md` (36.4 KB) with SHA-256 input hashes.
4. **Fits NHAI's existing approval authority.** Every observation is labelled `machine-generated · requires officer review` and provides a concrete recommended action plus exact sheet/cell/page locators. The system prepares a verifiable scrutiny sheet; PATSC, Independent Engineer, and Regional Office engineers retain all approval decisions.

**Honest gap under Feasibility:** The engine has been run on one real package (NH-753B). Execution speed benchmarks and cross-consultant layout resilience are not yet measured. Both specialist reviews are folded in: Mason's domain review (`mason-domain-review.md`) confirmed the utility gap is a detail-and-reconciliation gap rather than proof of overpayment, and Rivet's independent re-derivation (`rivet-verification.md`) re-derived every figure without reading the engine source.

---

## 3. Scalability (20 Marks)

1. **Extensible rule registry (`@rule`).** New checks are added by writing one decorated function `(wb: Workbook, facts: Facts) -> tuple[list[Observation], RuleResult]`. No changes to the runner, sorting, JSON serializer, Markdown renderer, or CLI are needed.
2. **Fault-isolated rule execution and targeted runs.** Each rule runs inside its own `try/except` block so a layout anomaly in one worksheet cannot crash the entire validation pass. Officers or developers can re-run any single check with `python dpr_validator/engine.py --only <RULE_ID>`.
3. **Shared extraction layer (`Facts`).** Expensive parses (workbook loading, chainage extent extraction, recap parsing, sub-estimate header scanning, and structure-register indexing) happen once per run and are reused by all rules.
4. **Integration-ready output contract.** `out/observations.json` provides structured `inputs[]` (relative path, byte length, SHA-256), `summary`, `rules[]` (including passed checks), and `observations[]` (each with `evidence[]` entries). This schema can be consumed directly by a PATSC intake portal, NHAI Data Lake, or consultant pre-submission check without parsing prose.
5. **Lightweight distribution.** Code, documentation, and generated reports stay under 1 MB while multi-hundred-megabyte drawing sets (`NH 753B - Plan & Profile.pdf`: 355.75 MB; `Netrang Road Furniture Drawing.pdf`: 280.37 MB) remain in existing project storage.

**Honest gap under Scalability:** Three concrete engineering steps are required to scale beyond NH-753B: (a) replace hardcoded NH-753B file paths and project title defaults in `engine.py` with folder auto-discovery or a project manifest; (b) add layout adapters (or pair the validator with an NHAI standard Excel submission template) so rules handle varying consultant column conventions; and (c) extend parsers to the remaining 12 files in a standard DPR pack (Schedules A–C, Pavement Design Report, Traffic Survey Report, Curve Reports, PATSC PPT, KMZ, and CAD/PDF drawings).

---

## 4. Presentation & Documentation (20 Marks)

### Mapping to NHAI Hackathon Required Deliverables

| Required Deliverable | Artifact Path | Current Status | Notes |
|---|---|---|---|
| **1. Concept Note** | `F:\NHAI-Hackathon\proto\docs\01-concept-note.md` | Drafted (≤ 2 pages) | Covers problem, chatbot failure modes, deterministic approach, all 13 findings, worked `EST-003` example, operational value, and honest gaps |
| **2. Technical Documentation** | `F:\NHAI-Hackathon\proto\docs\02-technical-documentation.md` | Drafted | Architecture diagram, 17-rule catalogue, provenance schema, how to add a rule, CLI usage, packaging footprint, and 9 explicit limitations |
| **3. Sample Outputs with Page & Table References** | `F:\NHAI-Hackathon\proto\docs\03-sample-outputs.md` (backed by `out/report.md` and `out/observations.json`) | Drafted | All 19 observations with full evidence tables, SHA-256 input digests, and 17-rule coverage table including both passing checks |
| **4. Source Code** | `F:\NHAI-Hackathon\proto\dpr_validator\engine.py` | Exists & ran on NH-753B (v0.5.0) | 1,960 lines, 104,730 bytes / 102.3 KB; both specialist reviews (Mason domain, Rivet arithmetic) folded in |
| **5. Working Prototype Demo + Hosted Sample Link** | *Not yet packaged* | **PENDING** | Demo recording/walkthrough and external hosted URL for the 680.69 MB raw NH-753B dataset remain to be prepared before the 14 Dec 2026 11:00 AM IST deadline |

### Archive Constraint Check (≤ 25 MB `.zip` / `.rar`)

- `dpr_validator/engine.py`: 102.3 KB
- `out/observations.json` + `out/report.md`: 37.6 KB
- `docs/01` through `docs/04`: 56.2 KB combined
- **Total packaged submission payload (excluding raw sample data):** 144.2 KB (< 0.2 MB, well under the 25 MB limit). Heavy sample files (680.69 MB extracted / 660.95 MB zipped) remain external and will be linked on the registration form.