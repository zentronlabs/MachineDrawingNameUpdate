# Drawing Tool Output Structure Specification

**Date:** 17 November 2026

## Purpose

This specification defines the new output layout. PDF/DXF classification, Excel matching, PDF stamping, verification, and DXF matching remain unchanged unless stated below.

## Inputs

The tool accepts a drawings folder or ZIP, an Odoo mapping workbook, and a selected output path. It creates `<selected path>/Output` and never changes the source drawings.

ZIP entries are safely extracted, with trailing spaces/dots removed from Windows path components. Traversal and absolute entries are rejected.

## Output layout

```
Output/
├── report.csv
├── duplicates_report.csv
├── Already Having Odoo Numbers/<full source tree>
├── Newly Added Odoo Numbers/<full source tree>
├── Under Review/
│   ├── mismatch in drawing number/<full source tree>
│   └── not found in excel/<full source tree>
└── Other Files/<flat: every non-PDF, non-CAD file>
```

The source tree is mirrored in all five category trees, including empty directories. Folders named `old files` are case-insensitively excluded with their complete subtrees. A single ZIP/folder root such as `PART DRAWINGS` is not repeated; multiple top-level roots are preserved.

No `duplicates/old` or `duplicates/new` directories are created. Existing output files are not deleted or overwritten; filename collisions receive a numeric suffix.

## Processing flow

1. Validate the inputs and load all Excel sheets/cells into the old-number-to-Odoo mapping.
2. Prepare a folder source directly, or safely extract a ZIP to a temporary directory.
3. Walk the source, skipping `old files` and the generated `Output` directory. Every remaining file is carried into the output.
4. Classify PDFs using the existing filename/title-block and Excel logic.
5. Rename, stamp, and verify newly added PDFs; copy already-Odoo and review PDFs unchanged.
6. Match each CAD file (`.dxf`, `.dwg`, `.step`, `.stp`) to its PDF using the existing current-folder/parent search. CAD files are never stamped or duplicate-checked.
7. Copy every remaining file (any other extension) unchanged into the flat `Other Files` folder. These files are not matched by name and keep their original filenames; name collisions receive a numeric suffix.
8. Write every file to its category and mirrored directory.
9. Create `report.csv` and the report-only `duplicates_report.csv`.

## Reports

`report.csv` is the only classification report. Its paths are relative to `Output`. Every file present in the source is listed with its real classification and output path. Files copied without matching use `classification=other` and the note `Copied without drawing-number matching`. The `ignored` classification is reserved for files inside an `old files` folder; those rows have a blank output path and the note `Excluded: inside old files folder`.

`duplicates_report.csv` does not move files. Duplicate checks are scoped to PDFs directly in the same source directory:

- Newly Added PDFs are grouped by the internal `DWG NO` drawing number read from the PDF (the same number classification used), falling back to a filename number only when the internal number is empty. The filename fallback keeps `_` and `.` as part of the number and must match a known Excel old number.
- Already-Odoo PDFs are grouped by repeated Odoo number in the filename.
- Under Review PDFs and DXFs are excluded.
- One row is written for every file in a repeated group, with number type, number, count, category, source path, and output path.

Parts that share an assembly prefix are not duplicates: `HT-02-03-D-1_1-02` and `HT-02-03-D-1_1-05` are separate drawings.

Different versions do not go to review; they remain in their normal category and are only listed in the duplicate report.

## Interface

The clean-start option is removed. The CLI and GUI show the generated output and report locations. Dry-run remains available.

## Progress and activity log

Progress is reported by phase: Excel loading, ZIP extraction, file collection, PDF classification (20–50%), PDF writing/stamping/verifying (50–75%), CAD matching (75–90%), copying other files (90–95%), and report writing. ZIP extraction reports entry counts and byte totals. PDF processing reports the current page while reading, stamping, and verifying. The GUI smoothly approaches each real progress value, coalesces queued updates, displays phase/current file/page information and elapsed time, and uses an indeterminate animation only if no event arrives for more than three seconds. Cancellation is checked between ZIP entries, PDF pages, and output records; an unfinished temporary PDF is deleted and the source remains untouched. Minimize/restore does not discard queued work or progress.

The activity log records phase changes, periodic ZIP extraction totals, and one line per processed file. Page-level detail remains in the status area rather than flooding the log.
