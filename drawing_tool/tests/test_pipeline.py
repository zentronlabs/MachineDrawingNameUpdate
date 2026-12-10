from __future__ import annotations

import csv
import zipfile
from pathlib import Path

import pytest

from drawing_tool.pipeline import DrawingTool, ToolError
from drawing_tool.models import ProgressUpdate
from drawing_tool.tests.helpers import dxf_texts, make_dxf, make_excel, make_pdf, make_pdf_with_old_numbers, pdf_text

OLD_1 = "HT-01-01-AB-01"
OLD_2 = "HT-01-01-AB-02"
ODOO_1 = "20-001-01-001"
ODOO_2 = "20-001-01-002"


def inputs(root: Path) -> tuple[Path, Path]:
    source = root / "PART DRAWINGS"
    unit = source / "UNIT-1"
    unit.mkdir(parents=True)
    (source / "EMPTY").mkdir()
    make_pdf(unit / f"{OLD_1} Frame v1.pdf", OLD_1)
    make_pdf(unit / f"{OLD_2} Frame v1.pdf", OLD_2)
    make_dxf(unit / f"{OLD_2} Frame v1.dxf", OLD_2)
    make_pdf(unit / f"{ODOO_2} Existing.pdf", OLD_2)
    make_pdf(unit / "UNKNOWN Frame.pdf", "HT-99-99-ZZ-99")
    (unit / "notes.txt").write_text("ignored", encoding="utf-8")
    old = source / "old files"
    old.mkdir()
    make_pdf(old / "excluded.pdf", OLD_1)
    excel = make_excel(root / "mapping.xlsx", [
        (ODOO_1, f"AS PER DRG NO: {OLD_1}"),
        (ODOO_2, f"AS PER DRG NO: {OLD_2}"),
    ])
    return source, excel


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8-sig") as handle:
        return list(csv.DictReader(handle))


def test_new_output_tree_reports_and_exclusions(tmp_path: Path) -> None:
    source, excel = inputs(tmp_path)
    selected = tmp_path / "run"
    summary = DrawingTool(source, excel, selected).run()
    output = selected / "Output"

    assert summary.output_files == 3
    assert summary.already_odoo_files == 1
    assert summary.under_review_files == 1
    assert summary.ignored_files == 1
    assert summary.other_files == 1
    assert (output / "Newly Added Odoo Numbers" / "UNIT-1" / f"{ODOO_1} {OLD_1} Frame v1.pdf").is_file()
    assert (output / "Newly Added Odoo Numbers" / "UNIT-1" / f"{ODOO_2} {OLD_2} Frame v1.dxf").is_file()
    assert (output / "Already Having Odoo Numbers" / "UNIT-1" / f"{ODOO_2} Existing.pdf").is_file()
    assert (output / "Under Review" / "not found in excel" / "UNIT-1" / "UNKNOWN Frame.pdf").is_file()
    for tree in (
        output / "Already Having Odoo Numbers",
        output / "Newly Added Odoo Numbers",
        output / "Under Review" / "mismatch in drawing number",
        output / "Under Review" / "not found in excel",
    ):
        assert (tree / "EMPTY").is_dir()
    assert not any(path.name.casefold() == "old files" for path in output.rglob("*"))
    assert (output / "report.csv").is_file()
    assert (output / "duplicates_report.csv").is_file()
    assert not list(output.rglob("*/report.csv"))
    rows = read_csv(output / "report.csv")
    excluded = next(row for row in rows if row["file_name"] == "excluded.pdf")
    assert excluded["classification"] == "ignored"
    assert excluded["output_relative_path"] == ""
    assert excluded["notes"] == "Excluded: inside old files folder"
    attached = next(row for row in rows if row["file_name"] == "notes.txt")
    assert attached["classification"] == "other"
    assert attached["output_relative_path"] == "Other Files/notes.txt"
    assert (output / "Other Files" / "notes.txt").is_file()
    assert all(row["notes"] != "Unsupported file type" for row in rows)
    assert pdf_text(output / "Newly Added Odoo Numbers" / "UNIT-1" / f"{ODOO_1} {OLD_1} Frame v1.pdf").find(f"{ODOO_1} @ {OLD_1}") >= 0


