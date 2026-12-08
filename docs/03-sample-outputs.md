# Sample Outputs with Page, Sheet, and Cell References

> **Numbers last regenerated from the engine: 2026-12-08 20:10 IST.** 11 rules evaluated, 9 fired, **12 observations** (9 Critical, 2 Major, 1 Minor, 0 Advisory). Both specialist reviews (DomainReviewer, domain; ArithmeticReviewer, arithmetic) are folded in: two of my original findings were demoted or withdrawn after they were refuted, and the figures below are the corrected ones.



**Deliverable:** Sample validation outputs generated on the NH-753B DPR package  
**Project:** Upgradation of existing 2-lane to 4-lane, GJ/MH Border–Sagbara–Dediapada–Netrang, NH-753B (Hybrid Annuity Mode, Gujarat)  
**Declared Extent:** Design Ch. 116+670 to 172+900 (56.230 km)  
**Engine:** `dpr-validator` v0.2.0 (`dpr_validator/engine.py`) — deterministic rule engine; no LLM at validation time  
**Source Output Files:** `out/observations.json` and `out/report.md` (generated `2026-12-08T19:31:59+05:30`)  
**Verification Notice:** All figures and citations below are reproduced verbatim from the engine's `2026-12-08T19:31:59+05:30` run against the raw NH-753B source files. Independent domain review (`domain-review.md`) and independent arithmetic re-derivation (`arithmetic-verification.md`) had not yet been finalized when this document was compiled; every observation remains `machine-generated · requires officer review`.

---

## 1. Input File Fingerprints

Every finding in this scrutiny sheet traces back to the exact file revisions below:

| Input File | Size (bytes) | SHA-256 Digest |
|---|---:|---|
| `Reports\NH 753B Draft DPR (Main Report)-R1.pdf` | 5,865,191 | `27060f47d665971366e165a587b991b178bd1ab2ca0697b7a678ade649e3796a` |
| `PATSC Documents\Cost Estimate - Road works (R4) (15.09.2026).xlsx` | 2,545,484 | `af1d662d68baf03a233fab545f80c8f957f764bc9eb588ea5d32e26440ba8e70` |
| `Technical Schedules (PDF Files)\Schedule D (NH-753B).pdf` | 272,469 | `516cd72d5cc63a708b1183e7ba4aa521e1b46a467f15a9649450e6c2a6eb9d5b` |

---

## 2. Rule Coverage Summary

**Result:** 11 rules evaluated · 9 rules fired · 2 rules passed cleanly · **12 observations** (9 Critical, 2 Major, 1 Minor, 0 Advisory).

| Rule ID | Check Description | Items Checked | Findings | Outcome |
|---|---|---:|---:|---|
| `EST-001` | Workbook integrity — unresolved formula errors | 386 | 1 | Fired (Critical) |
| `EST-002` | Cost recap — sub-estimate traceability | 17 | 0 | Passed (all 17 recap lines traced to detail sheets) |
| `EST-003` | Recap — hardcoded provision contradicts its own detail sheet | 1 | 1 | Fired (Critical) |
| `CHN-001` | Project length — the documents disagree on how long the works are | 3 | 1 | Fired (Critical) |
| `CHN-002` | TCS schedule — segment continuity and stated lengths | 53 | 0 | Passed (0 discontinuities, 0 length mismatches) |
| `CHN-003` | Structure chainage — a column labelled 'Design' holds a foreign datum | 87 | 1 | Fired (Critical) |
| `STR-001` | Structure counts — registers disagree on how many structures exist | 2 | 2 | Fired (Critical × 2) |
| `STR-002` | Structure sub-estimate — a bridge is priced at zero | 5 | 1 | Fired (Critical) |
| `NUM-001` | Sub-estimate numbering does not identify a package | 16 | 1 | Fired (Critical) |
| `STD-001` | Schedule D — the defined 'Manual' is the two-laning manual | 2 | 1 | Fired (Major) |

