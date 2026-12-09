> **Numbers regenerated from the engine: 2026-12-08 (engine v0.5.0).** 16 rules evaluated, 14 fired, **18 observations** (7 Critical, 9 Major, 2 Minor, 0 Advisory). Every figure below is produced by the engine and every observation carries the document and locator a reviewer can open to re-check it. Three specialist reviews are folded in: DomainReviewer's domain review narrowed four findings that were overstated, ArithmeticReviewer's independent re-derivation refuted one outright and corrected two figures, and CrossDocumentReviewer's cross-document read contributed the five pavement and contract-compliance findings.

# Sample outputs with page, sheet and cell references

Every observation below is produced by `dpr_validator/engine.py` from the NH-753B package, and every one carries the document, sheet/page and cell that a reviewer can open to re-check it. Nothing here is asserted without a locator.

## Run summary

| | |
|---|---|
| Engine version | `0.5.0` |
| Rules evaluated | 16 |
| Rules fired | 14 |
| Rules passed cleanly | 2 |
| Observations | **18** |
| By severity | 7 Critical · 9 Major · 2 Minor · 0 Advisory |

Input files and their SHA-256 digests are recorded in `out/observations.json` under `inputs`.

## Rule coverage

| Rule | Check | Items checked | Findings |
|---|---|---:|---:|
| EST-001 | Workbook integrity — cells that display an Excel error | 386 | 1 |
| EST-002 | Cost recap — sub-estimate traceability | 17 | 0 |
| EST-003 | Recap provision does not reconcile to the sheet that should support it | 1 | 1 |
| EST-004 | Recap lines with no supporting build-up, and orphaned sub-estimates | 19 | 3 |
| CHN-001 | A superseded working schedule ships alongside the issued TCS schedule | 4 | 1 |
| CHN-002 | TCS schedule — segment continuity and stated lengths | 53 | 0 |
| CHN-003 | Structure chainage — a 'Design' column on an undefined datum | 87 | 1 |
| STR-001 | Structure counts — registers contradict the DPR's own structure table | 2 | 2 |
| STR-002 | Structure sub-estimate — deck area with no priced amount | 5 | 1 |
| NUM-001 | Sub-estimate numbering does not identify a package | 16 | 1 |
| STD-001 | Schedule D — the defined 'Manual' is the two-laning manual | 2 | 1 |
| STD-002 | The priced lane descriptions come from a hidden, superseded six-lane working sheet | 179 | 1 |
| PAV-001 | Design crust is thinner than the contract's stated minimum | 6 | 2 |
| PAV-002 | 640 m of service road is designed flexible where the contract mandates rigid | 1 | 1 |
| PAV-003 | Trial pits are reported outside the project's own extent | 1 | 1 |
| PAV-004 | Drawing title block belongs to a different project | 1 | 1 |

A rule that fires zero findings is a check that passed, not a check that was skipped: `checked`
records how many items it examined. A rule absent from this table was withdrawn after verification
(see `reviews/arithmetic-reviewer-pav-verification.md`).

## Scrutiny index

| # | Severity | Rule | Finding |
|---|---|---|---|
| 1 | Critical | `EST-001` | 912 cells display #REF! across 33 sheets; 386 formulas contain a broken reference |
| 2 | Critical | `EST-004` | Recap line 9A traces to a consolidated register, not the 'Major Bridge' sub-estimate, which prices different structures |
| 3 | Critical | `EST-004` | Recap line 9B traces to a consolidated register, not the 'Minor Bridge' sub-estimate, which prices different structures |
| 4 | Critical | `NUM-001` | 9 sub-estimate numbers are reused for different packages |
| 5 | Critical | `PAV-001` | Main-carriageway BC is designed 40 mm against a contractual minimum of 50 mm |
| 6 | Critical | `STR-001` | Minor bridge count contradicts the DPR's own structure table |
| 7 | Critical | `STR-001` | Major bridge count contradicts the DPR's own structure table |
| 8 | Major | `CHN-003` | Structure register column 'Design Chainage (R5)' uses an undefined datum — 87 of 87 values outside the mainline extent |
| 9 | Major | `EST-003` | Utility-shifting recap provision does not reconcile to its own detail sheet — ₹32.37 crore unexplained |
| 10 | Major | `EST-004` | Recap line 16 is a typed figure with no calculation behind it |
| 11 | Major | `PAV-001` | Rigid main-carriageway GSB is designed below the Schedule B minimum |
| 12 | Major | `PAV-003` | Subgrade investigation is stated to have run from 180+000 to 265+500, outside the project's 116+670 to 172+900 extent |
| 13 | Major | `PAV-004` | Pavement drawing carries a title block for the Pipli–Bhavnagar six-laning project, not this one |
| 14 | Major | `STD-001` | Schedule D defines 'the Manual' as IRC:SP:73 (two-laning) while its annexure mandates IRC:SP:84 (four-laning) |
| 15 | Major | `STD-002` | The priced lane descriptions come from a hidden, superseded six-lane working sheet |
| 16 | Major | `STR-002` | 1 of 5 major bridges has deck area but no cost, with contradicting status entries |
| 17 | Minor | `CHN-001` | Issued TCS schedule covers the full declared extent; a hidden workbook sheet covers a shorter reach under a different code set |
| 18 | Minor | `PAV-002` | 640 m of service road is designed flexible where the contract mandates rigid |

## Verification record (what was withdrawn and why)

