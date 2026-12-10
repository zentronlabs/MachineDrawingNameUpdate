from __future__ import annotations

from pathlib import Path

from drawing_tool.pdf_classifier import classify_pdf
from drawing_tool.tests.helpers import make_pdf_with_title_block_data


def test_dwgnumber_label_wins_over_date_and_title_block_details(tmp_path: Path) -> None:
    old = "HT-01-01-AB-01"
    source = make_pdf_with_title_block_data(tmp_path / "source.pdf", old, "22-06-2026")

    result = classify_pdf(source, {old, "22-06-2026", "LENGTH-2522.272", "WEIGHT-5.5"})

    assert result.state == "matched"
    assert result.internal_number == old


def test_date_only_pdf_does_not_become_a_drawing_number(tmp_path: Path) -> None:
    source = make_pdf_with_title_block_data(tmp_path / "source.pdf", "22-06-2026", "23-06-2026")

    result = classify_pdf(source, {"22-06-2026", "23-06-2026"})

    assert result.state != "matched"
    assert result.internal_number == ""