def test_other_files_go_to_other_files_folder(tmp_path: Path) -> None:
    source = tmp_path / "PART DRAWINGS"
    source.mkdir()
    make_pdf(source / f"{OLD_1} Frame.pdf", OLD_1)
    (source / f"{OLD_1} Frame.step").write_text("ISO-10303-21;", encoding="utf-8")
    (source / f"{OLD_1} Frame.dwg").write_text("dwg", encoding="utf-8")
    (source / f"{OLD_1} Frame.xlsx").write_bytes(b"bom")
    (source / "BOM.xlsx").write_bytes(b"bom")
    excel = make_excel(tmp_path / "mapping.xlsx", [(ODOO_1, f"AS PER DRG NO: {OLD_1}")])
    selected = tmp_path / "run"
    summary = DrawingTool(source, excel, selected).run()
    output = selected / "Output"
    new_tree = output / "Newly Added Odoo Numbers"

    assert summary.ignored_files == 0
    assert summary.output_files == 3
    assert summary.under_review_files == 0
    assert summary.other_files == 2
    assert (new_tree / f"{ODOO_1} {OLD_1} Frame.step").is_file()
    assert (new_tree / f"{ODOO_1} {OLD_1} Frame.dwg").is_file()
    assert (output / "Other Files" / f"{OLD_1} Frame.xlsx").is_file()
    assert (output / "Other Files" / "BOM.xlsx").is_file()
    assert not (new_tree / f"{OLD_1} Frame.xlsx").exists()
    assert not (output / "Under Review" / "not found in excel" / "BOM.xlsx").exists()

    rows = read_csv(output / "report.csv")
    step = next(row for row in rows if row["file_name"].endswith(".step"))
    assert step["classification"] == "output"
    assert step["output_relative_path"].endswith(f"{ODOO_1} {OLD_1} Frame.step")
    bom = next(row for row in rows if row["file_name"] == "BOM.xlsx")
    assert bom["classification"] == "other"
    assert bom["output_relative_path"] == "Other Files/BOM.xlsx"
    assert "without drawing-number matching" in bom["notes"]
    spreadsheet = next(row for row in rows if row["file_name"] == f"{OLD_1} Frame.xlsx")
    assert spreadsheet["classification"] == "other"
    assert spreadsheet["output_relative_path"] == f"Other Files/{OLD_1} Frame.xlsx"


def test_other_files_are_flat_and_never_overwritten(tmp_path: Path) -> None:
    source = tmp_path / "PART DRAWINGS"
    first = source / "A"
    second = source / "B"
    first.mkdir(parents=True)
    second.mkdir()
    make_pdf(first / f"{OLD_1} Frame.pdf", OLD_1)
    (first / "BOM.xlsx").write_bytes(b"first")
    (second / "BOM.xlsx").write_bytes(b"second")
    excel = make_excel(tmp_path / "mapping.xlsx", [(ODOO_1, f"AS PER DRG NO: {OLD_1}")])
    selected = tmp_path / "run"
    DrawingTool(source, excel, selected).run()
    other = selected / "Output" / "Other Files"
    assert (other / "BOM.xlsx").read_bytes() == b"first"
    assert (other / "BOM (2).xlsx").read_bytes() == b"second"
    assert not [path for path in other.iterdir() if path.is_dir()]


def test_duplicates_use_the_full_drawing_number(tmp_path: Path) -> None:
    source = tmp_path / "PART DRAWINGS"
    source.mkdir()
    make_pdf(source / "HT-02-03-D-1_1-02  GEAR 1 v29.pdf", "HT-02-03-D-1_1-02")
    make_pdf(source / "HT-02-03-D-1_1-05 CONNECTING ROD v15.pdf", "HT-02-03-D-1_1-05")
    excel = make_excel(tmp_path / "mapping.xlsx", [
        ("20-002-01-001", "AS PER DRG NO: HT-02-03-D-1_1-02"),
        ("20-002-01-002", "AS PER DRG NO: HT-02-03-D-1_1-05"),
    ])
    selected = tmp_path / "run"
    summary = DrawingTool(source, excel, selected).run()
    assert summary.output_files == 2
    assert read_csv(selected / "Output" / "duplicates_report.csv") == []


def test_duplicates_report_groups_only_true_repeats(tmp_path: Path) -> None:
    source = tmp_path / "PART DRAWINGS"
    source.mkdir()
    make_pdf(source / "HT-02-03-D-01-053 Side cover brt-4 v7.pdf", "HT-02-03-D-01-053")
    make_pdf(source / "HT-02-03-D-01-053 Side cover brt-4 v9.pdf", "HT-02-03-D-01-053")
    excel = make_excel(tmp_path / "mapping.xlsx", [("20-002-01-003", "AS PER DRG NO: HT-02-03-D-01-053")])
    selected = tmp_path / "run"
    DrawingTool(source, excel, selected).run()
    rows = read_csv(selected / "Output" / "duplicates_report.csv")
    assert len(rows) == 2
    assert {row["drawing_number"] for row in rows} == {"HT-02-03-D-01-053"}
    assert {row["repeat_count"] for row in rows} == {"2"}


def test_filename_number_fallback_keeps_underscore_and_dot(tmp_path: Path) -> None:
    assert DrawingTool._filename_old_number("HT-02-03-D-1_1-05 CONNECTING ROD v15.pdf") == "HT-02-03-D-1_1-05"
    assert DrawingTool._filename_old_number("HT-02-1.1-SI-12A-Driven Shaft v54.pdf") == "HT-02-1.1-SI-12A-Driven"