Three rules were narrowed, downgraded or withdrawn after independent re-derivation against the source
documents, rather than shipped as found. The full audit is in `reviews/arithmetic-reviewer-pav-verification.md` and
`reviews/domain-review.md`; the withdrawals are listed here because a validator that cannot show
its own false-positive rate is not asking to be trusted.

| Rule | Original claim | What verification found | Outcome |
|---|---|---|---|
| `PAV-005` | Adopted PQC thickness stated as 300 mm and 230 mm in the same report | The two figures sit in different chapters and describe different design cases: p.51 is Ch.7 (main carriageway, Table 9-2 gives 300 mm) and p.80 is Ch.8 (rigid service road, Table 9-4 gives 230 mm). Each matches its own summary table. | **Withdrawn** |
| `PAV-002` | Service road is designed flexible where the contract mandates rigid | Real, but confined to 640 m: the report designs 15,095 m rigid against 640 m flexible, and the priced abstract is predominantly rigid cement concrete. The original wording claimed only the flexible section reached the priced quantities, which the workbook refutes. | **Downgraded Major to Minor, scope corrected** |
| `STD-002` | TCS schedule describes widening a 4-lane road to 6 lanes across 22,666 m | The six-lane wording exists only in a *hidden, superseded* workbook sheet; the issued 126-row schedule carries none, and 76 of its rows describe a four-lane carriageway. | **Kept, reworded** — reported against the issued schedule as the document of record, not as a claim about the priced quantities |
| `CHN-001` | The package prices three different project lengths | A complete 56,230 m issued TCS schedule exists (126 rows, 0 gaps). The shorter 34,723 m reach lives in a hidden working copy. | **Downgraded Critical to Minor, restated** |
| `PAV-001` | The designed crust is below the contract floor | True and kept, but the original text asserted the design was structurally inadequate for the traffic. The 40 mm crust is the report's own IRC:37-2018 design for 75 MSA; the finding is a contract conflict, not an engineering failure. | **Kept Critical, wording corrected** |

Two further engine defects were fixed as a result. `PAV-005`'s rule was removed entirely. And
`STD-002` was found to be checking the *TCS code* column rather than the lane description on the
issued schedule, so its “no six-lane wording” conclusion was vacuous — the issued-PDF parser
captured no description at all. The parser now captures it, and the rule compares descriptions on
both sides: 35 six-lane rows in the hidden sheet against 0 in the issued schedule's 126 rows.

## Full observations

Every observation below is reproduced from `out/observations.json` exactly as the engine emitted it.
Severity, rule, statement, impact, evidence and recommended action are the engine's own fields.

### Observation 1 — `[Critical] EST-001`: 912 cells display #REF! across 33 sheets; 386 formulas contain a broken reference

**Observation:** 912 cells in the cost estimate hold the saved value #REF! across 33 worksheets — this is what Excel's Find All returns. Of those, 386 are formulas whose own text contains a broken reference across 26 sheets; the remainder inherit the error through a cell they reference. Across all error kinds the workbook carries 386 such formulas (#REF! × 386). Every rate, quantity and total downstream of one of these cells cannot be recalculated from the workbook's own inputs. Most affected: MEAS. OF FURNITURE (121), CD Works (66), Normative (43), Mes-SR(Wid) (42), MES Retaining wall (22), MES Light (18).

**Why it matters:** The estimate cannot be independently re-derived. Any figure downstream of a broken cell is unsupported — which defeats the purpose of submitting a machine-readable cost estimate at all.

| Document | Locator | Extracted value | Reference value |
|---|---|---|---|
| `Cost Estimate - Road works (R4) (15.09.2026).xlsx` | sheet 'Normative', cell A12 | formula "=+'RECAP (EPC)'!#REF!" → #REF! |  |
| `Cost Estimate - Road works (R4) (15.09.2026).xlsx` | sheet 'Normative', cell C14 | formula "=+'TCS Schedule'!C65+'TCS Schedule'!#REF!" → #REF! |  |
| `Cost Estimate - Road works (R4) (15.09.2026).xlsx` | sheet 'Normative', cell C16 | formula "=+'TCS Schedule'!#REF!+'TCS Schedule'!C64+'TCS Schedule'!#REF!+'TCS Schedule'!#REF!" → #REF! |  |
| `Cost Estimate - Road works (R4) (15.09.2026).xlsx` | sheet 'Normative', cell C20 | formula "=+('Abs-MCW(Wid)'!#REF!+'Abs-MCW(Wid)'!#REF!+'Abs-MCW(Wid)'!#REF!+'Abs-MCW(Wid)'!#REF!+'Abs-MCW(Wid)'!#REF!)*2/1000" → #REF! |  |
| `Cost Estimate - Road works (R4) (15.09.2026).xlsx` | sheet 'Normative', cell H20 | formula '=+#REF!' → #REF! |  |
| `Cost Estimate - Road works (R4) (15.09.2026).xlsx` | sheet 'Normative', cell A23 | formula "=+'RECAP (EPC)'!#REF!" → #REF! |  |
| `Cost Estimate - Road works (R4) (15.09.2026).xlsx` | 26 sheets | 386 error cells in total | expected 0 |

**Recommended action:** Repair the broken references and reissue the workbook before approval. Require a recalculable file as a submission condition.

*Confidence: high · Status: machine-generated · requires officer review*

### Observation 2 — `[Critical] EST-004`: Recap line 9A traces to a consolidated register, not the 'Major Bridge' sub-estimate, which prices different structures