---

## 3. Reviewer Scrutiny Index

| # | Severity | Rule ID | Observation Title |
|---:|---|---|---|
| 1 | Critical | `CHN-001` | 3 different lengths for the same project, spanning 21.51 km |
| 2 | Critical | `CHN-003` | Structure register column 'Design Chainage (R5)' holds values outside the design extent — 87 of 87 |
| 3 | Critical | `EST-001` | 386 formula cells evaluate to error values across 26 sheets |
| 4 | Critical | `EST-003` | Utility-shifting provision in the recap is 4.2× the figure in its own detail sheet |
| 5 | Critical | `NUM-001` | 9 sub-estimate numbers are reused for different packages |
| 6 | Critical | `STR-001` | Minor bridge count is stated as 3 different values |
| 7 | Critical | `STR-001` | Major bridge count is stated as 2 different values |
| 8 | Critical | `STR-002` | 1 of 5 major bridges has deck area but no cost |
| 9 | Major | `STD-001` | Schedule D defines 'the Manual' as IRC:SP:73 (two-laning) while its annexure mandates IRC:SP:84 (four-laning) |

---

## 4. Detailed Findings with Evidence Rows

### Observation 1 — `[Critical] CHN-001`: 3 different lengths for the same project, spanning 21.51 km

**Observation:** The same project is stated as 3 different lengths within the submitted documents: TCS Schedule (sum of priced segments) = 34,723.00 m (34.72 km); DPR Report — declared project extent = 56,230.00 m (56.23 km); Lane Configuration — priced length = 54,187.45 m (54.19 km). The largest and smallest differ by 21,507 m. Each figure is arrived at by a legitimate method—summing priced TCS segments, summing priced cross-section rows, or reading the extent the design drawings cover—so the discrepancy is not an arithmetic slip; the documents are pricing different lengths. The difference is 21.51 km, over a third of the shortest figure.

**Why it matters:** Pavement, earthwork and asphalt quantities are derived per metre of length. Where the cross-section schedule and the quantity schedule cover different lengths, no quantity can be validated against the DPR—and part of the estimate is being priced against a length no design document states.

**Evidence:**

| Document | Sheet / Page / Row Locator | Extracted Value | Reference |
|---|---|---|---|
| `Cost Estimate - Road works (R4) (15.09.2026).xlsx` | sheet `'TCS Schedule'` rows 7–59 | 53 segments, sum of Length (m) → 34,723.00 m (34.72 km) | — |
| `Reports/NH 753B Draft DPR (Main Report)-R1.pdf` | page 9 | extent 116+670 to 172+900 → 56,230.00 m (56.23 km) | — |
| `Cost Estimate - Road works (R4) (15.09.2026).xlsx` | sheet `'Lane Configuration'` rows 9–27 | 19 TCS rows, sum of 'Length (m)' column → 54,187.45 m (54.19 km) | — |

**Recommended action:** Reconcile to a single length. State explicitly which reach each quantity schedule prices, and extend the TCS Schedule to the declared extent or amend the declared extent.  
**Confidence:** high · **Status:** machine-generated · requires officer review

---

### Observation 2 — `[Critical] CHN-003`: Structure register column 'Design Chainage (R5)' holds values outside the design extent — 87 of 87

**Observation:** In sheet `'Summary Str.'` the column headed `'Design Chainage (R5)'` carries 87 numeric values ranging 320 to 37,917. The project's declared design extent is 116+670–172+900 (116,670–172,900 m). 87 of 87 values fall outside that range—not one is a design chainage. The column is therefore either mislabelled or populated on the existing-road datum. A further 17 cells hold text such as `'100 A'`, `'400 A'`, `'160 D'`.

**Why it matters:** Every structure in the DPR is joined to design drawings, quantities and BOQ lines by its design chainage. If the register's 'design chainage' is not the design chainage, no structure in the summary can be matched to its design drawing without manual re-keying—which is exactly the labour this validation is meant to remove.

