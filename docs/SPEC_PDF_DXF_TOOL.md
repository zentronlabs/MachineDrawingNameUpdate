# PDF/DXF Drawing Rename and Stamp Tool - Specification

> **Output layout superseded:** see `SPEC_OUTPUT_STRUCTURE_2026-11-17.md` for the current output and report specification.

## 1. Purpose

Build a Windows GUI/EXE tool that processes a drawing ZIP (or extracted folder) and an Odoo Excel list. The tool classifies every PDF and DXF into one of three folders, renames matched drawings, and stamps the Odoo drawing number into the title block where possible.

## 2. Inputs

The GUI asks for:

1. Drawings path - a `.zip` file or an already-extracted folder.
2. Odoo Excel path - workbook containing Odoo part numbers and descriptions.
3. Output root - chosen on every run.

Defaults:

- Clean start: enabled. The chosen output root is cleared before processing.
- Source files are never modified.
- Non-PDF/DXF files are ignored and are not copied.

ZIP extraction rules:

- Reject real path traversal (`..`), drive letters, and absolute entries.
- Normalize each path component by stripping trailing spaces and dots, because Windows removes them on disk. A folder named `RETURNLINE CONVEYOR ` is therefore extracted as `RETURNLINE CONVEYOR`.
- Create directory entries as directories and copy file entries byte-for-byte.
- Do not use the raw ZIP name for the safety check after extraction, because Windows can return a `\\?\`-prefixed path for such names and cause false "unsafe entry" errors.

## 3. Excel Mapping

Traditional mapping workbook uses one sheet named `Sheet1`:

- Column A: Odoo part number, for example `20-002-06-001`.
- Column B: description containing the old drawing number after a phrase such as `AS PER DRG NO HT-02-03-S5-01`.

Some BOM Reports use a non-tabular layout where a single cell contains both the Odoo part number and the old drawing reference. For example:

```text
[20-002-02-001] FRAME 1 AS PER DRG NO HT-02-03-S1-01
```

The mapper must therefore support both formats:

- Read all sheets, not depend on sheet names.
- Scan all non-empty cells of every row; do not rely on fixed column positions.
- Extract old drawing numbers from phrases such as `AS PER DRG NO`, `AS PER DRAWING NO`, and `AS PER PART NO`.
- Normalize spaces around hyphens and also treat `_` and `/` as equivalent hyphen separators.
- Pair an old number with Odoo part numbers found in the same cell when available; otherwise pair it with Odoo part numbers found elsewhere in the same row.
- Build `old drawing number -> set(Odoo part number)`.
- Treat multiple different Odoo numbers for one old drawing number as ambiguous.
- Ignore rows without a usable Odoo part number.

## 4. Matching Rules

Matching is PDF-content driven.

### 4.1 Internal PDF old number

For every PDF, the tool must read the `DWG NO:` title-block cells on every page. The old drawing number stored there is the authoritative number used for classification and stamping.

Rules:

- A PDF may have one or many pages.
- Every readable `DWG NO:` cell must contain the same old drawing number.
- A blank cell is not acceptable.
- Multiple old numbers within the same PDF are not acceptable.
- A PDF with no readable old number is not acceptable.

### 4.2 Excel match

When the internal PDF old number is found in the Excel mapping:

- If the old number maps to exactly one Odoo part number, it can proceed.
- If the old number maps to multiple Odoo part numbers, the drawing goes to `under review/mismatch in drawing number/`.

### 4.3 Filename agreement

The filename must agree with the internal PDF old number.

Rules:

- The old drawing number inside the PDF is the source of truth.
- If the filename has a matching old number, the PDF is output-ready.
- If the filename has no detectable old number or a different old number, the PDF goes to `under review/mismatch in drawing number/`.

### 4.4 Already having Odoo

If the filename already contains an Odoo part number pattern, the file is classified as:

```text
already having odoo
```

Action:

- Copy the file unchanged.
- Do not stamp or verify further.
- A matching DXF follows the same classification.

### 4.5 Output

Final file name for a PDF:

```text
<Odoo part number> <original file name>
```

Inside a PDF, the replacement text is:

```text
<Odoo part number> @ <old drawing number>
```

No extra line or comment is added.

## 5. DXF Handling

DXFs are not processed internally.

Rules:

- Do not search DXF text.
- For every DXF, search for a matching PDF in this order: the DXF's current source folder, then its parent folder, then each successive parent folder.
- Stop at the first folder level containing a match. Do not search unrelated sibling branches or the entire source tree.
- A match uses the PDF's internal old drawing number as the source of truth and finds that number anywhere in the DXF filename, tolerating trailing suffixes and version text.
- If the PDF has no usable internal old number (for example, it is under review for multiple or unreadable `DWG NO` cells), the DXF filename's mapped old number is matched against PDF filenames at the same level. This only locates the companion PDF; the DXF still follows the matched PDF's classification.
- If multiple PDFs share the old number, a matching version token such as `v-65` or `v65` is used when available to select the corresponding PDF.
- If more than one PDF matches at the same search level, the DXF goes to `under review/mismatch in drawing number/`.
- If the matched PDF is classified as `output`, `under review`, or `already having odoo`, the DXF follows that classification.
- The DXF is always written under the mirrored directory corresponding to its own original source folder, even when the matching PDF is in a parent folder.
- If the matched PDF has an Odoo number, the DXF gets only the `<Odoo> ` prefix before its original filename. The old number, version, dashes, and suffix text are not rewritten.
- A DXF whose filename already contains an Odoo part number is copied unchanged to `already having odoo/` without requiring a PDF match.
- If no matching PDF exists, the DXF goes to `under review/not found in excel/`.

## 6. Classification Output

### 6.1 output/

Successful PDFs and DXFs go here.

### 6.2 under review/

This folder is split into three subfolders when needed:

```text
under review/
  not found in excel/
  mismatch in drawing number/
  duplicates/