**Observation:** The recap's line 9A (Sub Estimate No. 9A : Major Bridges) states ₹542,201,717.00 via =Bridge!K39, and that figure does trace correctly to Bridge!K39. But the worksheet named 'Major Bridge' — the sub-estimate for the same item — totals ₹184,947,991.00 instead, a difference of ₹35.73 crore. The two do not price the same structures: the register behind the recap prices 5 major bridges. The same sheet's chainages run 15,428–77,200 m, and none of them fall inside the declared design extent 116,670–172,900 m. So the project cost is supported, but the document that claims to be the sub-estimate for this item supports no recap line at all.

**Why it matters:** ₹35.73 crore of major bridges is priced in one sheet and a different set of structures is priced under the same name in another. A reviewer checking the recap against the sub-estimate finds a gap; a bidder can price to whichever sheet is cheaper and point at the other as the estimate of record. The orphaned sheet also means the structures it prices are unpriced in the project cost.

| Document | Locator | Extracted value | Reference value |
|---|---|---|---|
| `Cost Estimate - Road works (R4) (15.09.2026).xlsx` | sheet 'RECAP (HAM)' cell C11 | ₹542,201,717.00 via =Bridge!K39 |  |
| `Cost Estimate - Road works (R4) (15.09.2026).xlsx` | sheet 'Major Bridge' total row | ₹184,947,991.00 | no formula in the workbook sums to this figure from the recap |
| `Cost Estimate - Road works (R4) (15.09.2026).xlsx` | sheet 'Bridge' cell K39 | ₹542,201,717.00 — where the recap figure actually lives |  |

**Recommended action:** State which sheet is the priced register for these structures, delete or mark the other superseded, and make the recap, the sub-estimate and the BOQ all read from that one register.

*Confidence: high · Status: machine-generated · requires officer review*

### Observation 3 — `[Critical] EST-004`: Recap line 9B traces to a consolidated register, not the 'Minor Bridge' sub-estimate, which prices different structures

**Observation:** The recap's line 9B (Sub Estimate No. 9B : Minor Bridges) states ₹512,699,582.10 via =Bridge!K31, and that figure does trace correctly to Bridge!K31. But the worksheet named 'Minor Bridge' — the sub-estimate for the same item — totals ₹160,044,228.00 instead, a difference of ₹35.27 crore. The two do not price the same structures: the register behind the recap prices 15 minor bridges. The same sheet's chainages run 24,580–72,960 m, and none of them fall inside the declared design extent 116,670–172,900 m. So the project cost is supported, but the document that claims to be the sub-estimate for this item supports no recap line at all.

**Why it matters:** ₹35.27 crore of minor bridges is priced in one sheet and a different set of structures is priced under the same name in another. A reviewer checking the recap against the sub-estimate finds a gap; a bidder can price to whichever sheet is cheaper and point at the other as the estimate of record. The orphaned sheet also means the structures it prices are unpriced in the project cost.

| Document | Locator | Extracted value | Reference value |
|---|---|---|---|
| `Cost Estimate - Road works (R4) (15.09.2026).xlsx` | sheet 'RECAP (HAM)' cell C12 | ₹512,699,582.10 via =Bridge!K31 |  |
| `Cost Estimate - Road works (R4) (15.09.2026).xlsx` | sheet 'Minor Bridge' total row | ₹160,044,228.00 | no formula in the workbook sums to this figure from the recap |
| `Cost Estimate - Road works (R4) (15.09.2026).xlsx` | sheet 'Bridge' cell K31 | ₹512,699,582.10 — where the recap figure actually lives |  |

**Recommended action:** State which sheet is the priced register for these structures, delete or mark the other superseded, and make the recap, the sub-estimate and the BOQ all read from that one register.

*Confidence: high · Status: machine-generated · requires officer review*

### Observation 4 — `[Critical] NUM-001`: 9 sub-estimate numbers are reused for different packages

**Observation:** Across the 48 sheets that declare a sub-estimate, 9 numbers are used for more than one package: No. 1 is used for 'Road Work - Main Carriageway (Reconstruction)' (RECAP (HAM), RECAP (EPC), Abs-MCW(RE), Mes-MCW(RE), Fill Volume Quantity) and 'Road Work - Main Carriageway (Widening)' (Abs-MCW(Wid), Mes-MCW(Wid)); No. 3 is used for 'Toll Plaza & Administrative Building' (Abs-Toll, Mes-Toll) and 'Drain' (Abs-Drain, Mes-Drain) and 'Road Work - Service Road in Widening Stretches' (Abs-SR(Wid), Mes-SR(Wid)); No. 6 is used for 'Reinforced Earth Wall' (Mes-RE Wall) and 'Traffic Signs & Safety Measures' (ABS. OF FURNITURE, MEAS. OF FURNITURE); No. 11 is used for 'Toe Wall' (ABS Toe Wall, MES Toe Wall) and 'Breast Wall' (ABS Breast Wall, MES Breast Wall) and 'Sesa Bridge approach full height Retaining Wall' (MES Sesa Retaining wall); No. 12 is used for 'Retaining Wall' (ABS Retaining, MES Retaining wall) and 'CD Works' (CD Works); No. 13 is used for 'Retaining Wall' (ABS Retaining., MES Retaining wall.) and 'Minor Bridge' (Minor Bridge); No. 14 is used for 'Junction Development' (Abs-Junction, Mes-Junction) and 'Minor Bridge' (Minor Bridge (2)); No. 15 is used for 'Highway Lighting' (Abs-Lighting, Mes-Lighting) and 'Major Bridge' (Major Bridge); No. 17 is used for 'Bus Bay' (Abs-Bus Bay, Mes-Bus Bay) and 'Railway Structures' (Railway Structures) and 'Cost of Utility Shifting (Govt. Utilities)' (UTILITY). Separately, the sheets use a third scheme — the summary uses '9A' and '9B' for major and minor bridges, which appear on no detail sheet at all, while the bridge sub-estimates label themselves No. 15 and No. 13.

