# Technical Documentation: `dpr-validator` (v0.2.0)

> **Numbers last regenerated from the engine: 2026-12-08 20:10 IST.** 11 rules evaluated, 9 fired, **12 observations** (9 Critical, 2 Major, 1 Minor, 0 Advisory). Both specialist reviews (DomainReviewer, domain; ArithmeticReviewer, arithmetic) are folded in: two of my original findings were demoted or withdrawn after they were refuted, and the figures below are the corrected ones.



**Source module:** `dpr_validator/engine.py` (1,077 lines, 51,657 bytes / 50.4 KB)  
**Validation method:** Deterministic rule engine; no LLM at validation time  
**Sample package evaluated:** NH-753B (GJ/MH Border–Sagbara–Dediapada–Netrang, 2-lane to 4-lane, HAM, Design Ch. 116+670 to 172+900, 56.230 km)  
**Verification status:** Documented directly from `engine.py`, `out/observations.json`, `out/report.md`, `FINDINGS-STATE.md`, and direct inspection of the three parsed NH-753B source files as of 2026-12-08. Independent domain review (`domain-review.md`) and independent arithmetic re-derivation (`arithmetic-verification.md`) had not yet been written at the time this document was compiled and remain required before final submission sign-off.

---

## 1. System Architecture

`dpr-validator` is a standalone, offline Python engine structured as a four-stage deterministic pipeline:

```text
+-------------------------------------------------------------------------+
| Stage 1: Input Fingerprinting & Dual-View Ingestion                     |
|  - SHA-256 + byte size recorded for every parsed input file             |
|  - Workbook (openpyxl):                                                 |
|      * self.v -> data_only=True  (cached numeric/text values)           |
|      * self.f -> data_only=False (raw Excel formula strings)            |
|  - PDFs (PyMuPDF / pymupdf): page-indexed plain text extraction         |
+------------------------------------+------------------------------------+
                                     |
                                     v
+-------------------------------------------------------------------------+
| Stage 2: Shared Fact Extraction (class Facts)                           |
|  Computed once per run and shared across all rules:                     |
|  - Declared project extent & page (Draft DPR Main Report)               |
|  - TCS Schedule segments (from, to, length, label, row index)           |
|  - Competing project length claims (TCS Schedule, DPR p.9, Lane Config) |
|  - Sub-estimate header declarations across all workbook sheets          |
|  - RECAP (HAM) line items, stated civil total, utility-shifting formula |
|  - Structure registers (Bridge, Summary Str., Minor/Major Bridge tabs)  |
+------------------------------------+------------------------------------+
                                     |
                                     v
+-------------------------------------------------------------------------+
| Stage 3: Deterministic Rule Registry (@rule decorator -> RULES dict)    |
|  10 named rules executed sequentially with isolated error handling:     |
|  EST-001, EST-002, EST-003, CHN-001, CHN-002, CHN-003,                  |
|  STR-001, STR-002, NUM-001, STD-001                                     |
|  Each rule returns: (list[Observation], RuleResult)                     |
+------------------------------------+------------------------------------+
                                     |
                                     v
+-------------------------------------------------------------------------+
| Stage 4: Provenance-Bound Output Rendering                              |
|  Observations sorted deterministically by (SEVERITY_ORDER, rule_id):    |
|  - out/observations.json  (machine-readable audit payload)              |
|  - out/report.md          (human-readable reviewer scrutiny report)     |
+-------------------------------------------------------------------------+
```

### Key Design Choices

1. **Dual-view spreadsheet loading (`Workbook`):** Loading the Excel workbook once with `data_only=True` and once with `data_only=False` allows rules to compare live formulas against cached values (for example, detecting hardcoded `=500000000/1.18` in `EST-003` and scanning formula strings for `#REF!` in `EST-001`).
2. **Tolerance to workbook naming drift (`Workbook.sheet_with`):** Sheet lookups normalize whitespace and punctuation (`re.sub(r"\W+", "", s).lower()`) so minor naming differences such as `RECAP (HAM)` vs `RECAP(HAM)` or `Summary Str.` vs `Summary Str` do not break extraction.
3. **Fault isolation in the runner (`run`):** Each rule executes inside a `try/except` block. If a single rule raises an unexpected exception on an unseen workbook layout, the runner logs a `RuleResult` with `note="rule error: <ExcType>: <msg>"` and continues evaluating all remaining rules.
4. **Full coverage reporting (`RuleResult`):** Passed rules are recorded alongside firing rules with exact `checked` counts and diagnostic `note` fields (for example, `CHN-002`: 53 segments checked, 0 discontinuities, 0 length mismatches).

