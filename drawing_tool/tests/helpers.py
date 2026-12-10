from __future__ import annotations

from pathlib import Path

import ezdxf
import openpyxl
import pymupdf


def make_pdf(path: Path, old_number: str, page_count: int = 1) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    document = pymupdf.open()
    try:
        for _ in range(page_count):
            page = document.new_page(width=600, height=300)
            page.draw_line(pymupdf.Point(45, 90), pymupdf.Point(45, 115), color=(0, 0, 0), width=0.5)
            page.draw_line(pymupdf.Point(220, 90), pymupdf.Point(220, 115), color=(0, 0, 0), width=0.5)
            page.draw_line(pymupdf.Point(45, 90), pymupdf.Point(220, 90), color=(0, 0, 0), width=0.5)
            page.draw_line(pymupdf.Point(45, 115), pymupdf.Point(220, 115), color=(0, 0, 0), width=0.5)
            page.insert_text((55, 105), "DWG NO:", fontname="helv", fontsize=10)
            page.insert_text((95, 105), old_number, fontname="helv", fontsize=10)
        document.save(path)
    finally:
        document.close()
    return path


def make_pdf_with_old_numbers(path: Path, old_numbers: list[str]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    document = pymupdf.open()
    try:
        for old_number in old_numbers:
            page = document.new_page(width=600, height=300)
            page.draw_line(pymupdf.Point(45, 90), pymupdf.Point(45, 115), color=(0, 0, 0), width=0.5)
            page.draw_line(pymupdf.Point(220, 90), pymupdf.Point(220, 115), color=(0, 0, 0), width=0.5)
            page.draw_line(pymupdf.Point(45, 90), pymupdf.Point(220, 90), color=(0, 0, 0), width=0.5)
            page.draw_line(pymupdf.Point(45, 115), pymupdf.Point(220, 115), color=(0, 0, 0), width=0.5)
            page.insert_text((55, 105), "DWG NO:", fontname="helv", fontsize=10)
            page.insert_text((95, 105), old_number, fontname="helv", fontsize=10)
        document.save(path)
    finally:
        document.close()
    return path


def make_pdf_with_title_block_data(path: Path, old_number: str, date: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    document = pymupdf.open()
    try:
        page = document.new_page(width=600, height=300)
        page.draw_line(pymupdf.Point(45, 90), pymupdf.Point(45, 115), color=(0, 0, 0), width=0.5)
        page.draw_line(pymupdf.Point(220, 90), pymupdf.Point(220, 115), color=(0, 0, 0), width=0.5)
        page.draw_line(pymupdf.Point(45, 90), pymupdf.Point(220, 90), color=(0, 0, 0), width=0.5)
        page.draw_line(pymupdf.Point(45, 115), pymupdf.Point(220, 115), color=(0, 0, 0), width=0.5)
        page.insert_text((55, 105), "DWG NO:", fontname="helv", fontsize=10)
        page.insert_text((95, 105), old_number, fontname="helv", fontsize=10)
        page.insert_text((350, 105), "DATE:", fontname="helv", fontsize=10)
        page.insert_text((395, 105), date, fontname="helv", fontsize=10)
        page.insert_text((55, 160), "LENGTH-2522.272 WEIGHT-5.5", fontname="helv", fontsize=10)
        document.save(path)
    finally:
        document.close()
    return path


def make_pdf_with_separate_old_number_line(path: Path, old_number: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    document = pymupdf.open()
    try:
        page = document.new_page(width=600, height=300)
        page.draw_line(pymupdf.Point(45, 90), pymupdf.Point(45, 115), color=(0, 0, 0), width=0.5)
        page.draw_line(pymupdf.Point(220, 90), pymupdf.Point(220, 115), color=(0, 0, 0), width=0.5)
        page.draw_line(pymupdf.Point(45, 90), pymupdf.Point(220, 90), color=(0, 0, 0), width=0.5)
        page.draw_line(pymupdf.Point(45, 115), pymupdf.Point(220, 115), color=(0, 0, 0), width=0.5)
        page.insert_text((55, 103), "DWG NO:", fontname="helv", fontsize=10)
        page.insert_text((100, 112), old_number, fontname="helv", fontsize=10)
        page.insert_text((55, 60), "HEADER NOTES", fontname="helv", fontsize=10)
        page.insert_text((55, 140), "TRAILING NOTE", fontname="helv", fontsize=10)
        document.save(path)
    finally:
        document.close()
    return path


def make_dxf(path: Path, old_number: str | None = None) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    document = ezdxf.new("R2010")
    modelspace = document.modelspace()
    modelspace.add_line((0, 0), (100, 100))
    if old_number:
        modelspace.add_text(old_number, dxfattribs={"height": 2.5})
    document.saveas(path)
    return path


def make_excel(path: Path, rows: list[tuple[str, str]]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    workbook = openpyxl.Workbook()
    sheet = workbook.active
    sheet.title = "Sheet1"
    sheet.append(["Odoo Part Number", "Description"])
    for odoo_part, description in rows:
        sheet.append([odoo_part, description])
    workbook.save(path)
    workbook.close()
    return path


def pdf_text(path: Path) -> str:
    document = pymupdf.open(path)
    try:
        return "\n".join(page.get_text() for page in document)
    finally:
        document.close()


def dxf_texts(path: Path) -> list[str]:
    document = ezdxf.readfile(path)
    values: list[str] = []
    for layout in document.layouts:
        for entity in layout:
            if entity.dxftype() == "TEXT":
                values.append(entity.dxf.text)
            elif entity.dxftype() == "MTEXT":
                values.append(entity.text)
    return values