**Why it matters:** The sub-estimate number is the only key linking a recap line to the detail that produced it. Where one number means several packages, that link is ambiguous by construction and every cross-reference in the estimate becomes a manual lookup.

| Document | Locator | Extracted value | Reference value |
|---|---|---|---|
| `Cost Estimate - Road works (R4) (15.09.2026).xlsx` | sheets Abs-MCW(RE), Abs-MCW(Wid), Fill Volume Quantity, Mes-MCW(RE), Mes-MCW(Wid), RECAP (EPC), RECAP (HAM) | No. 1 → Road Work - Main Carriageway (Reconstruction) \| Road Work - Main Carriageway (Widening) |  |
| `Cost Estimate - Road works (R4) (15.09.2026).xlsx` | sheets Abs-Drain, Abs-SR(Wid), Abs-Toll, Mes-Drain, Mes-SR(Wid), Mes-Toll | No. 3 → Drain \| Road Work - Service Road in Widening Stretches \| Toll Plaza & Administrative Building |  |
| `Cost Estimate - Road works (R4) (15.09.2026).xlsx` | sheets ABS. OF FURNITURE, MEAS. OF FURNITURE, Mes-RE Wall | No. 6 → Reinforced Earth Wall \| Traffic Signs & Safety Measures |  |
| `Cost Estimate - Road works (R4) (15.09.2026).xlsx` | sheets ABS Breast Wall, ABS Toe Wall, MES Breast Wall, MES Sesa Retaining wall, MES Toe Wall | No. 11 → Breast Wall \| Sesa Bridge approach full height Retaining Wall \| Toe Wall |  |
| `Cost Estimate - Road works (R4) (15.09.2026).xlsx` | sheets ABS Retaining, CD Works, MES Retaining wall | No. 12 → CD Works \| Retaining Wall |  |
| `Cost Estimate - Road works (R4) (15.09.2026).xlsx` | sheets ABS Retaining., MES Retaining wall., Minor Bridge | No. 13 → Minor Bridge \| Retaining Wall |  |

**Recommended action:** Assign one unique number per package and key the recap, the detail sheets and the BOQ to the same register.

*Confidence: high · Status: machine-generated · requires officer review*

### Observation 5 — `[Critical] PAV-001`: Main-carriageway BC is designed 40 mm against a contractual minimum of 50 mm

**Observation:** Schedule B cl.5.3.1 states that pavement layer thicknesses 'shall, however, in no case be less than' the table that follows, and that table sets BC 50 mm for the flexible main carriageway. The Pavement Design Report's Table 9-1 proposes BC 40 mm. The design is therefore below the floor the contract itself sets — BC by 10 mm. The 40 mm crust is the report own IRC:37-2018 design for 75 MSA at CBR 10% (PDF pp.36-37), so this finding does not assert the design is structurally inadequate. It asserts that the design sits below the floor the contract itself sets, and must be reconciled to 50 mm or formally deviated under Schedule D.

**Why it matters:** The pavement as designed does not meet the contract's own minimum, so either the Schedule B table, the design report or the priced cross-sections are wrong. Either way the priced section does not match the contract it is priced against, and the concessionaire inherits the discrepancy while period and one that is not, and it is a defect the concessionaire inherits while carrying the maintenance obligation that makes HAM work.

| Document | Locator | Extracted value | Reference value |
|---|---|---|---|
| `Schedule B (NH-753B).pdf` | page 25, cl.5.3.1 table | BC minimum crust thickness 50 mm | contractual minimum ('shall in no case be less than') |
| `Reports/NH 753B - Pavement Design Report.pdf` | page 88, Table 9-1 (Proposed Flexible Crust, Main Carriageway) | BC 40 mm | Schedule B minimum: BC 50 mm |
| `Typical Cross Sections/TCS Schedule NH-753B (02-09-2026).pdf` | TCS flexible sheets (e.g. sheet 2) | main-carriageway gross section carries the design crust, not the Schedule B minimum | the same thinner crust is drawn and priced |

**Recommended action:** Reconcile the design to the Schedule B minimum (or issue a formal deviation under Schedule D), and correct whichever of the design report, the TCS sheets and the priced quantities carries the non-compliant thickness.

*Confidence: high · Status: machine-generated · requires officer review*

### Observation 6 — `[Critical] STR-001`: Minor bridge count contradicts the DPR's own structure table

**Observation:** The number of minor bridges is given as [11, 15, 26] across the submitted documents: Summary Str. declared count (row 135) = 11; 'Bridge' sheet = 26; Sub-estimate sheet 'Minor Bridge' = 15. The DPR's own structure table (Table 6-8, page 32) states 30 minor bridges in total — 4 retained, 19 reconstructed, 7 new — of which 26 require construction work. 'Bridge' sheet matches the 26 that need building, which is consistent if the 4 retained structures carry no construction cost. The remaining 2 registers — Summary Str. declared count (row 135) (11) and Sub-estimate sheet 'Minor Bridge' (15) — agree with neither figure, so they contradict the DPR. No document states which register governs the priced scope.