def test_duplicates_report_is_same_folder_and_report_only(tmp_path: Path) -> None:
    source = tmp_path / "PART DRAWINGS"
    files = source / "files"
    others = source / "others"
    files.mkdir(parents=True)
    others.mkdir()
    make_pdf(files / f"{OLD_1} Drawing v1.pdf", OLD_1)
    make_pdf(files / f"{OLD_1} Drawing v2.pdf", OLD_1)
    make_pdf(others / f"{OLD_1} Drawing v3.pdf", OLD_1)
    make_pdf(files / f"{ODOO_1} Existing A.pdf", OLD_1)
    make_pdf(files / f"{ODOO_1} Existing B.pdf", OLD_1)
    excel = make_excel(tmp_path / "mapping.xlsx", [(ODOO_1, f"AS PER DRG NO: {OLD_1}")])
    output = tmp_path / "run" / "Output"
    DrawingTool(source, excel, output.parent).run()
    rows = read_csv(output / "duplicates_report.csv")
    assert len(rows) == 4
    assert {row["number_type"] for row in rows} == {"old", "odoo"}
    assert all("duplicates" not in row["output_relative_path"] for row in rows)
    assert not list(output.rglob("duplicates"))
    old_rows = [row for row in rows if row["number_type"] == "old"]
    assert len(old_rows) == 2
    assert all("files" in row["source_relative_path"] for row in old_rows)


def test_same_name_versions_are_not_under_review(tmp_path: Path) -> None:
    source = tmp_path / "PART DRAWINGS"
    source.mkdir()
    make_pdf(source / f"{OLD_1} Drawing v1.pdf", OLD_1)
    make_pdf(source / f"{OLD_1} Drawing v2.pdf", OLD_1)
    excel = make_excel(tmp_path / "mapping.xlsx", [(ODOO_1, f"AS PER DRG NO: {OLD_1}")])
    summary = DrawingTool(source, excel, tmp_path / "run").run()
    assert summary.output_files == 2
    assert summary.under_review_files == 0


def test_old_files_and_output_are_skipped(tmp_path: Path) -> None:
    source, excel = inputs(tmp_path)
    (source / "Output").mkdir()
    make_pdf(source / "Output" / "should-not-process.pdf", OLD_1)
    DrawingTool(source, excel, tmp_path / "run").run()
    rows = read_csv(tmp_path / "run" / "Output" / "report.csv")
    assert not any("should-not-process" in row["file_name"] for row in rows)


def test_zip_trailing_space_and_slip_protection(tmp_path: Path) -> None:
    pdf = make_pdf(tmp_path / "sample.pdf", OLD_1)
    excel = make_excel(tmp_path / "mapping.xlsx", [(ODOO_1, f"AS PER DRG NO: {OLD_1}")])
    archive = tmp_path / "drawings.zip"
    with zipfile.ZipFile(archive, "w") as handle:
        handle.writestr(f"PART DRAWINGS/RETURNLINE CONVEYOR /{pdf.name}", pdf.read_bytes())
    DrawingTool(archive, excel, tmp_path / "run").run()
    assert (tmp_path / "run" / "Output" / "Newly Added Odoo Numbers" / "RETURNLINE CONVEYOR").is_dir()
    evil = tmp_path / "evil.zip"
    with zipfile.ZipFile(evil, "w") as handle:
        handle.writestr("../evil.pdf", b"bad")
    with pytest.raises(ToolError, match="Unsafe ZIP entry"):
        DrawingTool(evil, excel, tmp_path / "evil-run").run()


def test_dxf_follows_pdf_category_and_is_unchanged(tmp_path: Path) -> None:
    source = tmp_path / "PART DRAWINGS"
    source.mkdir()
    pdf = make_pdf(source / f"{OLD_1} Frame.pdf", OLD_1)
    dxf = make_dxf(source / f"{OLD_1} Frame.dxf", OLD_1)
    excel = make_excel(tmp_path / "mapping.xlsx", [(ODOO_1, f"AS PER DRG NO: {OLD_1}")])
    before = dxf.read_bytes()
    DrawingTool(source, excel, tmp_path / "run").run()
    copied = tmp_path / "run" / "Output" / "Newly Added Odoo Numbers" / f"{ODOO_1} {dxf.name}"
    assert copied.read_bytes() == before
    assert dxf_texts(copied) == [OLD_1]


def test_dry_run_writes_nothing(tmp_path: Path) -> None:
    source, excel = inputs(tmp_path)
    selected = tmp_path / "dry"
    summary = DrawingTool(source, excel, selected, dry_run=True).run()
    assert summary.output_files == 3
    assert not selected.exists()


def test_progress_reports_phases_and_page_details(tmp_path: Path) -> None:
    source = tmp_path / "PART DRAWINGS"
    source.mkdir()
    make_pdf(source / f"{OLD_1} Frame.pdf", OLD_1)
    excel = make_excel(tmp_path / "mapping.xlsx", [(ODOO_1, f"AS PER DRG NO: {OLD_1}")])
    updates: list[ProgressUpdate] = []
    DrawingTool(source, excel, tmp_path / "run", progress=updates.append).run()
    assert updates
    assert {update.phase for update in updates} >= {"Loading Excel", "Collecting files", "Classifying PDFs", "Writing reports"}
    assert any(update.phase == "Writing PDFs" for update in updates)
    assert any(update.page for update in updates)
    assert all(left.percent <= right.percent for left, right in zip(updates, updates[1:]))
    assert updates[-1].percent == 100