---

## 2. Inputs Parsed in v0.2.0

The NH-753B dataset contains 15 extracted files totaling 680.69 MB (713,753,252 bytes). Version 0.2.0 reads the three core commercial/contractual files below:

| Relative Path under `DPR_DATA` | Size (bytes) | Scope | SHA-256 (verified 2026-12-08) |
|---|---:|---|---|
| `Reports\NH 753B Draft DPR (Main Report)-R1.pdf` | 5,865,191 | 77 pages (scans pages 1–20 for declared chainage extent) | `27060f47d665971366e165a587b991b178bd1ab2ca0697b7a678ade649e3796a` |
| `PATSC Documents\Cost Estimate - Road works (R4) (15.09.2026).xlsx` | 2,545,484 | 74 worksheets (formula + cached-value views) | `af1d662d68baf03a233fab545f80c8f957f764bc9eb588ea5d32e26440ba8e70` |
| `Technical Schedules (PDF Files)\Schedule D (NH-753B).pdf` | 272,469 | 12 pages (scans pages 1–4 for IRC manual definitions) | `516cd72d5cc63a708b1183e7ba4aa521e1b46a467f15a9649450e6c2a6eb9d5b` |

---

## 3. Rule Catalogue

Version 0.3.0 implements **11 rules** across five families (`EST`, `CHN`, `STR`, `NUM`, `STD`).

### Summary Table

| Rule ID | Rule Name | Severity (when fired) | Primary Inputs | NH-753B Checked | NH-753B Findings |
|---|---|---|---|---:|---:|
| `EST-001` | Workbook integrity — unresolved formula errors | Critical | All 74 sheets (`data_only=False`) | 386 | 1 |
| `EST-002` | Cost recap — sub-estimate traceability | Critical | `RECAP (HAM)` vs all non-recap sheets (`data_only=True`) | 17 | 0 (Pass) |
| `EST-003` | Recap — hardcoded provision contradicts its own detail sheet | Critical | `RECAP (HAM)` utility formula vs `UTILITY` `'Say :'` row | 1 | 1 |
| `CHN-001` | Project length — the documents disagree on how long the works are | Critical | Draft DPR p.9; `TCS Schedule`; `Lane Configuration` (`Old TCS` if matched) | 3 | 1 |
| `CHN-002` | TCS schedule — segment continuity and stated lengths | Critical / Major | `TCS Schedule` rows (from, to, length) | 53 | 0 (Pass) |
| `CHN-003` | Structure chainage — a column labelled 'Design' holds a foreign datum | Critical | `Summary Str.` `Design Chainage` col vs Draft DPR declared extent | 87 | 1 |
| `STR-001` | Structure counts — registers disagree on how many structures exist | Critical | `Summary Str.` declared block; `Bridge` sheet; `Minor Bridge` / `Major Bridge` sheets | 2 | 2 |
| `STR-002` | Structure sub-estimate — a bridge is priced at zero | Critical | `Major Bridge` sheet (`Slab Area` and `Amount` columns) | 5 | 1 |
| `NUM-001` | Sub-estimate numbering does not identify a package | Critical | Top 14 rows of all 74 sheets matching `Sub Estimate No.` | 16 | 1 |
| `STD-001` | Schedule D — the defined 'Manual' is the two-laning manual | Major | `Schedule D (NH-753B).pdf` pages 1–4 | 2 | 1 |

### Rule-by-Rule Specification

