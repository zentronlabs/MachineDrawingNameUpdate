# Odoo Part Number Stamping — Full Documentation

**Project:** Add matched Odoo part numbers to existing drawing numbers in PDF title blocks  
**Final output:** `D:\Drawing Editor\Output\Stamped_v2`  
**Status:** Complete  
**Prepared:** 2026-10-30

---

## 1. Objective

The drawing PDFs contained an old drawing number in the `DWG NO:` title-block cell. The goal was to add the matching Odoo part number in front of that old number, inside the same cell and on the same text line.

Final format:

```text
20-002-06-001 @ HT-02-03-S5-01
```

The old `Stamped` output used a plain space between the two numbers. The final `Stamped_v2` output uses a space, the `@` symbol, and another space.

### Constraints and decisions

- Keep the existing title-block cell; do not add a separate box.
- Keep both numbers on one line.
- Do not add extra vertical space or a new row.
- Shrink the font only enough to fit inside the existing cell.
- Preserve the old number's separators as they appear in the PDF.
- Correct the Frame-2 page 5 typo from `HT-02-01-S5-02` to `HT-02-03-S5-02`.
- Skip the blank `DWG NO:` cell on S4-19 page 2.
- Keep the original PDFs unchanged.
- Produce a CSV verification report.

---

## 2. Inputs and environment

### Inputs

| Item | Path |
|---|---|
| Original drawings | `D:\Drawing Editor\Drawings` |
| Odoo part list | `D:\Drawing Editor\Odoo Part number lists.xlsx` |
| Renamed working copies | `D:\Drawing Editor\Output` |
| First-stage mapping report | `D:\Drawing Editor\Output\Odoo_Drawing_Mapping.csv` |

The Odoo workbook uses `Sheet1` with 29,151 rows. Column A contains the part number and column B contains the description.

### Environment

| Component | Version / path |
|---|---|
| OS | Windows |
| Shell | PowerShell 5.1 |
| Python | 3.12.10 |
| PyMuPDF | 2.0 |
| MuPDF | 1.28.5 |
| Pillow | 11.0.0 |
| Font | `C:\Windows\Fonts\arial.ttf` |

PyMuPDF was installed because the title-block text is real selectable PDF text, not a scanned image.

---

## 3. Discovery and analysis

### 3.1 PDF inventory

- 11 drawing PDFs.
- 50 total pages.
- 49 drawing-number occurrences in `DWG NO:` cells.
- 1 additional `DWG NO:` cell is blank on S4-19 page 2.

### 3.2 Text properties

The title-block text is selectable `ArialMT` text, approximately 12.18 pt, and black. Because the text is real text, it can be searched, redacted, and replaced without flattening the drawing.

A key discovery was that some old-number spans include leading spaces. The span bounding box is therefore not always the glyph position. The implementation uses the rectangle returned by `page.search_for()` for the actual glyphs.

### 3.3 Title-block cell geometry

| Layout / file | Cell size (pt) | Notes |
|---|---:|---|
| A2 title blocks | 200.88 × 38.94 | Most frame pages |
| A3 title blocks | 200.88 × 38.94 | Several side-sheet pages |
| CO bottom sheet | 190.68 × 38.94 | Tightest horizontal fit |
| DR side cover | 190.92 × 39.36 | Slightly taller cell |
| S3/S4 variant | 196.02 × 37.98 | Slightly shorter cell |

The `DWG NO:` label sits at the top-left of the cell. The combined number was placed on the line below the label, still inside the same cell.

---

## 4. Part-number matching

Each drawing number was matched against the Odoo list. All 11 matches were unique. The renamed working copies use this pattern:

```text
<Odoo part number> <original filename>.pdf
```

Example:

```text
20-002-06-001 HT-02-03-S5-01-Frame-1 v35.pdf
```

Examples of matched descriptions:

| Odoo part | Description excerpt |
|---|---|
| `20-032-09-008` | `BOTTOM PLATE 2 AS PER DWG NO HT-01-G-CO-1_3-08` |
| `20-002-25-002` | `SIDE SHEET-2 AS PER DRG NO HT-02-01-TE-02` |
| `20-009-40-001` | `SHAFT AS PER DRG NO HT-02-03-D-1/1-01` |

The first-stage mapping report is:

```text
D:\Drawing Editor\Output\Odoo_Drawing_Mapping.csv
```

### Complete mapping