**Why it matters:** Structure count drives the cost of the largest single element of the estimate and the scope of the concession. Where the registers disagree and none is marked authoritative, the priced scope depends on which sheet is opened.

| Document | Locator | Extracted value | Reference value |
|---|---|---|---|
| `Cost Estimate - Road works (R4) (15.09.2026).xlsx` | Summary Str. declared count (row 135) | 11 minor bridges |  |
| `Cost Estimate - Road works (R4) (15.09.2026).xlsx` | 'Bridge' sheet | 26 minor bridges |  |
| `Cost Estimate - Road works (R4) (15.09.2026).xlsx` | Sub-estimate sheet 'Minor Bridge' | 15 minor bridges |  |
| `NH 753B Draft DPR (Main Report)-R1.pdf` | page 32, Table 6-8 | 30 minor bridges total (4 retained, 19 reconstructed, 7 new) |  |

**Recommended action:** Publish one structure schedule keyed by structure ID and disposition, and derive the summary, the sub-estimates and the BOQ from it.

*Confidence: high · Status: machine-generated · requires officer review*

### Observation 7 — `[Critical] STR-001`: Major bridge count contradicts the DPR's own structure table

**Observation:** The number of major bridges is given as [2, 5] across the submitted documents: Summary Str. declared count (row 136) = 2; 'Bridge' sheet = 5; Sub-estimate sheet 'Major Bridge' = 5. The DPR's own structure table (Table 6-8, page 32) states 6 major bridges in total — 1 retained, 0 reconstructed, 5 new — of which 5 require construction work. 'Bridge' sheet, Sub-estimate sheet 'Major Bridge' matches the 5 that need building, which is consistent if the 1 retained structure carries no construction cost. The remaining 1 register — Summary Str. declared count (row 136) (2) — agrees with neither figure, so it contradicts the DPR. No document states which register governs the priced scope.

**Why it matters:** Structure count drives the cost of the largest single element of the estimate and the scope of the concession. Where the registers disagree and none is marked authoritative, the priced scope depends on which sheet is opened.

| Document | Locator | Extracted value | Reference value |
|---|---|---|---|
| `Cost Estimate - Road works (R4) (15.09.2026).xlsx` | Summary Str. declared count (row 136) | 2 major bridges |  |
| `Cost Estimate - Road works (R4) (15.09.2026).xlsx` | 'Bridge' sheet | 5 major bridges |  |
| `Cost Estimate - Road works (R4) (15.09.2026).xlsx` | Sub-estimate sheet 'Major Bridge' | 5 major bridges |  |
| `NH 753B Draft DPR (Main Report)-R1.pdf` | page 32, Table 6-8 | 6 major bridges total (1 retained, 0 reconstructed, 5 new) |  |

**Recommended action:** Publish one structure schedule keyed by structure ID and disposition, and derive the summary, the sub-estimates and the BOQ from it.

*Confidence: high · Status: machine-generated · requires officer review*

### Observation 8 — `[Major] CHN-003`: Structure register column 'Design Chainage (R5)' uses an undefined datum — 87 of 87 values outside the mainline extent

**Observation:** In sheet 'Summary Str.' the column headed 'Design Chainage (R5)' carries 87 numeric values ranging 320 to 37,917. The project's declared design extent is 116+670–172+900 (116,670–172,900 m). 87 of 87 values fall outside that range. The header names a route reference (R5) but no document in the pack defines what R5's zero point is, so a reviewer cannot tell whether these are design chainages on a secondary alignment or existing-road chainages mislabelled. The column cannot be joined to the mainline without that definition. A further 17 cells hold text such as '100 A', '400 A', '160 D'.

**Why it matters:** Every structure in the DPR is joined to design drawings, quantities and BOQ lines by its design chainage. Where the register's datum is undefined, no structure in the summary can be matched to its design drawing without manual re-keying — which is exactly the labour this validation is meant to remove.

| Document | Locator | Extracted value | Reference value |
|---|---|---|---|
| `Cost Estimate - Road works (R4) (15.09.2026).xlsx` | sheet 'Summary Str.' column 7 (header row) | header reads 'Design Chainage (R5)' | no definition of 'R5' found in the pack |
| `Cost Estimate - Road works (R4) (15.09.2026).xlsx` | same column, rows 7–128 | range 320 to 37,917; 87/87 outside the mainline extent | design extent 116,670–172,900 m |

**Recommended action:** Define the R5 datum in the document, or relabel the column to the datum it actually uses, and add a true design chainage column populated from the design drawings.

*Confidence: high · Status: machine-generated · requires officer review*

### Observation 9 — `[Major] EST-003`: Utility-shifting recap provision does not reconcile to its own detail sheet — ₹32.37 crore unexplained

**Observation:** The recap's Utility Shifting line is a hardcoded formula '=500000000/1.18' — a fixed ₹500,000,000 before tax, i.e. ₹42.37 crore excluding GST. The same figure appears in the DPR's own cost summary, so it is the intended provision. The UTILITY worksheet that is supposed to itemise it concludes at ₹100,000,000 ('Say : ₹100,000,000'), i.e. ₹10.00 crore. The worksheet itemises 6 utility categories and prices 2 of them; the remaining 4 carry zero: S, S, S, S. The two differ by ₹32.37 crore (4.24×). The provision is typed into the summary rather than linked to the worksheet that computes it, and no worksheet accounts for the balance.