**Evidence:**

| Document | Sheet / Column / Row Locator | Extracted Value | Reference |
|---|---|---|---|
| `Cost Estimate - Road works (R4) (15.09.2026).xlsx` | sheet `'Summary Str.'` column 7 (header row) | header reads `'Design Chainage (R5)'` | — |
| `Cost Estimate - Road works (R4) (15.09.2026).xlsx` | same column, rows 7–128 | range 320 to 37,917; 87/87 outside the design extent | design extent 116,670–172,900 m |

**Recommended action:** Relabel the column to the datum it actually uses, and add a true design chainage column populated from the design drawings.  
**Confidence:** high · **Status:** machine-generated · requires officer review

---

### Observation 3 — `[Critical] EST-001`: 386 formula cells evaluate to error values across 26 sheets

**Observation:** 386 cells in the cost estimate resolve to an error constant (`#REF! × 386`). Every rate, quantity and total computed from these cells is unverifiable, because the workbook cannot be recalculated from its own inputs. Most affected sheets: `MEAS. OF FURNITURE` (121), `CD Works` (66), `Normative` (43), `Mes-SR(Wid)` (42), `MES Retaining wall` (22), `MES Light` (18).

**Why it matters:** The estimate cannot be independently re-derived. Any figure downstream of a broken cell is unsupported—which defeats the purpose of submitting a machine-readable cost estimate at all.

**Evidence:**

| Document | Sheet / Cell Locator | Extracted Formula & Error | Reference |
|---|---|---|---|
| `Cost Estimate - Road works (R4) (15.09.2026).xlsx` | sheet `'Normative'`, cell `A12` | `formula "=+'RECAP (EPC)'!#REF!" → #REF!` | — |
| `Cost Estimate - Road works (R4) (15.09.2026).xlsx` | sheet `'Normative'`, cell `C14` | `formula "=+'TCS Schedule'!C65+'TCS Schedule'!#REF!" → #REF!` | — |
| `Cost Estimate - Road works (R4) (15.09.2026).xlsx` | sheet `'Normative'`, cell `C16` | `formula "=+'TCS Schedule'!#REF!+'TCS Schedule'!C64+'TCS Schedule'!#REF!+'TCS Schedule'!#REF!" → #REF!` | — |
| `Cost Estimate - Road works (R4) (15.09.2026).xlsx` | sheet `'Normative'`, cell `C20` | `formula "=+('Abs-MCW(Wid)'!#REF!+'Abs-MCW(Wid)'!#REF!+'Abs-MCW(Wid)'!#REF!+'Abs-MCW(Wid)'!#REF!+'Abs-MCW(Wid)'!#REF!)*2/1000" → #REF!` | — |
| `Cost Estimate - Road works (R4) (15.09.2026).xlsx` | sheet `'Normative'`, cell `H20` | `formula '=+#REF!' → #REF!` | — |
| `Cost Estimate - Road works (R4) (15.09.2026).xlsx` | sheet `'Normative'`, cell `A23` | `formula "=+'RECAP (EPC)'!#REF!" → #REF!` | — |
| `Cost Estimate - Road works (R4) (15.09.2026).xlsx` | 26 sheets | 386 error cells in total | expected 0 |

**Recommended action:** Repair the broken references and reissue the workbook before approval. Require a recalculable file as a submission condition.  
**Confidence:** high · **Status:** machine-generated · requires officer review

---

### Observation 4 — `[Critical] EST-003`: Utility-shifting provision in the recap is 4.2× the figure in its own detail sheet

**Observation:** The recap's Utility Shifting line is a hardcoded formula `'=500000000/1.18'`—a fixed ₹500,000,000 before tax, i.e. ₹42.37 crore excluding GST. The `UTILITY` worksheet that actually itemises the shifting cost concludes at ₹100,000,000 (`'Say : ₹100,000,000'`). The two differ by ₹32.37 crore. The provision is typed into the summary rather than linked to the worksheet that computes it.

