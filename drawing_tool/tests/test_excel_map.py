from __future__ import annotations

from pathlib import Path

import openpyxl

from drawing_tool.excel_map import DrawingMap
from drawing_tool.tests.helpers import make_excel


def test_workbook_parses_all_sheets_and_marks_ambiguity(tmp_path: Path) -> None:
    workbook = make_excel(
        tmp_path / "mapping.xlsx",
        [
            ("20-001-01-001", "AS PER DRG NO: HT-01-01-AB-01"),
            ("20-001-01-002", "AS PER PART NO HT-01-01-AB-02"),
            ("20-001-01-003", "AS PER DRG NO: HT-01-01-AB-01"),
            ("20-001-01-004", "No drawing reference here"),
        ],
    )

    drawing_map = DrawingMap.from_workbook(workbook)

    assert drawing_map.sheets == ["Sheet1"]
    assert drawing_map.rows_read == 4
    assert drawing_map.rows_mapped == 3
    assert drawing_map.by_old["HT-01-01-AB-02"] == frozenset({"20-001-01-002"})
    assert drawing_map.ambiguous["HT-01-01-AB-01"] == frozenset(
        {"20-001-01-001", "20-001-01-003"}
    )


def test_workbook_maps_same_cell_bom_rows(tmp_path: Path) -> None:
    workbook = openpyxl.Workbook()
    sheet = workbook.active
    sheet.title = "BOM Report-20-192-00-000"
    sheet.append(["Product", "UoM", "Sl No.", "Component", "Quantity", "UoM"])
    sheet.append([
        None,
        None,
        None,
        None,
        None,
        1,
        "[20-002-02-001] FRAME 1 AS PER DRG NO HT-02-03-S1-01",
    ])
    workbook.save(tmp_path / "bom.xlsx")
    workbook.close()

    drawing_map = DrawingMap.from_workbook(tmp_path / "bom.xlsx")

    assert drawing_map.sheets == ["BOM Report-20-192-00-000"]
    assert drawing_map.rows_read == 1
    assert drawing_map.rows_mapped == 1
    assert drawing_map.by_old["HT-02-03-S1-01"] == frozenset({"20-002-02-001"})
    assert drawing_map.old_display["HT-02-03-S1-01"] == frozenset(
        {"HT-02-03-S1-01"}
    )


def test_workbook_keeps_display_separators_for_stamping(tmp_path: Path) -> None:
    workbook = make_excel(
        tmp_path / "mapping.xlsx",
        [("20-002-22-001", "AS PER DRG NO: HT-02-01-FCT-1/1-01")],
    )

    drawing_map = DrawingMap.from_workbook(workbook)

    assert drawing_map.by_old["HT-02-01-FCT-1-1-01"] == frozenset({"20-002-22-001"})
    assert drawing_map.old_display["HT-02-01-FCT-1-1-01"] == frozenset(
        {"HT-02-01-FCT-1/1-01"}
    )