**Why it matters:** ₹32.37 crore of the stated project cost has no supporting workings. Nothing on the record shows what the balance covers, so the figure cannot be checked against measured utility quantities — and a provision with no basis is what a variation claim is priced against after award. This establishes that the detail does not reconcile; it does not by itself show that the provision is wrong, since the DPR lists far more utilities than the worksheet prices.

| Document | Locator | Extracted value | Reference value |
|---|---|---|---|
| `Cost Estimate - Road works (R4) (15.09.2026).xlsx` | sheet 'RECAP (HAM)' cell C28 | formula =500000000/1.18 = ₹423,728,813.56 | UTILITY sheet 'Say :' = ₹100,000,000 |
| `Cost Estimate - Road works (R4) (15.09.2026).xlsx` | sheet 'UTILITY' row 77 | 'Say : ₹100,000,000' |  |
| `NH 753B Draft DPR (Main Report)-R1.pdf` | page 51, Table 10-1 'Utility Shifting Excl GST' | ₹42,37,28,814 — the same figure as the recap |  |

**Recommended action:** Attach agency-wise utility estimates that build the provision up to the stated amount, or link the recap line to the worksheet total and state the basis for the balance.

*Confidence: high · Status: machine-generated · requires officer review*

### Observation 10 — `[Major] EST-004`: Recap line 16 is a typed figure with no calculation behind it

