from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import openpyxl

from .filename_rules import ODOO_PART_RE, extract_drawing_numbers


def _odoo_numbers(values: object) -> set[str]:
    found: set[str] = set()
    for value in values:
        if value is None:
            continue
        text = str(value)
        found.update(match.group(1) for match in ODOO_PART_RE.finditer(text))
    return found


@dataclass
class DrawingMap:
    by_old: dict[str, frozenset[str]] = field(default_factory=dict)
    old_display: dict[str, frozenset[str]] = field(default_factory=dict)
    ambiguous: dict[str, frozenset[str]] = field(default_factory=dict)
    sheets: list[str] = field(default_factory=list)
    rows_read: int = 0
    rows_mapped: int = 0

    @classmethod
    def from_workbook(cls, path: Path) -> "DrawingMap":
        workbook = openpyxl.load_workbook(path, read_only=True, data_only=True)
        by_old: dict[str, set[str]] = {}
        old_display: dict[str, set[str]] = {}
        sheets: list[str] = []
        rows_read = 0
        rows_mapped = 0
        try:
            for sheet in workbook.worksheets:
                sheets.append(sheet.title)
                for row in sheet.iter_rows(min_row=2, values_only=True):
                    rows_read += 1
                    row_odoos = _odoo_numbers(row)
                    for value in row:
                        if value is None:
                            continue
                        text = str(value)
                        candidates = extract_drawing_numbers(text)
                        if not candidates:
                            continue
                        odoo_parts = _odoo_numbers([value]) or row_odoos
                        if not odoo_parts:
                            continue
                        rows_mapped += 1
                        for normalized_old, display_old in candidates:
                            if not normalized_old:
                                continue
                            for odoo_part in odoo_parts:
                                by_old.setdefault(normalized_old, set()).add(
                                    odoo_part.upper()
                                )
                                old_display.setdefault(normalized_old, set()).add(
                                    display_old
                                )
        finally:
            workbook.close()

        frozen = {key: frozenset(value) for key, value in by_old.items()}
        frozen_display = {
            key: frozenset(value) for key, value in old_display.items()
        }
        ambiguous = {
            key: value for key, value in frozen.items() if len(value) > 1
        }
        return cls(
            by_old=frozen,
            old_display=frozen_display,
            ambiguous=ambiguous,
            sheets=sheets,
            rows_read=rows_read,
            rows_mapped=rows_mapped,
        )

    @property
    def old_number_count(self) -> int:
        return len(self.by_old)

    @property
    def odoo_number_count(self) -> int:
        unique: set[str] = set()
        for values in self.by_old.values():
            unique.update(values)
        return len(unique)