| Original drawing file | Odoo part | Old drawing number | Pages | Notes |
|---|---|---|---:|---|
| `HT-01-G-CO-1_3-08 BOTTOM SHEET 3.pdf` | `20-032-09-008` | `HT-01-G-CO-1/3-08` | 1 | Tightest fit, 10.97 pt |
| `HT-02-01-TE-02-SIDE SHEET-2 v39.pdf` | `20-002-25-002` | `HT-02-01-TE-02` | 4 | All pages stamped |
| `HT-02-03-D-1_1-01 SHAFT v29.pdf` | `20-009-40-001` | `HT-02-03-D-1/1-01` | 1 | 11.88 pt |
| `HT-02-03-S5-01-Frame-1 v35.pdf` | `20-002-06-001` | `HT-02-03-S5-01` | 10 | All pages stamped |
| `HT-02-03-S5-02-Frame-2 v36.pdf` | `20-002-06-002` | `HT-02-03-S5-02` | 14 | Page 5 typo corrected |
| `HT-04-02-S1-31  BELT SUPPORT v18.pdf` | `20-004-02-057` | `HT-04-02-S1-31` | 2 | All pages stamped |
| `HT-04-02-S2-10 BELT GUIDE BRACKET-01 v35.pdf` | `20-004-03-010` | `HT-04-02-S2-10` | 4 | All pages stamped |
| `HT-04-02-S3-029 Belt guide bracket-2 v75.pdf` | `20-004-04-029` | `HT-04-02-S3-029` | 4 | 11.88 pt |
| `HT-04-02-S4-19 Side chute brt 1 v35.pdf` | `20-004-05-019` | `HT-04-02-S4-19` | 2 | Page 2 blank cell skipped |
| `HT-04-02-SI-18-Shaft Support Bracket v18.pdf` | `20-004-01-017` | `HT-04-02-SI-18` | 7 | All pages stamped |
| `HT-W-02-DR-57_Side cover-2 v2.pdf` | `20-008-13-047` | `HT-W-02-DR-57` | 1 | 12.13 pt |

**Total:** 50 pages, 49 stamped occurrences, 1 skipped blank cell.

---

## 5. Implementation

### 5.1 Main approach

The final stamping script is preserved at:

```text
D:\Drawing Editor\docs\scripts\stamp_pdfs.py
```

For each page:

1. Find the `DWG NO:` label.
2. Find the surrounding title-block cell from the PDF line art.
3. Find the old drawing number inside that cell.
4. Redact only the old number glyphs.
5. Insert the combined line with Arial as real searchable text.
6. Verify the inserted text stays inside the cell.

### 5.2 Preserving the drawing

Redaction was performed with these PyMuPDF settings:

```python
page.add_redact_annot(old_rect, fill=None)
page.apply_redactions(
    images=pymupdf.PDF_REDACT_IMAGE_NONE,
    graphics=pymupdf.PDF_REDACT_LINE_ART_NONE,
    text=pymupdf.PDF_REDACT_TEXT_REMOVE,
)
```

This removes the old text while preserving the drawing line art and images.

### 5.3 Searchable text and the Arial soft-hyphen issue

Inserting Arial with the default PyMuPDF settings produced extracted text with soft hyphens and non-breaking spaces:

```text
20­002­06­001 HT­02­03­S5­01
```

That made the inserted text unsearchable as a normal part number. The fix was to insert with `set_simple=1`:

```python
page.insert_text(
    (x, baseline),
    new_line,
    fontname="Arial",
    fontfile=r"C:\Windows\Fonts\arial.ttf",
    fontsize=size,
    color=(0, 0, 0),
    set_simple=1,
)
```

The resulting text extracts and searches normally:

```text
20-002-06-001 @ HT-02-03-S5-01
```

### 5.4 Fit-to-cell calculation

For each occurrence:

- Available width = cell width minus a 2 pt margin on each side.
- Start at the original span font size.
- If the combined line is too wide, reduce the font size proportionally.
- Center the line horizontally in the cell.
- Place it vertically below the `DWG NO:` label, centered in the remaining cell height.

Simplified logic:

```python
size = base_size if base_width <= available_width else base_size * available_width / base_width
x = cell.x0 + (cell.width - text_width) / 2
baseline = area_top + (area_height - text_height) / 2 + font.ascender * size
```

This is why most pages remain at 12.18 pt and only the tight cells shrink slightly.

### 5.5 Typo correction

The Frame-2 page 5 occurrence was:

```text
HT-02-01-S5-02
```

It was replaced with:

```text
20-002-06-002 @ HT-02-03-S5-02
```

No other typo was found.

### 5.6 Blank cell handling

S4-19 page 2 has a `DWG NO:` label but no old drawing number. It was left blank and marked as `SKIPPED` in the report.

---

## 6. Execution history

### 6.1 v1 — plain space separator

Output folder:

```text
D:\Drawing Editor\Output\Stamped
```

Format:

```text
20-002-06-001 HT-02-03-S5-01
```

Result:

- 49 occurrences stamped.
- 1 blank cell skipped.
- Font sizes used: 11.87, 11.88, 12.18 pt.
- Report: `D:\Drawing Editor\Output\Stamped\Odoo_Stamping_Report.csv`

### 6.2 v2 — final ` @ ` separator

Output folder:

```text
D:\Drawing Editor\Output\Stamped_v2
```

Format:

```text
20-002-06-001 @ HT-02-03-S5-01
```

Result:

- 49 occurrences stamped.
- 1 blank cell skipped.
- Font sizes used: 10.97, 11.88, 12.13, 12.18 pt.
- Report: `D:\Drawing Editor\Output\Stamped_v2\Odoo_Stamping_Report.csv`

Font-size distribution in v2:

| Font size | Occurrences |
|---:|---:|
| 12.18 pt | 41 |
| 11.88 pt | 6 |
| 12.13 pt | 1 |
| 10.97 pt | 1 |

The `Stamped` v1 folder was left untouched.

---

## 7. Verification results

The final v2 output was checked independently after saving.

### Report status

| Status | Count |
|---|---:|
| `OK` | 49 |
| `SKIPPED` | 1 |
| **Total** | **50** |

### Checks performed

- New line is present and searchable in every stamped cell.
- New line stays fully inside the `DWG NO:` cell.
- New line does not overlap the `DWG NO:` label.
- No standalone old number remains in the cell.
- Frame-2 page 5 typo is gone.
- `DWG NO:` label remains intact.
- Page count is unchanged for every PDF.
- Page dimensions are unchanged.
- Drawing line-art counts are unchanged on all 50 pages.
- Image counts are unchanged on all 50 pages.
- The 11 renamed source files still hash-match the original drawings.
- The original `Stamped` folder and original drawings were not modified.

**Result:** 0 content issues and 0 structural issues.

---

## 8. Documentation images

The red outline marks the changed text or the skipped cell.

### Figure 1 — Before stamping

![Before stamping](images/01_before_s5-01.png)

### Figure 2 — v1 with plain-space separator

![v1 plain-space separator](images/02_after_plain_s5-01.png)

### Figure 3 — Final v2 with ` @ ` separator

![Final v2 with @ separator](images/03_after_at_s5-01.png)

### Figure 4 — Frame-2 page 5 typo corrected

![Frame-2 page 5 typo corrected](images/04_typo_frame2_p5.png)

### Figure 5 — S4-19 page 2 blank `DWG NO:` cell skipped

![S4-19 page 2 blank DWG NO cell](images/05_blank_s4-19_p2.png)

### Figure 6 — Tightest fit, CO bottom sheet at 10.97 pt

![Tightest fit on CO bottom sheet](images/06_tightest_co_at.png)

---

## 9. Artifacts

| Artifact | Path |
|---|---|
| Original drawings | `D:\Drawing Editor\Drawings` |
| Odoo part list | `D:\Drawing Editor\Odoo Part number lists.xlsx` |
| Renamed working copies | `D:\Drawing Editor\Output` |
| First-stage mapping report | `D:\Drawing Editor\Output\Odoo_Drawing_Mapping.csv` |
| v1 stamped PDFs | `D:\Drawing Editor\Output\Stamped` |
| v1 report | `D:\Drawing Editor\Output\Stamped\Odoo_Stamping_Report.csv` |
| Final stamped PDFs | `D:\Drawing Editor\Output\Stamped_v2` |
| Final report | `D:\Drawing Editor\Output\Stamped_v2\Odoo_Stamping_Report.csv` |
| Final stamping script | `D:\Drawing Editor\docs\scripts\stamp_pdfs.py` |
| Documentation images | `D:\Drawing Editor\docs\images` |
| Task log | `D:\Drawing Editor\docs\task.md` |

---

## 10. Reproduction

### Dependencies

```powershell
pip install pymupdf pillow
```

### Run the final v2 stamping script

The script expects the 11 renamed PDFs to exist in `D:\Drawing Editor\Output` and writes to `D:\Drawing Editor\Output\Stamped_v2`.

```powershell
python "D:\Drawing Editor\docs\scripts\stamp_pdfs.py"
```

### Recreate the v1 plain-space version

Change these two lines in the script:

```python
OUTDIR = os.path.join(BASE, "Stamped")
new_line = part + " " + old_display
```

The final v2 script uses:

```python
OUTDIR = os.path.join(BASE, "Stamped_v2")
new_line = part + " @ " + old_display
```

---

## 11. Challenges and solutions

| Challenge | Solution |
|---|---|
| Old-number spans include leading spaces | Used `page.search_for()` glyph rectangles instead of span bounding boxes |
| Redacting the whole span could remove part of the `DWG NO:` label | Redacted only the glyph rectangle of the old number |
| Arial insertion produced soft hyphens and non-breaking spaces | Used `set_simple=1` to keep text searchable |
| Tight cells could overflow with ` @ ` | Reduced font size only where needed; minimum was 10.97 pt |
| Frame-2 page 5 had the wrong old number | Replaced it with the correct drawing number |
| S4-19 page 2 had no drawing number | Left the blank cell untouched and marked it `SKIPPED` |
| Need to preserve drawing line art and images | Used redaction flags that keep graphics and images intact |

---

## 12. Assumptions and limitations

- Only the 11 matched PDFs were processed.
- The process assumes the `DWG NO:` text is selectable PDF text. Scanned/image-only PDFs would need OCR first.
- The blank S4-19 page 2 cell was intentionally not filled because there was no old drawing number to prefix.
- The inserted text is real text, not an image.
- The original drawings and the v1 `Stamped` folder were preserved.

---

## 13. Task log

See:

```text
D:\Drawing Editor\docs\task.md
```

for the chronological checklist of all planning, analysis, implementation, verification, and documentation work.
