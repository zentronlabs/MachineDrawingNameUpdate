# Task Log — Odoo Part Number Stamping

**Status:** Complete  
**Final output:** `D:\Drawing Editor\Output\Stamped_v2`  
**Last updated:** 2026-10-30

---

## 1. Planning

- [x] Clarify the objective: add matched Odoo part numbers in front of the existing old drawing numbers.
- [x] Confirm the text must stay inside the existing `DWG NO:` title-block cell.
- [x] Confirm the two numbers must remain on one line.
- [x] Confirm no new row, box, or extra vertical space should be added.
- [x] Decide to shrink the font only when necessary to fit the cell.
- [x] Decide to preserve old-number separators exactly as they appear in each PDF.
- [x] Decide to correct the Frame-2 page 5 typo.
- [x] Decide to create CSV reports for verification.
- [x] Decide to keep the original drawings unchanged.
- [x] Decide the final separator format: `odoo_part @ old_drawing_number`.
- [x] Decide to keep the v1 plain-space output and create a separate v2 `@` output folder.

---

## 2. Input discovery

- [x] Located the source drawings in `D:\Drawing Editor\Drawings`.
- [x] Located the Odoo workbook at `D:\Drawing Editor\Odoo Part number lists.xlsx`.
- [x] Confirmed the Odoo workbook uses `Sheet1` with 29,151 rows.
- [x] Confirmed column A contains Odoo part numbers.
- [x] Confirmed column B contains descriptions.
- [x] Counted 11 source PDFs.
- [x] Counted 50 total drawing pages.

---

## 3. Analysis

- [x] Confirmed the title-block text is selectable `ArialMT` text, not a scanned image.
- [x] Confirmed the original text is approximately 12.18 pt and black.
- [x] Located the `DWG NO:` label in every title block.
- [x] Measured the title-block cells from PDF line art.
- [x] Confirmed the A2 cell size is about 200.88 × 38.94 pt.
- [x] Confirmed the A3 cell size is about 200.88 × 38.94 pt.
- [x] Confirmed the CO bottom-sheet cell is about 190.68 × 38.94 pt.
- [x] Confirmed the DR side-cover cell is about 190.92 × 39.36 pt.
- [x] Confirmed the S3/S4 cell variant is about 196.02 × 37.98 pt.
- [x] Found that some old-number spans include leading spaces.
- [x] Decided to use `page.search_for()` glyph rectangles instead of span bounding boxes.
- [x] Counted 49 drawing-number occurrences.
- [x] Found one blank `DWG NO:` cell on S4-19 page 2.
- [x] Found one typo on Frame-2 page 5: `HT-02-01-S5-02`.
- [x] Confirmed the correct Frame-2 number is `HT-02-03-S5-02`.

---

## 4. Part-number matching

- [x] Extracted the drawing number from each PDF.
- [x] Searched the Odoo part list for each drawing number.
- [x] Verified all 11 matches were unique.
- [x] Created renamed working copies in `D:\Drawing Editor\Output`.
- [x] Used the filename pattern `<Odoo part> <original filename>.pdf`.
- [x] Created `D:\Drawing Editor\Output\Odoo_Drawing_Mapping.csv`.
- [x] Verified the renamed copies hash-match the original drawings.
- [x] Verified the mapping report contains 11 rows.

### Matched files

- [x] `HT-01-G-CO-1_3-08 BOTTOM SHEET 3.pdf` → `20-032-09-008`
- [x] `HT-02-01-TE-02-SIDE SHEET-2 v39.pdf` → `20-002-25-002`
- [x] `HT-02-03-D-1_1-01 SHAFT v29.pdf` → `20-009-40-001`
- [x] `HT-02-03-S5-01-Frame-1 v35.pdf` → `20-002-06-001`
- [x] `HT-02-03-S5-02-Frame-2 v36.pdf` → `20-002-06-002`
- [x] `HT-04-02-S1-31  BELT SUPPORT v18.pdf` → `20-004-02-057`
- [x] `HT-04-02-S2-10 BELT GUIDE BRACKET-01 v35.pdf` → `20-004-03-010`
- [x] `HT-04-02-S3-029 Belt guide bracket-2 v75.pdf` → `20-004-04-029`
- [x] `HT-04-02-S4-19 Side chute brt 1 v35.pdf` → `20-004-05-019`
- [x] `HT-04-02-SI-18-Shaft Support Bracket v18.pdf` → `20-004-01-017`
- [x] `HT-W-02-DR-57_Side cover-2 v2.pdf` → `20-008-13-047`

---

## 5. Implementation — v1 plain-space version

