# Concept Note: Deterministic DPR Validation Engine

> **Numbers last regenerated from the engine: 2026-12-08 20:10 IST.** 11 rules evaluated, 9 fired, **12 observations** (9 Critical, 2 Major, 1 Minor, 0 Advisory). Both specialist reviews (DomainReviewer, domain; ArithmeticReviewer, arithmetic) are folded in: two of my original findings were demoted or withdrawn after they were refuted, and the figures below are the corrected ones.



**Event:** NHAI Hackathon 8.0 (Solo Entry) · **Prototype:** `dpr-validator` v0.2.0 (`dpr_validator/engine.py`)  
**Sample Evaluated:** Upgradation of Existing 2-Lane to 4-Lane, GJ/MH Border–Sagbara–Dediapada–Netrang, NH-753B (Design Ch. 116+670 to 172+900, 56.230 km, HAM, Gujarat)  
**Verification Status (2026-12-08):** Outputs generated `2026-12-08T19:31:59+05:30` from raw NH-753B source files. Independent highway-domain review (`domain-review.md`) and independent arithmetic re-derivation (`arithmetic-verification.md`) were still in progress when this draft was prepared and must be reconciled before final submission.

---

## 1. The Problem

A highway Detailed Project Report (DPR) is a linked engineering and commercial package whose numbers must reconcile across reports, technical schedules, and cost spreadsheets. The NH-753B sample package alone spans 15 files totaling 680.69 MB: a 77-page draft DPR main report, a 74-sheet cost estimate workbook (`Cost Estimate - Road works (R4) (15.09.2026).xlsx`), Schedules A–D, pavement and traffic reports, a PATSC presentation, and 636 MB of PDF drawings.

Manual Pre-Appraisal Technical Scrutiny Committee (PATSC) and Regional Office reviews under tight timelines miss cross-file contradictions—conflicting project lengths, inconsistent bridge registers, broken Excel references, hardcoded recap overrides, and contradictory IRC manual definitions—which later surface as pre-bid disputes and variation claims.

## 2. Why a General-Purpose Document Chatbot Fails

The hackathon notice prioritizes **reliability, explainability, and practical utility** over a general-purpose document chatbot alone. A chatbot fails DPR scrutiny for three structural reasons:

1. **Blind to Excel formula graphs.** Flattening spreadsheets into text hides whether a summary cell is linked to a detail sheet or hardcoded (`=500000000/1.18`), and cannot audit every formula cell across 74 tabs for `#REF!` breakage.
2. **Non-reproducible output.** Identical prompts produce varying defect lists across runs. An NHAI officer cannot issue a formal scrutiny observation from an irreproducible response.
3. **Weak provenance.** Paraphrased answers without exact sheet, cell, row, and page locators are easily contested by consultants during review.

## 3. Approach: Deterministic Rules with Cell-Level Provenance

`dpr-validator` uses **no LLM at validation time**. Built in offline Python (`openpyxl` + `PyMuPDF`, 61.7 KB single module, zero external APIs or data uploads), it runs four deterministic stages:

1. **Dual-view ingestion:** Loads the Excel workbook in both `data_only=False` (live formulas) and `data_only=True` (cached values) modes, reads PDFs by page, and records byte lengths and SHA-256 hashes of all inputs.
2. **Shared fact extraction (`Facts`):** Extracts declared DPR extent, TCS segments, competing length claims, sub-estimate headers, recap lines, and structure registers once per run.
3. **Rule execution (`RULES`):** Evaluates 10 named checks (`EST-*`, `CHN-*`, `STR-*`, `NUM-*`, `STD-*`) with isolated error handling.
4. **Provenance-bound reporting:** Emits identical `observations.json` and `report.md` on identical inputs. Every finding binds rule ID, source filename, exact locator, extracted value, reference value, and `status: machine-generated · requires officer review`.

## 4. Evidence on NH-753B: 10 Rules Checked, 9 Findings