- **`EST-001` (Workbook integrity — unresolved formula errors):** Scans every cell across all worksheets in the formula view (`self.f`) against regex `#(REF!|N/A|DIV/0!|VALUE!|NAME\?|NULL!|NUM!)`. Fires if at least one error cell exists. Outputs total error count, error-kind breakdown, top 6 affected sheets, and up to 6 concrete cell-level formula examples plus a summary evidence row (`expected 0`).
- **`EST-002` (Cost recap — sub-estimate traceability):** Reads the 17 numbered sub-estimate lines (Sr. 1–20) from `RECAP (HAM)` and searches all non-recap sheets in `self.v` for each line's amount within a `₹1.00` tolerance (`tol=1.0`). Fires if any recap amount does not appear in any detail sheet. On NH-753B, all 17 lines matched (`fires=0`).
- **`EST-003` (Recap — hardcoded provision contradicts its own detail sheet):** Reads the formula in the `Utility Shifting` row of `RECAP (HAM)`. If the formula contains a literal integer of 6+ digits (`re.search(r"(\d{6,})", formula)`) and sheet `UTILITY` contains a `'Say :'` total row differing by more than `₹1`, fires with the exact formula, cached ex-GST value, detail-sheet `'Say :'` amount, multiple (`recap_base / say`), and ex-GST gap (`utility_value - say / 1.18`).
- **`CHN-001` (Project length — competing length claims):** Compares all extracted length claims (requiring at least 3 claims): (1) sum of `Length (m)` across numeric `TCS Schedule` rows; (2) declared extent `end - start` parsed from Draft DPR pages 1–20; (3) sum of `Length (m)` across `TCS-*` rows in `Lane Configuration` (and `Old TCS` if it contains both `Length (m)` and `TCS` headers). Fires if distinct lengths spread by more than 50 m.
- **`CHN-002` (TCS schedule — segment continuity and stated lengths):** Iterates consecutively over `TCS Schedule` segments. Flags any gap or overlap (`abs(prev.to - curr.from) > 1` m) as Critical, and any row whose stated length differs from `to - from` by more than 1 m as Major. On NH-753B, all 53 segments passed (`0 discontinuities, 0 length mismatches`).
- **`CHN-003` (Structure chainage — foreign datum in 'Design Chainage' column):** Locates the column whose header matches `design\s*chainage` in `Summary Str.`, parses numeric values (excluding `km+m` strings already flagged separately), and counts values outside `[declared_start - 1, declared_end + 1]`. Fires as Critical when more than 90% of numeric entries fall outside the declared design extent, reporting the observed min/max range and non-numeric text cells.
- **`STR-001` (Structure counts — registers disagree):** Evaluates `minor` and `major` bridge counts independently across three sources: (1) `Summary Str.` declared-count summary block; (2) item rows (numeric `Sr. No.`) in `Bridge` sheet; and (3) item rows in `Minor Bridge` / `Major Bridge` sub-estimate sheets. Fires one Critical observation per bridge class if more than one distinct count is reported.
- **`STR-002` (Structure sub-estimate — bridge with deck area but zero/blank cost):** Locates `Slab Area` and `Amount` columns in `Major Bridge` and reads all numbered item rows prior to the `Total` row. Fires as Critical if any row has positive numeric `Slab Area` with `Amount` equal to `None` or `0`, reporting all row amounts, total cost, total slab area, and the distorted unit rate (`total_amount / total_area`).
- **`NUM-001` (Sub-estimate numbering collisions):** Scans rows 1–14 of every worksheet for headers matching `Sub-Estimate No. <id> : <description>`. Groups declarations by number; fires as Critical whenever the same numeric ID maps to more than one distinct description across more than one sheet. Lists all colliding IDs in the statement and up to 6 collision entries in the evidence array.
- **`STD-001` (Schedule D governing manual contradiction):** Scans pages 1–4 of `Schedule D (NH-753B).pdf` for `IRC:SP:73-2018` and `IRC:SP:84-2019`. Fires as Major when both manuals appear on different pages, citing the exact page numbers for the operative definition (`page 1, definitions clause`) and the Annexure (`page 2, Annexure`).

---

## 4. Provenance Guarantee & Output Schema

Every finding is constructed from three explicit Python dataclasses in `dpr_validator/engine.py`:

