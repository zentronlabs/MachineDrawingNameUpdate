from __future__ import annotations

from pathlib import Path

import ezdxf

from drawing_tool.dxf_processor import stamp_dxf
from drawing_tool.models import VERIFICATION_OK
from drawing_tool.pdf_processor import stamp_pdf
from drawing_tool.tests.helpers import (
    dxf_texts,
    make_dxf,
    make_pdf,
    make_pdf_with_old_numbers,
    make_pdf_with_separate_old_number_line,
    make_pdf_with_title_block_data,
    pdf_text,
)

OLD = "HT-01-01-AB-01"
ODOO = "20-001-01-001"
NEW = f"{ODOO} @ {OLD}"


def test_pdf_stamp_replaces_old_number_in_title_block(tmp_path: Path) -> None:
    source = make_pdf(tmp_path / "source.pdf", OLD, page_count=2)
    output = tmp_path / "output.pdf"

    result = stamp_pdf(source, output, ODOO, OLD)

    assert result.success
    assert result.verification_status == VERIFICATION_OK
    assert result.stamped_occurrences == 2
    text = pdf_text(output)
    assert text.count(NEW) == 2
    assert text.count(OLD) == 2


def test_pdf_stamp_preserves_date_and_unrelated_title_block_text(tmp_path: Path) -> None:
    source = make_pdf_with_title_block_data(tmp_path / "source.pdf", OLD, "22-06-2026")

    result = stamp_pdf(source, tmp_path / "output.pdf", ODOO, OLD)

    assert result.success
    text = pdf_text(tmp_path / "output.pdf")
    assert NEW in text
    assert "DATE:" in text
    assert "22-06-2026" in text
    assert "LENGTH-2522.272 WEIGHT-5.5" in text


def test_pdf_stamp_ignores_block_renumbering_after_redaction(tmp_path: Path) -> None:
    source = make_pdf_with_separate_old_number_line(tmp_path / "source.pdf", OLD)

    result = stamp_pdf(source, tmp_path / "output.pdf", ODOO, OLD)

    assert result.success
    assert result.verification_status == VERIFICATION_OK
    text = pdf_text(tmp_path / "output.pdf")
    assert NEW in text
    assert "HEADER NOTES" in text
    assert "TRAILING NOTE" in text


def test_pdf_stamp_fails_when_old_number_is_missing(tmp_path: Path) -> None:
    source = make_pdf(tmp_path / "source.pdf", "HT-01-01-AB-99")
    result = stamp_pdf(source, tmp_path / "output.pdf", ODOO, OLD)
    assert not result.success
    assert "different text" in " ".join(result.notes)


def test_pdf_stamp_fails_when_pages_have_different_old_numbers(tmp_path: Path) -> None:
    source = make_pdf_with_old_numbers(tmp_path / "source.pdf", [OLD, "HT-01-01-AB-99"])

    result = stamp_pdf(source, tmp_path / "output.pdf", ODOO, OLD)

    assert not result.success
    assert "different text" in " ".join(result.notes)


def test_dxf_stamp_replaces_text(tmp_path: Path) -> None:
    source = make_dxf(tmp_path / "source.dxf", OLD)
    output = tmp_path / "output.dxf"

    result = stamp_dxf(source, output, ODOO, OLD)

    assert result.success
    assert result.stamped_occurrences == 1
    assert dxf_texts(output) == [NEW]


def test_dxf_without_text_copies_geometry_unchanged(tmp_path: Path) -> None:
    source = make_dxf(tmp_path / "source.dxf")
    output = tmp_path / "output.dxf"

    result = stamp_dxf(source, output, ODOO, OLD)

    assert result.success
    assert result.stamped_occurrences == 0
    assert output.read_bytes() == source.read_bytes()
    assert "geometry copied unchanged" in " ".join(result.notes)


def test_dxf_with_conflicting_old_number_fails(tmp_path: Path) -> None:
    source = make_dxf(tmp_path / "source.dxf", OLD)
    with_source = tmp_path / "conflict.dxf"
    document = ezdxf.readfile(source)
    document.modelspace().add_text("HT-01-01-ZZ-02", dxfattribs={"height": 2.5})
    document.saveas(with_source)

    output = tmp_path / "output.dxf"

    result = stamp_dxf(
        with_source,
        output,
        ODOO,
        OLD,
        possible_old_numbers={OLD, "HT-01-01-ZZ-02"},
    )

    assert not result.success
    assert "conflicting old drawing number" in " ".join(result.notes)


def test_dxf_with_unrelated_text_fails(tmp_path: Path) -> None:
    source = make_dxf(tmp_path / "source.dxf", "SOME OTHER TEXT")
    result = stamp_dxf(source, tmp_path / "output.dxf", ODOO, OLD)
    assert not result.success
    assert "no title-block" in " ".join(result.notes)