```

Empty subfolders may be omitted if they are not needed.

### 6.3 already having odoo/

Files whose filename already contains an Odoo part number pattern go here unchanged.

### 6.4 duplicates/

Duplicate detection runs after valid old-number PDFs have been converted to Odoo-prefixed filenames. Duplicate detection does not use PDF page contents or internal drawing numbers, and DXFs are excluded.

- Files are grouped within their top-level drawing branch, including its nested subfolders. Separate top-level branches are not compared.
- The group key is the converted filename with its terminal version suffix removed.
- Both `v-65` and `v65` are valid version formats, case-insensitive.
- A group with one versioned file is not a duplicate.
- In a duplicate group, the highest version is written to `duplicates/new/`.
- All lower versions are written to `duplicates/old/`.
- Multiple files sharing the highest version all go to `duplicates/new/`.
- The original versioned filename is preserved after the Odoo prefix is added.

## 7. Output Structure

For a source ZIP/folder, mirror every directory under the output root, including the source's top-level folder if present. Inside every mirrored directory create:

```text
  output/
    duplicates/
      old/
      new/
  under review/
already having odoo/
report.csv
```

Examples:

```text
SelectedOutput/
  PART DRAWINGS/
    SEGMENT 5/
      output/
      under review/
        not found in excel/
        mismatch in drawing number/
      already having odoo/
      report.csv
  report.csv
```

Empty source directories also receive the classification folders and a report.

## 8. Clean Start

When enabled, the chosen output root is cleared before processing. The tool must refuse to run if:

- Output root equals the source path.
- Source is a folder and output root is inside that folder.
- Output root is an ancestor that would delete the source folder.

## 9. Reports

`report.csv` columns:

- source_relative_path
- file_name
- extension
- classification
- odoo_part
- old_number
- output_relative_path
- verification_status
- notes

Every directory gets a report for the files directly inside it. The output root also gets a global report covering all processed files.

## 10. GUI and CLI

GUI:

- Source path picker.
- Excel path picker.
- Output root picker.
- Clean start checkbox, enabled by default.
- Dry-run checkbox for preview classification without writing files.
- Start button, progress bar, running log, and final summary.
- Modern, card-based layout.

CLI:

```text
python -m drawing_tool --source <zip-or-folder> --excel <xlsx> --output <dir> [--clean] [--dry-run]
```

## 11. Packaging

- Python 3.12.
- `pymupdf`, `ezdxf`, `openpyxl`.
- PyInstaller one-file Windows EXE with no console.
- Build script: `drawing_tool\build_exe.ps1`.

## 12. Acceptance Checks

- Classification counts are deterministic for the provided `PART DRAWINGS.zip`.
- No source file is modified.
- Every PDF/DXF appears exactly once in either `output`, `under review`, or `already having odoo`.
- Output file names follow `<Odoo> <original name>`.
- Existing Odoo files keep their names.
- DXFs are matched from their current folder upward and are stored in their own mirrored source folder.
- DXF filenames already containing Odoo numbers go to `already having odoo/` unchanged.
- Duplicate PDFs are determined by converted filenames and version suffixes, not internal PDF numbers.
- Clean start does not leave files from previous runs.
- PDFs stamped successfully contain `Odoo @ old` only in the title block.
- Content verification compares page count, page geometry, rotation, rendered pixels outside the stamped cells, and words outside the stamped cells. Word comparison uses text plus position and ignores PDF block/line/word numbering, which may be renumbered by redaction.
- DXF files with no text remain geometrically unchanged.
- Reports are produced globally and per mirrored directory.
