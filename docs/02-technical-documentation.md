# Technical Documentation: `dpr-validator` (v0.5.0)

> **Numbers regenerated from the engine 2026-12-08, engine v0.5.0.** 17 rules evaluated, 15 fired, 2 passed cleanly, **19 observations** (7 Critical, 11 Major, 1 Minor, 0 Advisory). Three specialist reviews are folded in: DomainReviewer's domain review narrowed four findings that were overstated, ArithmeticReviewer's independent re-derivation refuted one outright and corrected two figures, and CrossDocumentReviewer's cross-document read contributed the five pavement and contract-compliance findings.



**Source module:** `dpr_validator/engine.py` (1,960 lines, 104,730 bytes / 102.3 KB)  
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

## 2. Inputs Parsed in v0.5.0

The NH-753B dataset contains 15 extracted files totaling 680.69 MB (713,753,252 bytes). Version 0.5.0 reads six files: the estimate workbook, the draft DPR, and the four documents the crust design and scope actually rest on (Schedule B, Schedule D, the issued TCS schedule, and the Pavement Design Report).

| Relative Path under `DPR_DATA` | Size (bytes) | Scope | SHA-256 (verified 2026-12-08) |
|---|---:|---|---|
| `Reports\NH 753B Draft DPR (Main Report)-R1.pdf` | 5,865,191 | 77 pages (scans pages 1–20 for declared chainage extent) | `27060f47d665971366e165a587b991b178bd1ab2ca0697b7a678ade649e3796a` |
| `PATSC Documents\Cost Estimate - Road works (R4) (15.09.2026).xlsx` | 2,545,484 | 74 worksheets (formula + cached-value views) | `af1d662d68baf03a233fab545f80c8f957f764bc9eb588ea5d32e26440ba8e70` |
| `Technical Schedules (PDF Files)\Schedule D (NH-753B).pdf` | 272,469 | 12 pages (scans pages 1–4 for IRC manual definitions) | `516cd72d5cc63a708b1183e7ba4aa521e1b46a467f15a9649450e6c2a6eb9d5b` |
| `Technical Schedules (PDF Files)\Schedule B (NH-753B).pdf` | 1,564,801 | 61 pages (cl.5.2.3 / 5.3.1 contractual crust minimums, p.25) | `9b9ebfcc3cfddf917316f2dcae3c1122d53581c2b7ccd16fbebca32c37d2923e` |
| `Typical Cross Sections\TCS Schedule NH-753B (02-09-2026).pdf` | 160,548 | 5 pages, 53 priced segments (issued schedule of record) | `61e66bb18f806779f4187b7c141c7b84c7fffe92d6f0e62943a5efe1ee1ee607` |
| `Reports\NH 753B - Pavement Design Report.pdf` | 6,962,486 | 133 pages (Tables 9-1..9-4, §6.1 trial pits, drawing title blocks) | `96aa362d8cf880e7e2d83389fade26f37666c67cf5b3b18b210be966d269709b` |

---|---:|---|---|
| `Reports\NH 753B Draft DPR (Main Report)-R1.pdf` | 5,865,191 | 77 pages (scans pages 1–20 for declared chainage extent) | `27060f47d665971366e165a587b991b178bd1ab2ca0697b7a678ade649e3796a` |
| `PATSC Documents\Cost Estimate - Road works (R4) (15.09.2026).xlsx` | 2,545,484 | 74 worksheets (formula + cached-value views) | `af1d662d68baf03a233fab545f80c8f957f764bc9eb588ea5d32e26440ba8e70` |
| `Technical Schedules (PDF Files)\Schedule D (NH-753B).pdf` | 272,469 | 12 pages (scans pages 1–4 for IRC manual definitions) | `516cd72d5cc63a708b1183e7ba4aa521e1b46a467f15a9649450e6c2a6eb9d5b` |

---

## 3. Rule Catalogue

Version 0.5.0 implements **17 rules** across six families (`EST`, `CHN`, `STR`, `NUM`, `STD`, `PAV`).

