# Concept Note: Deterministic DPR Validation Engine

> **Numbers regenerated from the engine 2026-12-08, engine v0.5.0.** 17 rules evaluated, 15 fired, 2 passed cleanly, **19 observations** (7 Critical, 11 Major, 1 Minor, 0 Advisory). Three specialist reviews are folded in: DomainReviewer's domain review narrowed four findings that were overstated, ArithmeticReviewer's independent re-derivation refuted one outright and corrected two figures, and CrossDocumentReviewer's cross-document read contributed the five pavement and contract-compliance findings.



**Event:** NHAI Hackathon 8.0 (Solo Entry) · **Prototype:** `dpr-validator` v0.5.0 (`dpr_validator/engine.py`)  
**Sample Evaluated:** Upgradation of Existing 2-Lane to 4-Lane, GJ/MH Border–Sagbara–Dediapada–Netrang, NH-753B (Design Ch. 116+670 to 172+900, 56.230 km, HAM, Gujarat)  
**Verification Status (2026-12-08):** Outputs regenerated from the raw NH-753B source files. Independent highway-domain review (`domain-review.md`) and independent arithmetic re-derivation without access to the engine source (`arithmetic-verification.md`) are both folded in, and every finding they narrowed or refuted has been corrected in the engine and in the numbers below.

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

`dpr-validator` uses **no LLM at validation time**. Built in offline Python (`openpyxl` + `PyMuPDF`, single self-contained module, zero external APIs or data uploads), it runs four deterministic stages:

1. **Dual-view ingestion:** Loads the Excel workbook in both `data_only=False` (live formulas) and `data_only=True` (cached values) modes, reads PDFs by page, and records byte lengths and SHA-256 hashes of all inputs.
2. **Shared fact extraction (`Facts`):** Extracts declared DPR extent, TCS segments, competing length claims, sub-estimate headers, recap lines, and structure registers once per run.
3. **Rule execution (`RULES`):** Evaluates 17 named checks (`EST-*`, `CHN-*`, `STR-*`, `NUM-*`, `STD-*`, `PAV-*`) with isolated error handling.
4. **Provenance-bound reporting:** Emits identical `observations.json` and `report.md` on identical inputs. Every finding binds rule ID, source filename, exact locator, extracted value, reference value, and `status: machine-generated · requires officer review`.

## 4. Evidence on NH-753B: 17 Rules Checked, 19 Observations

