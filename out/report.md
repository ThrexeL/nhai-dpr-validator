# DPR Validation Report

**Project:** Upgradation of existing 2-lane to 4-lane, GJ/MH Border–Sagbara–Dediapada–Netrang, NH-753B  
**Declared extent:** 116+670 to 172+900 (56.230 km)  
**Generated:** 2026-12-08T20:09:21+05:30  
**Method:** deterministic rule engine; no LLM at validation time  
**Result:** 12 observations — 9 critical, 2 major, 1 minor, 0 advisory


## Rule coverage

| Rule | Check | Items checked | Findings |
|---|---|---:|---:|
| EST-001 | Workbook integrity — unresolved formula errors | 386 | 1 |
| EST-002 | Cost recap — sub-estimate traceability | 17 | 0 |
| EST-003 | Recap — hardcoded provision contradicts its own detail sheet | 1 | 1 |
| EST-004 | Recap lines that do not trace to a sub-estimate | 19 | 3 |
| CHN-001 | Hidden working schedule contradicts the issued TCS schedule | 4 | 1 |
| CHN-002 | TCS schedule — segment continuity and stated lengths | 53 | 0 |
| CHN-003 | Structure chainage — a column labelled 'Design' holds a foreign datum | 87 | 1 |
| STR-001 | Structure counts — registers disagree on how many structures exist | 2 | 2 |
| STR-002 | Structure sub-estimate — a bridge is priced at zero | 5 | 1 |
| NUM-001 | Sub-estimate numbering does not identify a package | 16 | 1 |
| STD-001 | Schedule D — the defined 'Manual' is the two-laning manual | 2 | 1 |


## [Critical] CHN-003 — Structure register column 'Design Chainage (R5)' holds values outside the design extent — 87 of 87

In sheet 'Summary Str.' the column headed 'Design Chainage (R5)' carries 87 numeric values ranging 320 to 37,917. The project's declared design extent is 116+670–172+900 (116,670–172,900 m). 87 of 87 values fall outside that range — not one is a design chainage. The column is therefore either mislabelled or populated on the existing-road datum. A further 17 cells hold text such as '100 A', '400 A', '160 D'.

**Why it matters.** Every structure in the DPR is joined to design drawings, quantities and BOQ lines by its design chainage. If the register's 'design chainage' is not the design chainage, no structure in the summary can be matched to its design drawing without manual re-keying — which is exactly the labour this validation is meant to remove.

**Evidence**

- `Cost Estimate - Road works (R4) (15.09.2026).xlsx` · sheet 'Summary Str.' column 7 (header row) → header reads 'Design Chainage (R5)'
- `Cost Estimate - Road works (R4) (15.09.2026).xlsx` · same column, rows 7–128 → range 320 to 37,917; 87/87 outside the design extent _[reference: design extent 116,670–172,900 m]_

**Recommended action.** Relabel the column to the datum it actually uses, and add a true design chainage column populated from the design drawings.

*Confidence: high · Status: machine-generated · requires officer review*


## [Critical] EST-001 — 912 cells display #REF! across 33 sheets; 386 formulas contain a broken reference

912 cells in the cost estimate hold the saved value #REF! across 33 worksheets — this is what Excel's Find All returns. Of those, 386 are formulas whose own text contains a broken reference across 26 sheets; the remainder inherit the error through a cell they reference. Across all error kinds the workbook carries 386 such formulas (#REF! × 386). Every rate, quantity and total downstream of one of these cells cannot be recalculated from the workbook's own inputs. Most affected: MEAS. OF FURNITURE (121), CD Works (66), Normative (43), Mes-SR(Wid) (42), MES Retaining wall (22), MES Light (18).

**Why it matters.** The estimate cannot be independently re-derived. Any figure downstream of a broken cell is unsupported — which defeats the purpose of submitting a machine-readable cost estimate at all.

**Evidence**