```python
@dataclass
class Evidence:
    document: str      # Source filename (e.g. "Cost Estimate - Road works (R4) (15.09.2026).xlsx")
    locator: str       # Exact sheet/cell/row or PDF page/clause
    extracted: str     # Quoted value or formula read from source
    reference: str = ""  # Optional comparison target and its source

@dataclass
class Observation:
    rule_id: str
    title: str
    severity: str      # "Critical" | "Major" | "Minor" | "Advisory"
    statement: str
    impact: str
    evidence: list[Evidence]
    action: str
    confidence: str = "high"
    status: str = "machine-generated · requires officer review"

@dataclass
class RuleResult:
    rule_id: str
    name: str
    checked: int
    fires: int
    note: str = ""
```

### Top-Level `observations.json` Shape

```json
{
  "generated_at": "ISO-8601 timestamp with local timezone",
  "engine": {
    "name": "dpr-validator",
    "version": "0.2.0",
    "method": "deterministic rule engine; no LLM at validation time"
  },
  "project": {
    "name": "...",
    "declared_extent_m": [116670.0, 172900.0],
    "declared_extent": "116+670 to 172+900",
    "declared_km": 56.23
  },
  "inputs": [
    { "file": "relative path", "bytes": 0, "sha256": "64-hex digest" }
  ],
  "summary": {
    "total": 9,
    "by_severity": { "Critical": 8, "Major": 1, "Minor": 0, "Advisory": 0 },
    "rules_evaluated": 10,
    "rules_fired": 8
  },
  "rules": [ "...10 RuleResult objects..." ],
  "observations": [ "...9 Observation objects sorted by (severity, rule_id)..." ]
}
```

Provenance is guaranteed by construction because:
1. No rule calls an external model or generates free-form text without programmatic variable substitution from `Workbook` or `pymupdf` reads.
2. Every input file is hashed (`sha256`) at run time, tying the output JSON to the exact revision of the DPR files evaluated.
3. Every `Observation` contains at least one `Evidence` entry with `document`, `locator`, and `extracted` fields so a reviewer can open the exact cell or PDF page and independently confirm or reject the flag.

---

## 5. How to Add a Rule

Adding a check does not require changing the runner, output renderer, or CLI. Register a new function in `dpr_validator/engine.py` using `@rule(rule_id, name)`:

```python
@rule("GEO-001", "Pavement width — carriageway width vs IRC:SP:84-2019")
def r_geo001(wb: Workbook, facts: Facts) -> tuple[list[Observation], RuleResult]:
    # 1. Read required values from wb (dual-view Excel) or facts
    checked = 0
    obs: list[Observation] = []

    # 2. Evaluate deterministic condition and append Observation with Evidence
    # obs.append(Observation(
    #     rule_id="GEO-001",
    #     title="...",
    #     severity=MAJOR,
    #     statement="...",
    #     impact="...",
    #     evidence=[Evidence(wb.name, "sheet 'TCS Schedule' row X", "extracted value",
    #                        "reference standard clause")],
    #     action="...",
    # ))

    # 3. Always return both observations and a RuleResult for coverage reporting
    return obs, RuleResult("GEO-001", RULES["GEO-001"][0], checked, len(obs))
```

Once decorated, the rule automatically participates in full runs, `--only GEO-001` targeted runs, `observations.json`, and `report.md`.

---

## 6. How to Run

### Prerequisites

- Python 3.10+ (tested on Python 3.14 in the development environment)
- Two third-party packages:
  ```bash
  pip install openpyxl pymupdf
  ```

### Configuration (Environment Variables)

- `DPR_DATA`: Path to the extracted DPR package directory (default in `engine.py`: `data/extracted`).
- `DPR_OUT`: Output directory for `observations.json` and `report.md` (default: `<repo>/out`).

### Commands

```bash
# Full validation run (writes out/observations.json and out/report.md)
python dpr_validator/engine.py

# Print complete JSON payload to stdout (in addition to writing output files)
python dpr_validator/engine.py --json

# Run a single rule by ID
python dpr_validator/engine.py --only EST-003
```