### Summary Table

| Rule ID | Rule Name | Severity (when fired) | Primary Inputs | NH-753B Checked | NH-753B Findings |
|---|---|---|---|---:|---:|
| `EST-001` | Workbook integrity — cells that display an Excel error | Critical | All 74 sheets (`data_only=False`) | 386 | 1 |
| `EST-002` | Cost recap — sub-estimate traceability | Critical | `RECAP (HAM)` vs all non-recap sheets | 17 | 0 (Pass) |
| `EST-003` | Recap provision does not reconcile to the sheet that should support it | Major | `RECAP (HAM)` utility row vs `UTILITY` sheet | 1 | 1 |
| `EST-004` | Recap lines with no supporting build-up, and orphaned sub-estimates | Critical / Major | `RECAP (HAM)` literals and bridge lines vs `Bridge` / sub-estimate sheets | 19 | 3 |
| `CHN-001` | A superseded working schedule ships alongside the issued TCS schedule | Minor | Issued TCS PDF vs workbook `TCS Schedule` | 4 | 1 |
| `CHN-002` | TCS schedule — segment continuity and stated lengths | None | `TCS Schedule` rows (from, to, length) | 53 | 0 (Pass) |
| `CHN-003` | Structure chainage — a 'Design' column on an undefined datum | Major | `Summary Str.` `Design Chainage` column vs declared extent | 87 | 1 |
| `STR-001` | Structure counts — registers contradict the DPR's own structure table | Critical | `Summary Str.`, `Bridge`, sub-estimate sheets, DPR Table 6-8 | 2 | 2 |
| `STR-002` | Structure sub-estimate — deck area with no priced amount | Major | `Major Bridge` sheet (Slab Area, Amount, status cells) | 5 | 1 |
| `NUM-001` | Sub-estimate numbering does not identify a package | Critical | Top 14 rows of all 74 sheets matching `Sub Estimate No.` | 16 | 1 |
| `STD-001` | Schedule D — the defined 'Manual' is the two-laning manual | Major | `Schedule D` pages 1–4 | 2 | 1 |
| `STD-002` | TCS schedule text describes a lane configuration the project does not build | Major | `TCS Schedule` descriptions vs DPR Table 2-2 | 53 | 1 |
| `PAV-001` | Design crust is thinner than the contract's stated minimum | Critical / Major | Schedule B cl.5.3.1 vs Pavement Report Tables 9-1/9-2 | 6 | 2 |
| `PAV-002` | Service road is designed flexible where the contract mandates rigid | Major | Schedule B cl.5.2.3 vs Pavement Report Table 9-3 | 1 | 1 |
| `PAV-003` | Trial pits are reported outside the project's own extent | Major | Pavement Report §6.1 vs DPR declared extent and Table 6-1 | 1 | 1 |
| `PAV-004` | Drawing title block belongs to a different project | Major | Pavement Report drawing title blocks vs DPR declared extent | 1 | 1 |
| `PAV-005` | One layer thickness is stated two ways inside the same report | Major | Pavement Report text, whole-document scan | 2 | 1 |

### Rule-by-Rule Specification