**Observation:** Recap line 16 (Sub Estimate No. 16 : Multi Lane Free Flow Tolling System (L) carries the amount ₹150,000,000.00 as a literal value, not a formula. No worksheet in the workbook computes it, so the estimate cannot show what the figure is made of, and no reviewer can check it against a measured quantity.

**Why it matters:** A lump sum with no build-up is the line most exposed to a variation claim after award: there is nothing on the record to price a change against.

| Document | Locator | Extracted value | Reference value |
|---|---|---|---|
| `Cost Estimate - Road works (R4) (15.09.2026).xlsx` | sheet 'RECAP (HAM)' cell C19 | literal ₹150,000,000.00, no formula | a sub-estimate worksheet total |

**Recommended action:** Attach a build-up for this line, or replace it with a number linked to a worksheet that itemises it.

*Confidence: high · Status: machine-generated · requires officer review*

### Observation 11 — `[Major] PAV-001`: Rigid main-carriageway GSB is designed below the Schedule B minimum

**Observation:** For the rigid main-carriageway sections, Schedule B cl.5.3.1 requires GSB 300 mm, PQC 300 mm 'as per TCS-13'. The Pavement Design Report's Table 9-2 proposes GSB 200 mm, PQC 300 mm. The GSB is the layer that differs: the design adopts the flexible section's 200 mm GSB beneath a rigid pavement the contract specifies at 300 mm.

**Why it matters:** A rigid pavement's support layer is what the slab is designed against; a 100 mm shortfall in GSB changes the analysis the slab thickness rests on. The PQC thickness itself matches the contract, which makes the GSB the single point of departure — easy to miss on a drawing, and expensive to remedy after the sub-base is laid.

| Document | Locator | Extracted value | Reference value |
|---|---|---|---|
| `Schedule B (NH-753B).pdf` | page 25, cl.5.3.1 rigid table | GSB 300 mm, PQC 300 mm | contractual minimum for TCS-13 rigid sections |
| `Reports/NH 753B - Pavement Design Report.pdf` | page 88, Table 9-2 | GSB 200 mm, PQC 300 mm | design value |

**Recommended action:** Adopt the 300 mm GSB the contract specifies for rigid sections, or record a formal deviation with its design justification.

*Confidence: high · Status: machine-generated · requires officer review*

### Observation 12 — `[Major] PAV-003`: Subgrade investigation is stated to have run from 180+000 to 265+500, outside the project's 116+670 to 172+900 extent

**Observation:** The Pavement Design Report states its existing-crust and subgrade investigation was 'measured along the project stretch from Ch. 180+000 to Ch. 265+500'. The project this report belongs to is 116+670 to 172+900 — a different 56.230 km. The report's own Table 6-1 then lists investigation chainages from 124+000 to 174+900, which is neither of those two ranges. Three different extents are therefore in play in one chapter, and the stated range does not intersect the project at all.

**Why it matters:** The subgrade CBR governs the crust thickness, so the design's central input is attributed to ground the project does not cover. Either the sentence is a carry-over from another report or the investigation genuinely happened elsewhere; in both cases a reviewer cannot confirm the pavement was designed against this stretch's subgrade, and the design loses its evidential basis.

| Document | Locator | Extracted value | Reference value |
|---|---|---|---|
| `Reports/NH 753B - Pavement Design Report.pdf` | page 23, §6.1 (existing crust investigation) | 'from Ch. 180+000 to Ch. 265+500' | project extent 116+670 to 172+900 |
| `Reports/NH 753B Draft DPR (Main Report)-R1.pdf` | page 9 | project extent 116+670 to 172+900 | the extent every other input is measured against |
| `Reports/NH 753B - Pavement Design Report.pdf` | page 23/24, Table 6-1 'Existing Crust Thickness' | investigation chainages 124+000 to 174+900 (18 pits) | neither the stated §6.1 range nor the project extent |

**Recommended action:** Correct the stated investigation range, and confirm the subgrade CBR used in the design comes from pits inside the project extent.

*Confidence: high · Status: machine-generated · requires officer review*

### Observation 13 — `[Major] PAV-004`: Pavement drawing carries a title block for the Pipli–Bhavnagar six-laning project, not this one

**Observation:** Page 131 of the Pavement Design Report is a 'Reinforcement Drawing of Rigid Pavement'. Its title block reads 'Preparation of DPR for Widening of Pipli - Bhavnagar-Section: km. 136/025 to 169/328' and names the client's project implementation unit as 'PIU-Bhavnagar', dated 10-09-2026. This report is for NH-753B, GJ/MH Border–Sagbara–Dediapada–Netrang, a 2-lane-to-4-lane project at Ch. 116+670–172+900. A rigid-pavement reinforcement drawing for a different project on a different alignment is bound into it.

**Why it matters:** The reinforcement drawing is the sheet a site engineer would build the rigid sections from. A title block naming another project and another PIU means whoever issued the report did not verify its contents against the works it describes — and it puts every other sheet in the same report under question, which matters because the same report is the sole evidence for the crust design.

| Document | Locator | Extracted value | Reference value |
|---|---|---|---|
| `Reports/NH 753B - Pavement Design Report.pdf` | page 131, title block | 'Preparation of DPR for Widening of Pipli - Bhavnagar-Section: km. 136/025 to 169/328', PIU-Bhavnagar, 10-09-2026 | this report: NH-753B, Ch. 116+670 to 172+900 |
| `Reports/NH 753B Draft DPR (Main Report)-R1.pdf` | page 9 | project extent 116+670 to 172+900 | the works this report is issued for |

**Recommended action:** Replace the sheet with the reinforcement drawing prepared for NH-753B, and check the remaining drawing sheets for the same carry-over.

*Confidence: high · Status: machine-generated · requires officer review*

### Observation 14 — `[Major] STD-001`: Schedule D defines 'the Manual' as IRC:SP:73 (two-laning) while its annexure mandates IRC:SP:84 (four-laning)

**Observation:** Schedule D's operative definitions name IRC:SP:73-2018 — the Manual of Specifications and Standards for Two Laning with Paved Shoulder — as the governing manual ('referred to herein as the Manual'), while the Annexure to the same Schedule mandates IRC:SP:84-2019, the four-laning manual. This is a four-laning project. The deviation clause in the same Schedule is expressed as a deviation from 'the Manual', so which manual is meant changes what counts as a deviation.

**Why it matters:** The document that governs compliance does not identify itself consistently. A design check cannot cite a single governing standard, and a concessionaire can argue deviations against whichever manual suits.

| Document | Locator | Extracted value | Reference value |
|---|---|---|---|
| `Schedule D (NH-753B).pdf` | page 1, definitions clause | IRC:SP:73-2018 'referred to herein as the Manual' | project is 2-lane to 4-lane widening |
| `Schedule D (NH-753B).pdf` | page 2, Annexure | IRC:SP:84-2019 mandated |  |

**Recommended action:** Amend the definition to IRC:SP:84-2019 so the defined term matches the annexure.

*Confidence: high · Status: machine-generated · requires officer review*

### Observation 15 — `[Major] STD-002`: The priced lane descriptions come from a hidden, superseded six-lane working sheet

**Observation:** The workbook sheet named TCS Schedule is hidden and carries 35 rows that mention six lanes, spanning 22,666 m (40.3% of the declared 56,230 m extent); 18 of those rows (17,843 m) are described as 'Widening of the existing 4-lane carriageway to 6-lane carriageway with 10 m wide service roads on both sides in open country section'. The issued TCS Schedule PDF is the document of record, and none of its 126 rows carries six-lane wording — 76 of them describe a four-lane carriageway. The project is the upgradation of an existing 2-lane carriageway to 4 lanes, so the two schedules describe different roads.

**Why it matters:** Two schedules in the same package describe different roads, and the one carrying the six-lane wording is a hidden working copy rather than the issued document. Anyone pricing from the workbook is pricing against a scope that was never advertised, and nothing in the package says which schedule the quantities were measured from.

| Document | Locator | Extracted value | Reference value |
|---|---|---|---|
| `Cost Estimate - Road works (R4) (15.09.2026).xlsx` | sheet TCS Schedule (hidden) row 7 | TCS-1: 'Widening of the existing 4-lane carriageway to 6-lane carriageway with 10 m wide service roads on both sides in open country secti' | superseded working sheet |
| `Cost Estimate - Road works (R4) (15.09.2026).xlsx` | sheet TCS Schedule (hidden) row 10 | TCS-2: 'Six lane VUP approach with full ht RE wall with 10m wide service raod on both side' | six-lane wording in the same hidden sheet |
| `Cost Estimate - Road works (R4) (15.09.2026).xlsx` | sheet TCS Schedule (hidden), 53 rows | 35 of 53 rows mention six lanes, 22,666 m of 34,723 m | superseded working sheet |
| `Typical Cross Sections/TCS Schedule NH-753B (02-09-2026).pdf` | 126 rows, 116+670 to 172+900 | 126 rows; 0 six-lane, 76 four-lane | the issued document of record |

**Recommended action:** Withdraw or align the hidden working sheet, and confirm in writing which schedule the priced quantities were measured from.

*Confidence: high · Status: machine-generated · requires officer review*

### Observation 16 — `[Major] STR-002`: 1 of 5 major bridges has deck area but no cost, with contradicting status entries

**Observation:** In the Major Bridge sub-estimate, row 8 (existing chainage 68350.0) carries a slab area of 2,355 sqm but a blank Amount. Row 8 also carries 'New Construction at Both side' and 'Retained' in the same record, so the sheet states this structure is both new construction and retained. The sheet's Total of ₹184,947,991.00 therefore sums only 4 of 5 structures, while the Total Slab Area of 8,635.5 sqm covers all 5; any unit rate derived from those two totals is computed on inconsistent denominators until this row is resolved.

**Why it matters:** One structure in the register carries a measured area with no priced amount and a contradictory status. Either its cost sits inside a neighbouring line — which then cannot be audited — or it is absent from the sub-estimate. The blank does not by itself prove the project total omits it, so the sheet must say which line carries it.

| Document | Locator | Extracted value | Reference value |
|---|---|---|---|
| `Cost Estimate - Road works (R4) (15.09.2026).xlsx` | sheet 'Major Bridge' rows 5–9 | amounts: 7990000, 6970000, 12075000, BLANK, 157912991 |  |
| `Cost Estimate - Road works (R4) (15.09.2026).xlsx` | sheet 'Major Bridge' row 8 | slab area 2,355 sqm, Amount blank; 'New Construction at Both side' \| 'Retained' |  |
| `Cost Estimate - Road works (R4) (15.09.2026).xlsx` | sheet 'Major Bridge' total row | sum ₹184,947,991.00 over 8,635.5 sqm |  |

**Recommended action:** State the status of each structure in the register, and either price this one or name the line that carries its cost; recompute any unit rate on a consistent set of structures.

*Confidence: high · Status: machine-generated · requires officer review*

### Observation 17 — `[Minor] CHN-001`: Issued TCS schedule covers the full declared extent; a hidden workbook sheet covers a shorter reach under a different code set

**Observation:** The issued TCS Schedule PDF prices 56,230 m (126 rows across 5 pages) — the whole declared extent, in continuous rows with no gap. The live workbook also carries a hidden sheet 'TCS Schedule' pricing 34,723 m for a different span, and it is coded TCS-1 to TCS-6 where the issued schedule runs to TCS-13B. The shorter sheet is 21.51 km short of the issued extent and is not the document of record. The two schedules are therefore not alternative readings of the same length — one supersedes the other, and the workbook still ships both.

**Why it matters:** A reviewer or a bidder opening the workbook can price the works off a superseded 34.72 km schedule while the issued schedule prices 56.23 km, and the differing TCS code sets give no cue that one is stale. The risk is a quantity built on the wrong schedule, not a missing cross-section basis.

| Document | Locator | Extracted value | Reference value |
|---|---|---|---|
| `Typical Cross Sections/TCS Schedule NH-753B (02-09-2026).pdf` | 126 rows across 5 pages | 116+670 to 172+900, codes TCS-1..TCS-7B → 56,230.00 m (56.23 km) |  |
| `Cost Estimate - Road works (R4) (15.09.2026).xlsx` | sheet 'TCS Schedule' rows 7–59 | 53 segments, sum of Length (m) → 34,723.00 m (34.72 km), codes TCS-1..TCS-6 |  |

**Recommended action:** Delete the hidden 'TCS Schedule' sheet from the issued workbook, or mark it superseded in-cell; keep one schedule of record and one TCS code set.

*Confidence: high · Status: machine-generated · requires officer review*

### Observation 18 — `[Minor] PAV-002`: 640 m of service road is designed flexible where the contract mandates rigid

**Observation:** Schedule B cl.5.2.3 is unconditional: 'The pavement for service road/slip roads shall be rigid pavement and designed as per MoRTH circular RW/NH-33044/33/2025-S&R(P&B), Dated 03rd November 2025.' The Pavement Design Report's Table 9-3 then proposes a flexible service road — BC 30 mm, DBM 50 mm, reinforced WMM 180 mm, GSB 200 mm — and the TCS sheets (TCS-9B, 'RS Wall Approach with 5.5m Connecting Road') draw that flexible section. The same report's Table 9-4 does also gives a rigid service-road design, which covers the remaining 15,095 m and matches the priced abstract, so the disagreement is confined to these 640 m.

**Why it matters:** Service roads are a large quantity on a 56 km widening: getting the pavement type wrong changes the cost, the construction method and the maintenance liability across the whole length, and the contract's wording leaves no discretion. Because the report contains both a rigid and a flexible service-road design, the non-compliance reads as an unfinished choice rather than a considered deviation.

| Document | Locator | Extracted value | Reference value |
|---|---|---|---|
| `Schedule B (NH-753B).pdf` | page 25, cl.5.2.3 | 'shall be rigid pavement and designed as per MoRTH circular RW/NH-33044/33/2025-S&R(P&B) dated 03.11.2025' | mandatory, no clause allowing flexible |
| `Reports/NH 753B - Pavement Design Report.pdf` | page 89, Table 9-3 | flexible service road: BC 30, DBM 50, reinforced WMM 180, GSB 200 mm | Table 9-4 in the same report also proposes a rigid service road |
| `Typical Cross Sections/TCS Schedule NH-753B (02-09-2026).pdf` | TCS-9B 'RS Wall Approach with 5.5m Connecting Road' (sheet 2, rows 45-) | flexible connecting-road section drawn and priced | Schedule B requires rigid for service/slip roads |

**Recommended action:** Confirm which service-road pavement type is priced, and either redesign to the rigid section Schedule B mandates or record a formal deviation.

*Confidence: high · Status: machine-generated · requires officer review*