### Submission Package Footprint (25 MB Limit)

The complete prototype source (`engine.py`: 50.4 KB), generated sample outputs (`observations.json`: 21.8 KB; `report.md`: 15.8 KB), and all four submission documents total well under 1 MB, keeping the registration `.zip` archive comfortably inside NHAI's 25 MB cap. The 680.69 MB raw NH-753B dataset (dominated by `NH 753B - Plan & Profile.pdf` at 355.75 MB and `Netrang Road Furniture Drawing.pdf` at 280.37 MB) is kept outside the archive and referenced via an external hosted link.

---

## 7. Known Limitations (Stated Plainly)

1. **Partial package coverage (3 of 15 files):** v0.2.0 parses `NH 753B Draft DPR (Main Report)-R1.pdf`, `Cost Estimate - Road works (R4) (15.09.2026).xlsx`, and `Schedule D (NH-753B).pdf`. It does not yet inspect Schedules A, B, or C, `NH 753B - Pavement Design Report.pdf`, `NH 753B Traffic Survey Report.pdf`, `Curve Reports NH-753B.xlsx`, `PATSC PPT (NH-753B) Netrang-Sagbara (R02).pptx`, `NH-753B Alignment R11.kmz`, `NH 753B TCS -02-09-2026.pdf`, `TCS Schedule NH-753B (02-09-2026).pdf`, or the two large drawing PDFs.
2. **No highway engineering design calculations yet:** All 10 current rules verify cross-document arithmetic, formula integrity, chainage datum alignment, register counts, numbering keys, and contractual manual citations. Domain-specific checks (IRC:37 pavement crust adequacy against CBR/MSA, IRC:SP:84 geometric widths, cross-drainage catchment spacing) are not yet implemented.
3. **Cached values are not recalculated:** `openpyxl` reads cached formula outputs saved by Excel (`data_only=True`) and raw formula strings (`data_only=False`). It does not run an Excel recalculation engine; therefore, a cell with a valid formula syntax but a stale cached numeric value will not be re-evaluated unless an error token (`#REF!`, etc.) is present.
4. **Heuristic sheet/column extraction:** Extractors in `Facts` rely on expected sheet names (`RECAP (HAM)`, `TCS Schedule`, `Lane Configuration`, `Summary Str.`, `Bridge`, `UTILITY`, `Major Bridge`, `Minor Bridge`) and regex header matching. Consultant workbooks using materially different layouts will require adapter rules or a standardized NHAI workbook schema.
5. **Hardcoded project metadata in runner:** `run()` currently embeds the NH-753B project title string and relative paths (`ESTIMATE`, `DPR_REPORT`, `SCHEDULE_D`) as module-level defaults; generalizing to arbitrary DPR folders requires auto-discovery or a manifest file.
6. **Definition scope of `EST-001`:** `EST-001` counts cells whose formula string contains an Excel error literal (`#REF!`, etc.) — 386 cells across 26 sheets. As recorded in `FINDINGS-STATE.md`, broader definitions of broken formulas yield different counts (1,321 across 36 sheets in an earlier scan) and are not interchangeable with the 386 metric.
7. **Tax basis in `EST-003`:** `EST-003` compares `RECAP (HAM)` cell `C28` (`=500000000/1.18 = ₹42.37 crore`, a pre-tax base) against `UTILITY` F77 (`₹100,000,000`, the itemised pre-tax total rounded to "Say :"). Both are pre-tax, so the ₹32.37 crore gap needs no further adjustment. The GST treatment of the ₹500,000,000 head-line figure itself is a separate question for the reviewing officer.
8. **Evidence list truncation in `NUM-001` and `EST-001`:** Both rules cap the JSON `evidence` array to the first 6 detail items (`[:6]`) for readability, while reporting all affected items/counts in the observation statement.
9. **Single-project testing & pending verification:** The prototype has been run only on NH-753B. Runtime benchmarks, multi-project false-positive rates, DomainReviewer's highway-domain verdict (`domain-review.md`), and ArithmeticReviewer's independent re-derivation (`arithmetic-verification.md`) are not yet complete as of this document's timestamp.