- [x] Installed PyMuPDF.
- [x] Confirmed PyMuPDF 2.0 / MuPDF 1.28.5.
- [x] Wrote the first stamping script.
- [x] Located each `DWG NO:` cell from PDF line art.
- [x] Located the old drawing number inside each cell.
- [x] Redacted the old number while preserving line art and images.
- [x] Inserted the combined line with Arial.
- [x] Used `set_simple=1` to keep inserted text searchable.
- [x] Fitted each line inside the cell by shrinking only when needed.
- [x] Saved v1 output to `D:\Drawing Editor\Output\Stamped`.
- [x] Created v1 report `Odoo_Stamping_Report.csv`.
- [x] Processed 49 occurrences.
- [x] Skipped the blank S4-19 page 2 cell.

### v1 format

```text
20-002-06-001 HT-02-03-S5-01
```

### v1 font sizes

- 11.87 pt
- 11.88 pt
- 12.18 pt

---

## 6. Implementation — v2 final ` @ ` version

- [x] Updated the separator to `part @ old_number`.
- [x] Kept the same title-block cell and one-line layout.
- [x] Re-ran all 11 PDFs.
- [x] Saved v2 output to `D:\Drawing Editor\Output\Stamped_v2`.
- [x] Created v2 report `Odoo_Stamping_Report.csv`.
- [x] Processed 49 occurrences.
- [x] Skipped the blank S4-19 page 2 cell.
- [x] Corrected the Frame-2 page 5 typo.
- [x] Did not modify the existing `Stamped` v1 folder.
- [x] Did not modify the original drawings or renamed source PDFs.

### v2 format

```text
20-002-06-001 @ HT-02-03-S5-01
```

### v2 font sizes

| Font size | Occurrences |
|---:|---:|
| 12.18 pt | 41 |
| 11.88 pt | 6 |
| 12.13 pt | 1 |
| 10.97 pt | 1 |

---

## 7. Verification

### Report verification

- [x] Total report rows: 50.
- [x] `OK` rows: 49.
- [x] `SKIPPED` rows: 1.
- [x] Typo corrections recorded: 1.
- [x] No errors reported by the stamping script.

### Content verification

- [x] New line is present in every stamped cell.
- [x] New line is searchable as normal text.
- [x] New line stays fully inside the `DWG NO:` cell.
- [x] New line does not overlap the `DWG NO:` label.
- [x] No standalone old number remains.
- [x] Frame-2 page 5 typo is gone.
- [x] `DWG NO:` label remains intact.
- [x] Blank S4-19 page 2 cell remains blank.

### Structural verification

- [x] Page count unchanged for every PDF.
- [x] Page dimensions unchanged for every page.
- [x] Drawing line-art count unchanged on all 50 pages.
- [x] Image count unchanged on all 50 pages.
- [x] Renamed source files hash-match the original drawings.
- [x] Original drawings unchanged.
- [x] v1 `Stamped` folder preserved.

### Independent check result

- [x] 0 content issues.
- [x] 0 structural issues.

---

## 8. Documentation

- [x] Created `D:\Drawing Editor\docs`.
- [x] Created `D:\Drawing Editor\docs\images`.
- [x] Created `D:\Drawing Editor\docs\scripts`.
- [x] Copied the final stamping script to `docs\scripts\stamp_pdfs.py`.
- [x] Generated before/after title-block images.
- [x] Generated the Frame-2 page 5 typo-correction image.
- [x] Generated the S4-19 page 2 blank-cell image.
- [x] Generated the tightest-fit CO image.
- [x] Added red highlights to the documentation images.
- [x] Wrote `D:\Drawing Editor\docs\DOCUMENTATION.md`.
- [x] Wrote this `task.md`.
- [x] Verify all Markdown image links resolve.
- [x] Verify documented counts against the final CSV report.

---

## 9. Final outputs

| Output | Path |
|---|---|
| Final stamped PDFs | `D:\Drawing Editor\Output\Stamped_v2` |
| Final verification report | `D:\Drawing Editor\Output\Stamped_v2\Odoo_Stamping_Report.csv` |
| v1 stamped PDFs | `D:\Drawing Editor\Output\Stamped` |
| v1 report | `D:\Drawing Editor\Output\Stamped\Odoo_Stamping_Report.csv` |
| Mapping report | `D:\Drawing Editor\Output\Odoo_Drawing_Mapping.csv` |
| Main documentation | `D:\Drawing Editor\docs\DOCUMENTATION.md` |
| Task log | `D:\Drawing Editor\docs\task.md` |
| Final script | `D:\Drawing Editor\docs\scripts\stamp_pdfs.py` |
| Documentation images | `D:\Drawing Editor\docs\images` |

---

## 10. Final status

- [x] All 11 drawings processed.
- [x] 49 occurrences stamped in the final `@` format.
- [x] 1 blank cell correctly skipped.
- [x] 1 typo corrected.
- [x] Documentation and task log complete.