- `Cost Estimate - Road works (R4) (15.09.2026).xlsx` · sheet 'Normative', cell A12 → formula "=+'RECAP (EPC)'!#REF!" → #REF!
- `Cost Estimate - Road works (R4) (15.09.2026).xlsx` · sheet 'Normative', cell C14 → formula "=+'TCS Schedule'!C65+'TCS Schedule'!#REF!" → #REF!
- `Cost Estimate - Road works (R4) (15.09.2026).xlsx` · sheet 'Normative', cell C16 → formula "=+'TCS Schedule'!#REF!+'TCS Schedule'!C64+'TCS Schedule'!#REF!+'TCS Schedule'!#REF!" → #REF!
- `Cost Estimate - Road works (R4) (15.09.2026).xlsx` · sheet 'Normative', cell C20 → formula "=+('Abs-MCW(Wid)'!#REF!+'Abs-MCW(Wid)'!#REF!+'Abs-MCW(Wid)'!#REF!+'Abs-MCW(Wid)'!#REF!+'Abs-MCW(Wid)'!#REF!)*2/1000" → #REF!
- `Cost Estimate - Road works (R4) (15.09.2026).xlsx` · sheet 'Normative', cell H20 → formula '=+#REF!' → #REF!
- `Cost Estimate - Road works (R4) (15.09.2026).xlsx` · sheet 'Normative', cell A23 → formula "=+'RECAP (EPC)'!#REF!" → #REF!
- `Cost Estimate - Road works (R4) (15.09.2026).xlsx` · 26 sheets → 386 error cells in total _[reference: expected 0]_

**Recommended action.** Repair the broken references and reissue the workbook before approval. Require a recalculable file as a submission condition.

*Confidence: high · Status: machine-generated · requires officer review*


## [Critical] EST-003 — Utility-shifting provision in the recap is 4.2× the figure in its own detail sheet

The recap's Utility Shifting line is a hardcoded formula '=500000000/1.18' — a fixed ₹500,000,000 before tax, i.e. ₹42.37 crore excluding GST. The UTILITY worksheet that actually itemises the shifting cost concludes at ₹100,000,000 ('Say : ₹100,000,000'), i.e. ₹10.00 crore. The two differ by ₹32.37 crore. The provision is typed into the summary rather than linked to the worksheet that computes it.

**Why it matters.** A hardcoded figure in the summary overrides the itemised estimate. On the recap's own basis the project cost carries ₹32.37 crore that no detail sheet supports, and no reviewer can see which one is intended.

**Evidence**

- `Cost Estimate - Road works (R4) (15.09.2026).xlsx` · sheet 'RECAP (HAM)' cell C28 → formula =500000000/1.18 = ₹423,728,813.56 _[reference: UTILITY sheet 'Say :' = ₹100,000,000]_
- `Cost Estimate - Road works (R4) (15.09.2026).xlsx` · sheet 'UTILITY' row 77 → 'Say : ₹100,000,000'

**Recommended action.** Link the recap line to the UTILITY worksheet total, or delete whichever figure is wrong; state the basis for any lump-sum provision explicitly.

*Confidence: high · Status: machine-generated · requires officer review*


## [Critical] EST-004 — Recap line 9A carries ₹54.22 crore while the 'Major Bridge' sub-estimate totals ₹18.49 crore

The recap's line 9A (Sub Estimate No. 9A : Major Bridges) states ₹542,201,717.00. The 'Major Bridge' worksheet — the sub-estimate for that same item — totals ₹184,947,991.00, a difference of ₹357,253,726.00 (₹35.73 crore). The recap reaches its figure through =Bridge!K39, which reads a different, consolidated sheet. Two documents therefore price the same bridges differently, and neither is marked as superseded.

**Why it matters.** ₹35.73 crore of bridge cost is stated two ways in one submission. If the higher figure is the intended cost, the sub-estimate underpricing it by this margin is an arithmetic hole; if the lower one is intended, the recap overstates the project cost by the same amount. Either way a bidder can price to the lower sheet and claim the difference as a variation.

**Evidence**

- `Cost Estimate - Road works (R4) (15.09.2026).xlsx` · sheet 'RECAP (HAM)' cell C11 → ₹542,201,717.00 via =Bridge!K39
- `Cost Estimate - Road works (R4) (15.09.2026).xlsx` · sheet 'Major Bridge' total row → ₹184,947,991.00

**Recommended action.** Reconcile the two: state which sheet is the priced sub-estimate, and link the recap to that one. Mark the other superseded in-cell.

*Confidence: high · Status: machine-generated · requires officer review*


## [Critical] EST-004 — Recap line 9B carries ₹51.27 crore while the 'Minor Bridge' sub-estimate totals ₹16.00 crore