- **`EST-001` (Workbook integrity — unresolved formula errors):** Scans every cell across all worksheets in the formula view (`self.f`) against regex `#(REF!|N/A|DIV/0!|VALUE!|NAME\?|NULL!|NUM!)`. Fires if at least one error cell exists. Outputs total error count, error-kind breakdown, top 6 affected sheets, and up to 6 concrete cell-level formula examples plus a summary evidence row (`expected 0`).
- **`EST-002` (Cost recap — sub-estimate traceability):** Reads the 17 numbered sub-estimate lines (Sr. 1–20) from `RECAP (HAM)` and searches all non-recap sheets in `self.v` for each line's amount within a `₹1.00` tolerance (`tol=1.0`). Fires if any recap amount does not appear in any detail sheet. On NH-753B, all 17 lines matched (`fires=0`).
- **`EST-003` (Recap provision does not reconcile to its supporting sheet):** Reads the formula in the `Utility Shifting` row of `RECAP (HAM)`. Where it contains a literal integer of 6+ digits, the engine compares that **pre-tax base** against the `UTILITY` sheet's `'Say :'` total on the same pre-tax basis and reports the gap and multiple. It also enumerates the utility categories the worksheet itemises and counts how many carry a non-zero amount, so the statement says which categories are priced and which are zero. The finding is worded as *detail does not reconcile; basis required* — deliberately not as proof of over-provision, because the DPR itself (page 51, Table 10-1) states the same ₹42.37 crore and lists utilities across pages 47–50 that the worksheet does not price. Severity Major, not Critical, for that reason.
- **`EST-004` (Recap lines with no build-up, and sub-estimates the recap never reads):** Two checks. (a) Any `RECAP (HAM)` line whose cell is a literal rather than a formula is reported as Major — a lump sum with no calculation behind it. (b) For recap lines 9A and 9B, the engine reads the total of the sheet *named* as the sub-estimate (`Major Bridge`, `Minor Bridge`). Where it differs from the recap amount, it first confirms the recap figure does trace elsewhere in the workbook, then compares chainages: the sheet behind the recap and the sheet carrying the sub-estimate's name price entirely different structures, and the named sheet's chainages fall outside the declared extent. The finding is therefore stated as *the named sub-estimate is orphaned*, not *the recap figure is unsupported* — an earlier draft of this rule made the stronger claim and was wrong.
- **`CHN-001` (Project length — competing length claims):** Compares all extracted length claims (requiring at least 3 claims): (1) sum of `Length (m)` across numeric `TCS Schedule` rows; (2) declared extent `end - start` parsed from Draft DPR pages 1–20; (3) sum of `Length (m)` across `TCS-*` rows in `Lane Configuration` (and `Old TCS` if it contains both `Length (m)` and `TCS` headers). Fires if distinct lengths spread by more than 50 m.
- **`CHN-002` (TCS schedule — segment continuity and stated lengths):** Iterates consecutively over `TCS Schedule` segments. Flags any gap or overlap (`abs(prev.to - curr.from) > 1` m) as Critical, and any row whose stated length differs from `to - from` by more than 1 m as Major. On NH-753B, all 53 segments passed (`0 discontinuities, 0 length mismatches`).
- **`CHN-003` (Structure chainage on an undefined datum):** Locates the column in `Summary Str.` whose header matches `design\s*chainage` and counts numeric values outside `[declared_start - 1, declared_end + 1]`. It fires as **Major** when more than 90% fall outside, and the statement is careful about what that proves: the header names a route reference (`R5`) that no document in the pack defines, so the values are either design chainages on a secondary alignment or existing-road chainages mislabelled. Both readings are reported as open questions, because the engine cannot distinguish them from the workbook alone. An earlier draft called this Critical and asserted the column was wrong.
- **`STR-001` (Structure counts against the DPR's own structure table):** For minor and major bridges, gathers the count from three registers — the `Summary Str.` declared block, the `Bridge` sheet, and the named sub-estimate sheet — and compares each against the DPR's own Table 6-8, which the engine parses from the main report (page 32). Table 6-8 gives a **total** and a per-disposition breakdown (retained / widening / reconstruction / new), so the rule checks each register against both the total and the count requiring construction. A register that matches the construction count is accepted as consistent, since a retained structure legitimately carries no construction cost. Only a register matching neither figure is reported. This distinction came from the domain review and removed a false positive on the `Bridge` sheet's 26 minor bridges.
- **`STR-002` (Deck area with no priced amount):** Reads `Slab Area` and `Amount` in `Major Bridge` for all numbered rows before the `Total` row. Where a row has a positive slab area and a blank or zero amount, the engine also reads every status-style cell in that row (retained / new construction / reconstruction / widening) and reports any row that carries contradictory statuses. It then states that the sheet's totals mix a smaller structure count with a larger area, so any unit rate derived from them is computed on inconsistent denominators — without asserting that the project total omits the cost, which the workbook alone cannot establish.
- **`NUM-001` (Sub-estimate numbering collisions):** Scans rows 1–14 of every worksheet for headers matching `Sub-Estimate No. <id> : <description>`. Groups declarations by number; fires as Critical whenever the same numeric ID maps to more than one distinct description across more than one sheet. Lists all colliding IDs in the statement and up to 6 collision entries in the evidence array.
- **`STD-001` (Schedule D governing manual contradiction):** Scans pages 1–4 of `Schedule D (NH-753B).pdf` for `IRC:SP:73-2018` and `IRC:SP:84-2019`. Fires as Major when both manuals appear on different pages, citing the exact page numbers for the operative definition (`page 1, definitions clause`) and the Annexure (`page 2, Annexure`).

- **`PAV-001` (Design crust below the contractual minimum):** Parses the crust table in Schedule B cl.5.3.1 (`page 25`) — the layers and thicknesses the concessionaire "shall in no case be less than" — and the crust the Pavement Design Report actually proposes in Table 9-1 (flexible main carriageway) and Table 9-2 (rigid main carriageway). Compares layer by layer, in millimetres, and reports only where the design is thinner. On NH-753B it fires twice: BC **40 mm designed vs 50 mm required** (Critical), and rigid-section GSB **200 mm vs 300 mm** (Major). The rule is deliberately one-directional — a design thicker than the minimum is not a defect — and cites both documents on the same evidence row so a reviewer sees requirement and design side by side.
- **`PAV-002` (Pavement type contrary to the contract):** Reads Schedule B cl.5.2.3, which states unconditionally that "the pavement for service road/slip roads **shall be rigid** pavement", then reads the service-road crust the Pavement Report proposes in Table 9-3. Fires when the proposed section is flexible. The finding also records that the same report's Table 9-4 does give a rigid service-road option, so the report carries both answers while only the flexible one reaches the priced quantities — which is why this reads as an unfinished choice rather than a considered deviation.
- **`PAV-003` (Investigation outside the project extent):** Extracts the chainage range the Pavement Report states for its trial-pit investigation (§6.1) and tests it against the project extent parsed from the Draft DPR. Fires when the two ranges do not intersect at all. On NH-753B the report says **180+000 to 265+500** against a project extent of **116+670 to 172+900**, and its own Table 6-1 lists a third range (124+000 to 174+900) — three extents in one chapter. The rule reports the intersection test only; it does not assert the pits were not dug.
- **`PAV-004` (Drawing belongs to another project):** Scans every page of the Pavement Report for a drawing title block matching `Preparation of DPR for Widening of ... Section`, and extracts the project name, chainage, PIU and date. Fires when the block names a project other than the one the report is issued for. On NH-753B, page 131 carries a title block for **Pipli–Bhavnagar** six-laning (km 136/025–169/328), PIU Bhavnagar, dated 10-09-2026, inside a report for NH-753B.
- **`PAV-005` (Same value stated two ways):** Scans the whole Pavement Report for sentences of the form "the adopted Pavement thickness for *layer* layer is *N* mm" and groups them by layer. Fires when one layer is given different adopted values at different points. On NH-753B it finds **PQC 300 mm (page 51) and PQC 230 mm (page 80)**, both introduced with identical wording, so neither reads as a draft edit.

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
    "version": "0.5.0",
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

The complete prototype source (`engine.py`: 102.3 KB), generated sample outputs (`observations.json`: 47.6 KB; `report.md`: 36.4 KB), and all four submission documents total well under 1 MB, keeping the registration `.zip` archive comfortably inside NHAI's 25 MB cap. The 680.69 MB raw NH-753B dataset (dominated by `NH 753B - Plan & Profile.pdf` at 355.75 MB and `Netrang Road Furniture Drawing.pdf` at 280.37 MB) is kept outside the archive and referenced via an external hosted link.

---

## 7. Known Limitations (Stated Plainly)

1. **Partial package coverage (6 of 15 files):** v0.5.0 parses `NH 753B Draft DPR (Main Report)-R1.pdf`, `Cost Estimate - Road works (R4) (15.09.2026).xlsx`, `Schedule D (NH-753B).pdf`, `Schedule B (NH-753B).pdf`, `TCS Schedule NH-753B (02-09-2026).pdf` and `NH 753B - Pavement Design Report.pdf`. It does not yet inspect Schedule A, Schedule C, `NH 753B Traffic Survey Report.pdf`, `Curve Reports NH-753B.xlsx`, `PATSC PPT (NH-753B) Netrang-Sagbara (R02).pptx`, `NH-753B Alignment R11.kmz`, the TCS drawings PDF, or the two large drawing PDFs (355 MB and 280 MB). Those four unread documents are where the traffic-versus-design and geometric checks would come from, so their absence is the main coverage gap.
2. **No free-standing design calculations:** The five `PAV` rules compare a proposed design against a stated contractual requirement or against another document — they do not compute an independent design. The engine checks that the BC thickness matches Schedule B's floor; it does not run an IRC:37 analysis to decide what the thickness should have been from the design traffic and CBR. The same applies to IRC:SP:84 geometric widths and cross-drainage catchment spacing, which are not implemented. This is a deliberate boundary: a comparison can always be re-checked by opening two pages, whereas an independent design calculation would need its own validation before a reviewer should trust it.
3. **Cached values are not recalculated:** `openpyxl` reads cached formula outputs saved by Excel (`data_only=True`) and raw formula strings (`data_only=False`). It does not run an Excel recalculation engine; therefore, a cell with a valid formula syntax but a stale cached numeric value will not be re-evaluated unless an error token (`#REF!`, etc.) is present.
4. **Heuristic sheet/column extraction:** Extractors in `Facts` rely on expected sheet names (`RECAP (HAM)`, `TCS Schedule`, `Lane Configuration`, `Summary Str.`, `Bridge`, `UTILITY`, `Major Bridge`, `Minor Bridge`) and regex header matching. Consultant workbooks using materially different layouts will require adapter rules or a standardized NHAI workbook schema.
5. **Hardcoded project metadata in runner:** `run()` currently embeds the NH-753B project title string and relative paths (`ESTIMATE`, `DPR_REPORT`, `SCHEDULE_D`) as module-level defaults; generalizing to arbitrary DPR folders requires auto-discovery or a manifest file.
6. **Definition scope of `EST-001`:** `EST-001` counts cells whose formula string contains an Excel error literal (`#REF!`, etc.) — 386 cells across 26 sheets. As recorded in `FINDINGS-STATE.md`, broader definitions of broken formulas yield different counts (1,321 across 36 sheets in an earlier scan) and are not interchangeable with the 386 metric.
7. **Tax basis in `EST-003`:** `EST-003` compares `RECAP (HAM)` cell `C28` (`=500000000/1.18 = ₹42.37 crore`, a pre-tax base) against `UTILITY` F77 (`₹100,000,000`, the itemised pre-tax total rounded to "Say :"). Both are pre-tax, so the ₹32.37 crore gap needs no further adjustment. The GST treatment of the ₹500,000,000 head-line figure itself is a separate question for the reviewing officer.
8. **Evidence list truncation in `NUM-001` and `EST-001`:** Both rules cap the JSON `evidence` array to the first 6 detail items (`[:6]`) for readability, while reporting all affected items/counts in the observation statement.
9. **Single-project testing:** The prototype has been run only on NH-753B. Runtime benchmarks and multi-project false-positive rates are not yet measured — the honest statement is that 17 rules validated against one package is evidence the method works, not evidence that it generalises. Three independent reviews have been conducted (`domain-review.md`, `arithmetic-verification.md`, `cross-document-reviewer-cross-document.md`) and between them corrected four overstated findings, refuted one outright and corrected two figures; those corrections are folded in above.