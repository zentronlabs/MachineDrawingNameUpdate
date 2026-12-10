# PDF/DXF Drawing Tool - Task Plan

Spec: `docs/SPEC_OUTPUT_STRUCTURE_2026-11-17.md`

## Chunk 1 - Core Rules and Internal PDF

- [x] Create project package structure.
- [x] Add `models.py` for classifications and records.
- [x] Add `excel_map.py` for Odoo-to-old-number extraction.
- [x] Add `filename_rules.py` for normalization and output naming.
- [x] Add robust PDF internal old-number reading.
- [x] Add tests for internal PDF old-number extraction.

## Chunk 2 - Classification and Pipeline

- [x] Accept ZIP or folder source.
- [x] Normalize ZIP names with trailing spaces/dots so Windows can extract them safely.
- [x] Reject real ZIP path traversal and absolute entries.
- [x] Classify PDF first using title-block old number.
- [x] Validate all pages of a PDF agree on one old number.
- [x] Treat blank or multi-old-number pages as mismatch.
- [x] Split `under review` into `not found in excel` and `mismatch in drawing number`.
- [x] Classify DXF from matching PDF, not DXF text.
- [x] Search DXF matches from its current folder upward through parent folders.
- [x] Store matched DXFs in their own original mirrored folder.
- [x] Route DXFs with existing Odoo names to `already having odoo`.
- [x] Match DXFs from PDF internal old numbers despite trailing filename text.
- [x] Use DXF/PDF version tokens to select the corresponding PDF when needed.
- [x] Match DXFs to under-review PDFs by filename when the internal number is unusable.

## Chunk 3 - Duplicates and Reports

- [x] Build one global report under the new `Output` folder.
- [x] Build report-only `duplicates_report.csv`.
- [x] Check repeated old numbers for Newly Added PDFs in the same folder.
- [x] Check repeated Odoo numbers for Already-Odoo PDFs in the same folder.
- [x] Exclude Under Review PDFs and DXFs from duplicate reporting.
- [x] Remove duplicate routing and all `duplicates/old|new` folders.

## Chunk 4 - GUI and Packaging

- [x] Build modern card-style GUI.
- [x] Add source/Excel/output pickers.
- [x] Remove clean-start; retain dry-run.
- [x] Add live progress and log.
- [x] Build Windows EXE with PyInstaller.

## Chunk 5 - Validation

- [x] Run unit/integration tests.
- [x] Run dry-run against `PART DRAWINGS.zip`.
- [x] Run limited real PDF/DXF sample.
- [x] Confirm PDF stamp text and DXF naming.
- [x] Verify stamped PDFs retain text and pixels outside DWG NO cells.
- [x] Update final counts and known limitations.

## Final Validation Results

- Unit/integration tests: 35 passed.
- Progress events: phase-weighted updates, ZIP entry/byte updates, and PDF page callbacks are covered by tests.
- Activity log: periodic ZIP extraction totals and per-file processing messages are emitted.
- GUI progress scheduler: coalesced queue updates, smooth determinate glide, stable indeterminate fallback, and minimize/restore buffering implemented.
- Real run (`PART DRAWINGS.zip`, `Odoo Part number listsold.xlsx`): 1,745 output, 336 under review, 505 already Odoo, 23 ignored, 0 errors.
- ZIP with trailing-space folder names (`PART DRAWINGS (1).zip`): 1,567 processed, 1,149 output, 207 under review, 211 already Odoo, 7 ignored, 0 errors.
- Traditional Excel dry-run: 1,745 output, 336 under review, 505 already Odoo, 23 ignored, 0 errors.
- Content verification: no false "text changed outside DWG NO cells" findings after normalizing word numbering.
- Already-Odoo PDFs report their real internal `DWG NO`, never a title-block date or dimension.
- DXFs with an under-review companion PDF follow it to the correct review subfolder: 55 fewer "No matching PDF found for DXF".
- Real PDF sample: PDF title-block number was read internally and stamped successfully.
- Real PDF/DXF pair sample: DXF followed the PDF Odoo rename and remained internally unchanged.
- Parent-folder DXF test: matched PDF metadata from a parent folder and stored the renamed DXF in its original child folder.
- Already-Odoo PDF association test: matched a DXF using the PDF internal old number and added only the PDF Odoo prefix.
- GUI: modern card-style interface imports and launches successfully.
- All-files handling: 2,609 files processed (982 PDF, 1,604 DXF, 19 STEP, 3 XLSX, 1 DWG); 1,689 output, 270 under review, 521 already Odoo, 3 other, 126 ignored (`old files` only), 0 errors; every reported output path exists on disk.
- Other files: non-PDF, non-CAD files are copied unchanged into the flat `Output\Other Files` folder with `classification=other`; the 3 XLSX landed there and no subfolders were created.
- Other files: STEP/DWG matched like DXF; every other extension is copied unchanged into the flat `Other Files` folder.
- Duplicates: grouped by the internal `DWG NO` number; real run now reports 2 genuine groups / 4 rows (`HT-02-03-D-01-053` v7 vs v9, `HT-02-1.1-SI-12A` v54 vs unversioned) instead of 6 groups / 28 rows. `HT-02-03-D-1_1-02` and `_1-05` are no longer treated as duplicates.
- EXE: rebuilt as a onedir package at `dist\DrawingRenameTool\DrawingRenameTool.exe`; GUI startup verified.
- Distribution: `dist\DrawingRenameTool-windows.zip` (copy the whole folder, not only the EXE).