The recap's line 9B (Sub Estimate No. 9B : Minor Bridges) states ₹512,699,582.10. The 'Minor Bridge' worksheet — the sub-estimate for that same item — totals ₹160,044,228.00, a difference of ₹352,655,354.10 (₹35.27 crore). The recap reaches its figure through =Bridge!K31, which reads a different, consolidated sheet. Two documents therefore price the same bridges differently, and neither is marked as superseded.

**Why it matters.** ₹35.27 crore of bridge cost is stated two ways in one submission. If the higher figure is the intended cost, the sub-estimate underpricing it by this margin is an arithmetic hole; if the lower one is intended, the recap overstates the project cost by the same amount. Either way a bidder can price to the lower sheet and claim the difference as a variation.

**Evidence**

- `Cost Estimate - Road works (R4) (15.09.2026).xlsx` · sheet 'RECAP (HAM)' cell C12 → ₹512,699,582.10 via =Bridge!K31
- `Cost Estimate - Road works (R4) (15.09.2026).xlsx` · sheet 'Minor Bridge' total row → ₹160,044,228.00

**Recommended action.** Reconcile the two: state which sheet is the priced sub-estimate, and link the recap to that one. Mark the other superseded in-cell.

*Confidence: high · Status: machine-generated · requires officer review*


## [Critical] NUM-001 — 9 sub-estimate numbers are reused for different packages

Across the 48 sheets that declare a sub-estimate, 9 numbers are used for more than one package: No. 1 is used for 'Road Work - Main Carriageway (Reconstruction)' (RECAP (HAM), RECAP (EPC), Abs-MCW(RE), Mes-MCW(RE), Fill Volume Quantity) and 'Road Work - Main Carriageway (Widening)' (Abs-MCW(Wid), Mes-MCW(Wid)); No. 3 is used for 'Toll Plaza & Administrative Building' (Abs-Toll, Mes-Toll) and 'Drain' (Abs-Drain, Mes-Drain) and 'Road Work - Service Road in Widening Stretches' (Abs-SR(Wid), Mes-SR(Wid)); No. 6 is used for 'Reinforced Earth Wall' (Mes-RE Wall) and 'Traffic Signs & Safety Measures' (ABS. OF FURNITURE, MEAS. OF FURNITURE); No. 11 is used for 'Toe Wall' (ABS Toe Wall, MES Toe Wall) and 'Breast Wall' (ABS Breast Wall, MES Breast Wall) and 'Sesa Bridge approach full height Retaining Wall' (MES Sesa Retaining wall); No. 12 is used for 'Retaining Wall' (ABS Retaining, MES Retaining wall) and 'CD Works' (CD Works); No. 13 is used for 'Retaining Wall' (ABS Retaining., MES Retaining wall.) and 'Minor Bridge' (Minor Bridge); No. 14 is used for 'Junction Development' (Abs-Junction, Mes-Junction) and 'Minor Bridge' (Minor Bridge (2)); No. 15 is used for 'Highway Lighting' (Abs-Lighting, Mes-Lighting) and 'Major Bridge' (Major Bridge); No. 17 is used for 'Bus Bay' (Abs-Bus Bay, Mes-Bus Bay) and 'Railway Structures' (Railway Structures) and 'Cost of Utility Shifting (Govt. Utilities)' (UTILITY). Separately, the sheets use a third scheme — the summary uses '9A' and '9B' for major and minor bridges, which appear on no detail sheet at all, while the bridge sub-estimates label themselves No. 15 and No. 13.

**Why it matters.** The sub-estimate number is the only key linking a recap line to the detail that produced it. Where one number means several packages, that link is ambiguous by construction and every cross-reference in the estimate becomes a manual lookup.

**Evidence**