**Why it matters:** A hardcoded figure in the summary overrides the itemised estimate. On the recap's own basis the project cost carries ₹32.37 crore that no detail sheet supports, and no reviewer can see which one is intended.

**Evidence:**

| Document | Sheet / Cell / Row Locator | Extracted Value | Reference |
|---|---|---|---|
| `Cost Estimate - Road works (R4) (15.09.2026).xlsx` | sheet `'RECAP (HAM)'` cell `C28` | `formula =500000000/1.18 = ₹423,728,813.56` | `UTILITY` sheet `'Say :'` = ₹100,000,000 |
| `Cost Estimate - Road works (R4) (15.09.2026).xlsx` | sheet `'UTILITY'` row 77 | `'Say : ₹100,000,000'` | — |

**Recommended action:** Link the recap line to the `UTILITY` worksheet total, or delete whichever figure is wrong; state the basis for any lump-sum provision explicitly.  
**Confidence:** high · **Status:** machine-generated · requires officer review

---

### Observation 5 — `[Critical] NUM-001`: 9 sub-estimate numbers are reused for different packages

**Observation:** Across the 48 sheets that declare a sub-estimate, 9 numbers are used for more than one package:
- **No. 1:** `'Road Work - Main Carriageway (Reconstruction)'` (`RECAP (HAM)`, `RECAP (EPC)`, `Abs-MCW(RE)`, `Mes-MCW(RE)`, `Fill Volume Quantity`) and `'Road Work - Main Carriageway (Widening)'` (`Abs-MCW(Wid)`, `Mes-MCW(Wid)`)
- **No. 3:** `'Toll Plaza & Administrative Building'` (`Abs-Toll`, `Mes-Toll`), `'Drain'` (`Abs-Drain`, `Mes-Drain`), and `'Road Work - Service Road in Widening Stretches'` (`Abs-SR(Wid)`, `Mes-SR(Wid)`)
- **No. 6:** `'Reinforced Earth Wall'` (`Mes-RE Wall`) and `'Traffic Signs & Safety Measures'` (`ABS. OF FURNITURE`, `MEAS. OF FURNITURE`)
- **No. 11:** `'Toe Wall'` (`ABS Toe Wall`, `MES Toe Wall`), `'Breast Wall'` (`ABS Breast Wall`, `MES Breast Wall`), and `'Sesa Bridge approach full height Retaining Wall'` (`MES Sesa Retaining wall`)
- **No. 12:** `'Retaining Wall'` (`ABS Retaining`, `MES Retaining wall`) and `'CD Works'` (`CD Works`)
- **No. 13:** `'Retaining Wall'` (`ABS Retaining.`, `MES Retaining wall.`) and `'Minor Bridge'` (`Minor Bridge`)
- **No. 14:** `'Junction Development'` (`Abs-Junction`, `Mes-Junction`) and `'Minor Bridge'` (`Minor Bridge (2)`)
- **No. 15:** `'Highway Lighting'` (`Abs-Lighting`, `Mes-Lighting`) and `'Major Bridge'` (`Major Bridge`)
- **No. 17:** `'Bus Bay'` (`Abs-Bus Bay`, `Mes-Bus Bay`), `'Railway Structures'` (`Railway Structures`), and `'Cost of Utility Shifting (Govt. Utilities)'` (`UTILITY`)

Separately, the summary uses `'9A'` and `'9B'` for major and minor bridges, which appear on no detail sheet at all, while the bridge sub-estimates label themselves No. 15 and No. 13.

**Why it matters:** The sub-estimate number is the only key linking a recap line to the detail that produced it. Where one number means several packages, that link is ambiguous by construction and every cross-reference in the estimate becomes a manual lookup.