Against six NH-753B files (`NH 753B Draft DPR (Main Report)-R1.pdf`, `Cost Estimate - Road works (R4) (15.09.2026).xlsx`, `Schedule B (NH-753B).pdf`, `Schedule D (NH-753B).pdf`, `TCS Schedule NH-753B (02-09-2026).pdf`, `NH 753B - Pavement Design Report.pdf`), **two rules passed cleanly** (`CHN-002`: the workbook TCS sheet's 53 segments are continuous with 0 gaps and 0 length mismatches; `EST-002`: every recap line traces to a figure present in the workbook) and **15 rules fired 19 observations** (7 Critical, 11 Major, 1 Minor). Note that `EST-002` passing is not a contradiction of `EST-004`: the recap's figures all exist somewhere in the workbook, but two of them live in a consolidated register that prices entirely different structures from the sheet carrying the sub-estimate's name.

| Rule | Sev. | Finding on NH-753B | Source locator |
|---|---|---|---|
| `EST-001` | Crit | 912 cells display `#REF!` across 33 sheets; 386 formulas carry a broken reference | `Normative` A12, C14, C16, C20, H20 + 32 sheets |
| `EST-004` | Crit | Recap 9A (₹54.22 cr) traces to a register pricing **different** major bridges than the sheet named as their sub-estimate (₹18.49 cr) | `RECAP (HAM)` C11 → `Bridge` K39 vs `Major Bridge` total |
| `EST-004` | Crit | Same for 9B (₹51.27 cr vs ₹16.00 cr); the named sub-estimate's structures never appear in the recap at all | `RECAP (HAM)` C12 → `Bridge` K31 vs `Minor Bridge` Y25 |
| `NUM-001` | Crit | 9 sub-estimate numbers reused across packages; recap uses unlinked `9A`/`9B` | 48 declaring sheets in the Cost Estimate |
| `STR-001` | Crit | Minor bridges stated as 11 / 15 / 26; DPR Table 6-8 says 30 (26 needing construction) | `Summary Str.` r.135; `Minor Bridge`; `Bridge`; DPR p.32 Table 6-8 |
| `STR-001` | Crit | Major bridges stated as 2 / 5; DPR Table 6-8 says 6 (1 retained + 5 new) | `Summary Str.` r.136; `Major Bridge`; `Bridge`; DPR p.32 Table 6-8 |
| `CHN-003` | Majo | 87/87 values in `Design Chainage (R5)` sit on an undefined datum outside the extent | `Summary Str.` col 7, r.7–128 |
| `EST-003` | Majo | Utility provision in recap does not reconcile to its detail sheet — ₹32.37 crore unexplained | `RECAP (HAM)` C28 vs `UTILITY` r.77; DPR p.51 Table 10-1 |
| `EST-004` | Majo | Recap line 16 is a typed figure with no calculation behind it | `RECAP (HAM)` line 16 literal |
| `STD-001` | Majo | Schedule D defines 'the Manual' as `IRC:SP:73-2018` (two-laning) while its annexure mandates `IRC:SP:84-2019` | `Schedule D` p.1 Cl. 2(a) vs p.2 Annexure-I §1 |
| `STD-002` | Majo | TCS schedule describes 4-lane→6-lane widening on a 2-lane→4-lane project | xlsx `TCS Schedule` r.7–59; DPR p.11 Table 2-2 |
| `STR-002` | Majo | 1 of 5 major bridges has deck area and blank Amount, with contradictory status cells | `Major Bridge` r.5–9 and total row |
| `CHN-001` | Mino | Issued TCS PDF covers 56.23 km; a hidden workbook sheet covers 34.72 km under another code set | TCS Schedule PDF p.1–5; xlsx `TCS Schedule` r.7–59 |
| `PAV-001` | Crit | Main-carriageway BC designed **40 mm** against Schedule B's "in no case less than" **50 mm** | `Schedule B` p.25 cl.5.3.1 vs Pavement Report p.88 Table 9-1 |
| `PAV-001` | Majo | Rigid-section GSB designed **200 mm** against a contractual **300 mm** | `Schedule B` p.25 vs Pavement Report p.88 Table 9-2 |
| `PAV-002` | Majo | Service-road pavement designed flexible where Schedule B says it "shall be rigid" | `Schedule B` p.25 cl.5.2.3 vs Pavement Report p.89 Table 9-3 |
| `PAV-003` | Majo | Investigation stated at Ch. 180+000–265+500, outside the 116+670–172+900 project | Pavement Report p.23 §6.1 vs DPR p.9 |
| `PAV-004` | Majo | Reinforcement drawing carries a title block for **Pipli–Bhavnagar**, PIU Bhavnagar | Pavement Report p.131 title block |
| `PAV-005` | Majo | Adopted PQC thickness stated as **300 mm** and **230 mm** in the same report | Pavement Report p.51 vs p.80 |

### Worked Example (`EST-003`): a provision the detail never builds up to

In `Cost Estimate - Road works (R4) (15.09.2026).xlsx` and the DPR itself:

- **Recap (`RECAP (HAM)` cell `C28`):** the literal formula `=500000000/1.18`, evaluating to ₹423,728,813.56 (₹42.37 crore ex-GST). It is not linked to any detail tab.
- **DPR summary (page 51, Table 10-1):** the same figure, ₹42,37,28,814, so the recap is stating what the DPR intends, not a stray number.
- **Detail sheet (`UTILITY` row 77):** the worksheet that is supposed to itemise this concludes at `'Say : ₹100,000,000'` (₹10.00 crore) — and it prices only the electrical utility category. Public health, communication, oil and gas, and advertising all read zero.

**What the engine reports, and what it deliberately does not.** Gap ₹32.37 crore, 4.24×, on a like-for-like pre-tax basis. The engine states this as *"the detail does not reconcile to the provision; the basis for the balance is required"* — not as proof the provision is excessive. The DPR lists 11 EHT lines and dozens of LT/HT crossings across pages 47–50, so ₹42.37 crore may well be the correct provision for the full scope; what is missing is any worksheet that builds it up. That distinction was caught by the independent domain review and is now the finding's wording, because overstating it would be the same sin the tool exists to catch.

## 5. Operational Value for NHAI & Honest Scope Limits

As a pre-PATSC intake check, `dpr-validator` lets NHAI return broken workbooks (`EST-001`) and conflicting registers (`STR-001`, `NUM-001`) before engineering review begins, gives officers a citable scrutiny list, and logs passing checks (`EST-002`, `CHN-002`) for transparent coverage.

**Limits stated plainly:** v0.5.0 parses 6 of 15 NH-753B files; Schedule A, Schedule C, the Traffic Survey Report, the Curve Reports workbook, the PATSC presentation, the alignment KMZ, the TCS drawings and the two large drawing PDFs (355 MB and 280 MB) are not parsed, which is why there is no traffic-versus-design or geometric check yet. The `PAV` rules compare a design against a stated requirement; they do not compute an independent design, so no IRC:37 crust derivation or IRC:SP:84 width derivation is claimed. Multi-project layout testing and runtime benchmarks are not yet measured — 17 rules validated on one package is evidence the method works, not that it generalises. All code, docs, and outputs stay well inside the 25 MB submission zip while the 680.69 MB sample dataset stays linked externally.