- `Cost Estimate - Road works (R4) (15.09.2026).xlsx` · sheets Abs-MCW(RE), Abs-MCW(Wid), Fill Volume Quantity, Mes-MCW(RE), Mes-MCW(Wid), RECAP (EPC), RECAP (HAM) → No. 1 → Road Work - Main Carriageway (Reconstruction) | Road Work - Main Carriageway (Widening)
- `Cost Estimate - Road works (R4) (15.09.2026).xlsx` · sheets Abs-Drain, Abs-SR(Wid), Abs-Toll, Mes-Drain, Mes-SR(Wid), Mes-Toll → No. 3 → Drain | Road Work - Service Road in Widening Stretches | Toll Plaza & Administrative Building
- `Cost Estimate - Road works (R4) (15.09.2026).xlsx` · sheets ABS. OF FURNITURE, MEAS. OF FURNITURE, Mes-RE Wall → No. 6 → Reinforced Earth Wall | Traffic Signs & Safety Measures
- `Cost Estimate - Road works (R4) (15.09.2026).xlsx` · sheets ABS Breast Wall, ABS Toe Wall, MES Breast Wall, MES Sesa Retaining wall, MES Toe Wall → No. 11 → Breast Wall | Sesa Bridge approach full height Retaining Wall | Toe Wall
- `Cost Estimate - Road works (R4) (15.09.2026).xlsx` · sheets ABS Retaining, CD Works, MES Retaining wall → No. 12 → CD Works | Retaining Wall
- `Cost Estimate - Road works (R4) (15.09.2026).xlsx` · sheets ABS Retaining., MES Retaining wall., Minor Bridge → No. 13 → Minor Bridge | Retaining Wall

**Recommended action.** Assign one unique number per package and key the recap, the detail sheets and the BOQ to the same register.

*Confidence: high · Status: machine-generated · requires officer review*


## [Critical] STR-001 — Minor bridge count is stated as 3 different values

The number of minor bridges is given as [11, 15, 26] across the submitted documents: Summary Str. declared count (row 135) = 11; 'Bridge' sheet = 26; Sub-estimate sheet 'Minor Bridge' = 15. No document states which register is authoritative, and the difference is not a definitional rounding — it is more than double.

**Why it matters.** Structure count drives the cost of the largest single element of the estimate and the scope of the concession. A bidder pricing to one register and a reviewer checking against another cannot be reconciled.

**Evidence**

- `Cost Estimate - Road works (R4) (15.09.2026).xlsx` · Summary Str. declared count (row 135) → 11 minor bridges
- `Cost Estimate - Road works (R4) (15.09.2026).xlsx` · 'Bridge' sheet → 26 minor bridges
- `Cost Estimate - Road works (R4) (15.09.2026).xlsx` · Sub-estimate sheet 'Minor Bridge' → 15 minor bridges

**Recommended action.** Publish one structure schedule and derive the summary, the sub-estimates and the BOQ from it.

*Confidence: high · Status: machine-generated · requires officer review*


## [Critical] STR-001 — Major bridge count is stated as 2 different values

The number of major bridges is given as [2, 5] across the submitted documents: Summary Str. declared count (row 136) = 2; 'Bridge' sheet = 5; Sub-estimate sheet 'Major Bridge' = 5. No document states which register is authoritative, and the difference is not a definitional rounding — it is more than double.

**Why it matters.** Structure count drives the cost of the largest single element of the estimate and the scope of the concession. A bidder pricing to one register and a reviewer checking against another cannot be reconciled.

**Evidence**

- `Cost Estimate - Road works (R4) (15.09.2026).xlsx` · Summary Str. declared count (row 136) → 2 major bridges
- `Cost Estimate - Road works (R4) (15.09.2026).xlsx` · 'Bridge' sheet → 5 major bridges
- `Cost Estimate - Road works (R4) (15.09.2026).xlsx` · Sub-estimate sheet 'Major Bridge' → 5 major bridges

**Recommended action.** Publish one structure schedule and derive the summary, the sub-estimates and the BOQ from it.

*Confidence: high · Status: machine-generated · requires officer review*


## [Critical] STR-002 — 1 of 5 major bridges has deck area but no cost

In the Major Bridge sub-estimate, row 8 (existing chainage 68350.0) carries a slab area but a blank Amount. The sheet's Total of ₹184,947,991.00 is therefore the sum of only 4 of 5 bridges, while the Total Slab Area of 8,635.5 sqm covers all 5. The sheet's own unit rate (₹21,417.17/sqm) is computed by dividing a 4-bridge cost by a 5-bridge area, so it is meaningless as a rate.

**Why it matters.** The remaining major bridges are unpriced in the sub-estimate. Either their cost is hidden in a neighbouring line (making that line unauditable) or it is missing from the project cost entirely.

**Evidence**