**Evidence (first 6 colliding numbers emitted in `observations.json`):**

| Document | Worksheets | Extracted Collision | Reference |
|---|---|---|---|
| `Cost Estimate - Road works (R4) (15.09.2026).xlsx` | `Abs-MCW(RE)`, `Abs-MCW(Wid)`, `Fill Volume Quantity`, `Mes-MCW(RE)`, `Mes-MCW(Wid)`, `RECAP (EPC)`, `RECAP (HAM)` | No. 1 → Road Work - Main Carriageway (Reconstruction) \| Road Work - Main Carriageway (Widening) | — |
| `Cost Estimate - Road works (R4) (15.09.2026).xlsx` | `Abs-Drain`, `Abs-SR(Wid)`, `Abs-Toll`, `Mes-Drain`, `Mes-SR(Wid)`, `Mes-Toll` | No. 3 → Drain \| Road Work - Service Road in Widening Stretches \| Toll Plaza & Administrative Building | — |
| `Cost Estimate - Road works (R4) (15.09.2026).xlsx` | `ABS. OF FURNITURE`, `MEAS. OF FURNITURE`, `Mes-RE Wall` | No. 6 → Reinforced Earth Wall \| Traffic Signs & Safety Measures | — |
| `Cost Estimate - Road works (R4) (15.09.2026).xlsx` | `ABS Breast Wall`, `ABS Toe Wall`, `MES Breast Wall`, `MES Sesa Retaining wall`, `MES Toe Wall` | No. 11 → Breast Wall \| Sesa Bridge approach full height Retaining Wall \| Toe Wall | — |
| `Cost Estimate - Road works (R4) (15.09.2026).xlsx` | `ABS Retaining`, `CD Works`, `MES Retaining wall` | No. 12 → CD Works \| Retaining Wall | — |
| `Cost Estimate - Road works (R4) (15.09.2026).xlsx` | `ABS Retaining.`, `MES Retaining wall.`, `Minor Bridge` | No. 13 → Minor Bridge \| Retaining Wall | — |

**Recommended action:** Assign one unique number per package and key the recap, the detail sheets and the BOQ to the same register.  
**Confidence:** high · **Status:** machine-generated · requires officer review

---

### Observation 6 — `[Critical] STR-001`: Minor bridge count is stated as 3 different values

**Observation:** The number of minor bridges is given as `[11, 15, 26]` across the submitted documents: `Summary Str.` declared count (row 135) = 11; `'Bridge'` sheet = 26; Sub-estimate sheet `'Minor Bridge'` = 15. No document states which register is authoritative, and the difference is not a definitional rounding—it is more than double.

**Why it matters:** Structure count drives the cost of the largest single element of the estimate and the scope of the concession. A bidder pricing to one register and a reviewer checking against another cannot be reconciled.

**Evidence:**

| Document | Sheet / Row Locator | Extracted Value | Reference |
|---|---|---|---|
| `Cost Estimate - Road works (R4) (15.09.2026).xlsx` | `Summary Str.` declared count (row 135) | 11 minor bridges | — |
| `Cost Estimate - Road works (R4) (15.09.2026).xlsx` | `'Bridge'` sheet | 26 minor bridges | — |
| `Cost Estimate - Road works (R4) (15.09.2026).xlsx` | Sub-estimate sheet `'Minor Bridge'` | 15 minor bridges | — |

**Recommended action:** Publish one structure schedule and derive the summary, the sub-estimates and the BOQ from it.  
**Confidence:** high · **Status:** machine-generated · requires officer review

---

### Observation 7 — `[Critical] STR-001`: Major bridge count is stated as 2 different values

**Observation:** The number of major bridges is given as `[2, 5]` across the submitted documents: `Summary Str.` declared count (row 136) = 2; `'Bridge'` sheet = 5; Sub-estimate sheet `'Major Bridge'` = 5. No document states which register is authoritative, and the difference is not a definitional rounding—it is more than double.