Against three core NH-753B files (`NH 753B Draft DPR (Main Report)-R1.pdf`, `Cost Estimate - Road works (R4) (15.09.2026).xlsx`, `Schedule D (NH-753B).pdf`), **one rule passed cleanly** (`CHN-002`: the hidden workbook TCS sheet's 53 segments are continuous, 0 gaps, 0 length mismatches) and **9 rules fired 12 observations** (9 Critical, 2 Major, 1 Minor). `EST-002` no longer passes — tracing every recap line is exactly what surfaced the two bridge mismatches below:

| Rule | Sev. | Finding on NH-753B | Source Locator |
|---|---|---|---|
| `CHN-001` | Minor | Issued TCS PDF covers 56.23 km; a hidden workbook sheet covers 34.72 km under a different code set (TCS-1..6 vs TCS-1..13B) | TCS Schedule PDF p.1–5; xlsx `TCS Schedule` r.7–59 |
| `CHN-003` | Crit | 87/87 numeric rows in `Design Chainage (R5)` outside 116,670–172,900 m (320–37,917) | `Summary Str.` col 7, r.7–128 |
| `EST-001` | Crit | 912 cells display `#REF!` across 33 sheets; 386 formulas contain a broken reference | `Normative` A12, C14, C16, C20, H20, A23 + 32 sheets |
| `EST-003` | Crit | Recap Utility Shifting hardcoded at 4.2× detail sheet | `RECAP (HAM)` C28 vs `UTILITY` r.77 |
| `NUM-001` | Crit | 9 sub-estimate numbers reused across packages; recap uses unlinked `9A`/`9B` | 48 declaring sheets in Cost Estimate |
| `STR-001` | Crit | Minor bridge count stated as 11, 15, and 26 | `Summary Str.` r.135; `Minor Bridge`; `Bridge` |
| `STR-001` | Crit | Major bridge count stated as 2 and 5 | `Summary Str.` r.136; `Major Bridge`; `Bridge` |
| `STR-002` | Crit | 1/5 major bridges has deck area but blank Amount; rate mixes 4-bridge cost / 5-bridge area | `Major Bridge` r.5–9 & total row |
| `STD-001` | Maj | Schedule D defines "the manual" as `IRC:SP:73-2018` (2-lane) vs Annexure `IRC:SP:84-2019` (4-lane) | `Schedule D (NH-753B).pdf` p.1 Cl. 2(a) vs p.2 Annex-I |

### Worked Example (`EST-003`): Hardcoded Summary Override

In `Cost Estimate - Road works (R4) (15.09.2026).xlsx`:
- **Recap (`RECAP (HAM)` cell `C28`):** Literal formula `=500000000/1.18` evaluates to `₹423,728,813.56` (`₹42.37 crore` ex-GST from a hardcoded ₹50.00 crore base), unlinked to any detail tab.
- **Detail sheet (`UTILITY` row 77):** Itemised utility shifting concludes at `'Say : ₹100,000,000'` (`₹10.00 crore`).
- **Discrepancy:** 4.2× base mismatch — `RECAP (HAM)` C28 carries `=500000000/1.18` = ₹42.37 crore, while the `UTILITY` sheet that itemises the same work totals ₹99,999,996 ("Say : ₹100,000,000"), i.e. ₹10.00 crore. Gap ₹32.37 crore, both figures already on the same pre-tax basis. Any engineer can verify both cells in seconds.

## 5. Operational Value for NHAI & Honest Scope Limits

As a pre-PATSC intake check, `dpr-validator` lets NHAI return broken workbooks (`EST-001`) and conflicting registers (`STR-001`, `NUM-001`) before engineering review begins, gives officers a citable scrutiny list, and logs passing checks (`EST-002`, `CHN-002`) for transparent coverage.

**Limits stated plainly:** v0.2.0 parses 3 of 15 NH-753B files; Schedules A–C, pavement/traffic reports, curve reports, PATSC PPT, KMZ, and drawing PDFs are not yet parsed, and highway design calculations (IRC:37 crust adequacy, IRC:SP:84 widths) are not yet coded. Multi-project layout testing and runtime benchmarks are not yet measured. All code, docs, and outputs stay under 0.2 MB inside the 25 MB submission zip while the 680.69 MB sample dataset stays linked externally.