- `Cost Estimate - Road works (R4) (15.09.2026).xlsx` · sheet 'Major Bridge' rows 5–9 → amounts: 7990000, 6970000, 12075000, BLANK, 157912991
- `Cost Estimate - Road works (R4) (15.09.2026).xlsx` · sheet 'Major Bridge' total row → sum ₹184,947,991.00 over 8,635.5 sqm = ₹21,417.17/sqm

**Recommended action.** Price every structure in the register, or state which line carries the cost and recompute the unit rate on a consistent base.

*Confidence: high · Status: machine-generated · requires officer review*


## [Major] EST-004 — Recap line 16 is a typed figure with no calculation behind it

Recap line 16 (Sub Estimate No. 16 : Multi Lane Free Flow Tolling System (L) carries the amount ₹150,000,000.00 as a literal value, not a formula. No worksheet in the workbook computes it, so the estimate cannot show what the figure is made of, and no reviewer can check it against a measured quantity.

**Why it matters.** A lump sum with no build-up is the line most exposed to a variation claim after award: there is nothing on the record to price a change against.

**Evidence**

- `Cost Estimate - Road works (R4) (15.09.2026).xlsx` · sheet 'RECAP (HAM)' cell C19 → literal ₹150,000,000.00, no formula _[reference: a sub-estimate worksheet total]_

**Recommended action.** Attach a build-up for this line, or replace it with a number linked to a worksheet that itemises it.

*Confidence: high · Status: machine-generated · requires officer review*


## [Major] STD-001 — Schedule D defines 'the Manual' as IRC:SP:73 (two-laning) while its annexure mandates IRC:SP:84 (four-laning)

Schedule D's operative definitions name IRC:SP:73-2018 — the Manual of Specifications and Standards for Two Laning with Paved Shoulder — as the governing manual ('referred to herein as the Manual'), while the Annexure to the same Schedule mandates IRC:SP:84-2019, the four-laning manual. This is a four-laning project. The deviation clause in the same Schedule is expressed as a deviation from 'the Manual', so which manual is meant changes what counts as a deviation.

**Why it matters.** The document that governs compliance does not identify itself consistently. A design check cannot cite a single governing standard, and a concessionaire can argue deviations against whichever manual suits.

**Evidence**

- `Schedule D (NH-753B).pdf` · page 1, definitions clause → IRC:SP:73-2018 'referred to herein as the Manual' _[reference: project is 2-lane to 4-lane widening]_
- `Schedule D (NH-753B).pdf` · page 2, Annexure → IRC:SP:84-2019 mandated

**Recommended action.** Amend the definition to IRC:SP:84-2019 so the defined term matches the annexure.

*Confidence: high · Status: machine-generated · requires officer review*


## [Minor] CHN-001 — Issued TCS schedule covers the full declared extent; a hidden workbook sheet covers a shorter reach under a different code set

The issued TCS Schedule PDF prices 56,230 m (126 rows across 5 pages) — the whole declared extent, in continuous rows with no gap. The live workbook also carries a hidden sheet 'TCS Schedule' pricing 34,723 m for a different span, and it is coded TCS-1 to TCS-6 where the issued schedule runs to TCS-13B. The shorter sheet is 21.51 km short of the issued extent and is not the document of record. The two schedules are therefore not alternative readings of the same length — one supersedes the other, and the workbook still ships both.

**Why it matters.** A reviewer or a bidder opening the workbook can price the works off a superseded 34.72 km schedule while the issued schedule prices 56.23 km, and the differing TCS code sets give no cue that one is stale. The risk is a quantity built on the wrong schedule, not a missing cross-section basis.

**Evidence**

- `Typical Cross Sections/TCS Schedule NH-753B (02-09-2026).pdf` · 126 rows across 5 pages → 116+670 to 172+900, codes TCS-1..TCS-7B → 56,230.00 m (56.23 km)
- `Cost Estimate - Road works (R4) (15.09.2026).xlsx` · sheet 'TCS Schedule' rows 7–59 → 53 segments, sum of Length (m) → 34,723.00 m (34.72 km), codes TCS-1..TCS-6

**Recommended action.** Delete the hidden 'TCS Schedule' sheet from the issued workbook, or mark it superseded in-cell; keep one schedule of record and one TCS code set.

*Confidence: high · Status: machine-generated · requires officer review*