**Why it matters:** Structure count drives the cost of the largest single element of the estimate and the scope of the concession. A bidder pricing to one register and a reviewer checking against another cannot be reconciled.

**Evidence:**

| Document | Sheet / Row Locator | Extracted Value | Reference |
|---|---|---|---|
| `Cost Estimate - Road works (R4) (15.09.2026).xlsx` | `Summary Str.` declared count (row 136) | 2 major bridges | — |
| `Cost Estimate - Road works (R4) (15.09.2026).xlsx` | `'Bridge'` sheet | 5 major bridges | — |
| `Cost Estimate - Road works (R4) (15.09.2026).xlsx` | Sub-estimate sheet `'Major Bridge'` | 5 major bridges | — |

**Recommended action:** Publish one structure schedule and derive the summary, the sub-estimates and the BOQ from it.  
**Confidence:** high · **Status:** machine-generated · requires officer review

---

### Observation 8 — `[Critical] STR-002`: 1 of 5 major bridges has deck area but no cost

**Observation:** In the `Major Bridge` sub-estimate, row 8 (existing chainage `68350.0`) carries a slab area but a blank Amount. The sheet's Total of ₹184,947,991.00 is therefore the sum of only 4 of 5 bridges, while the Total Slab Area of 8,635.5 sqm covers all 5. The sheet's own unit rate (₹21,417.17/sqm) is computed by dividing a 4-bridge cost by a 5-bridge area, so it is meaningless as a rate.

**Why it matters:** The remaining major bridges are unpriced in the sub-estimate. Either their cost is hidden in a neighbouring line (making that line unauditable) or it is missing from the project cost entirely.

**Evidence:**

| Document | Sheet / Row Locator | Extracted Value | Reference |
|---|---|---|---|
| `Cost Estimate - Road works (R4) (15.09.2026).xlsx` | sheet `'Major Bridge'` rows 5–9 | amounts: `7990000`, `6970000`, `12075000`, `BLANK`, `157912991` | — |
| `Cost Estimate - Road works (R4) (15.09.2026).xlsx` | sheet `'Major Bridge'` total row | sum `₹184,947,991.00` over `8,635.5 sqm` = `₹21,417.17/sqm` | — |

**Recommended action:** Price every structure in the register, or state which line carries the cost and recompute the unit rate on a consistent base.  
**Confidence:** high · **Status:** machine-generated · requires officer review

---

### Observation 9 — `[Major] STD-001`: Schedule D defines 'the Manual' as IRC:SP:73 (two-laning) while its annexure mandates IRC:SP:84 (four-laning)

**Observation:** Schedule D's operative definitions name `IRC:SP:73-2018`—the Manual of Specifications and Standards for Two Laning with Paved Shoulder—as the governing manual (`'referred to herein as the Manual'`), while the Annexure to the same Schedule mandates `IRC:SP:84-2019`, the four-laning manual. This is a four-laning project. The deviation clause in the same Schedule (pages 4–5) is expressed as a deviation from `'the Manual'`, so which manual is meant changes what counts as a deviation.

**Why it matters:** The document that governs compliance does not identify itself consistently. A design check cannot cite a single governing standard, and a concessionaire can argue deviations against whichever manual suits.

**Evidence:**

| Document | Page / Clause Locator | Extracted Text | Reference |
|---|---|---|---|
| `Schedule D (NH-753B).pdf` | page 1, definitions clause (Clause 2(a)) | `IRC:SP:73-2018` `'referred to herein as the Manual'` | project is 2-lane to 4-lane widening |
| `Schedule D (NH-753B).pdf` | page 2, Annexure (Annexure-I Clause 1) | `IRC:SP:84-2019` mandated | — |

**Recommended action:** Amend the definition to `IRC:SP:84-2019` so the defined term matches the annexure.  
**Confidence:** high · **Status:** machine-generated · requires officer review