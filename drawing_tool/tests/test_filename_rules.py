from __future__ import annotations

from drawing_tool.filename_rules import (
    canonical,
    extract_drawing_candidates,
    find_odoo_part,
    match_file_name,
    output_file_name,
)


def test_canonical_normalizes_spaces_hyphens_and_case() -> None:
    assert canonical(" ht - 01 \u2013 01-AB-01 ") == "HT-01-01-AB-01"
    assert canonical("HT-02-01-FCT-1/1-01") == "HT-02-01-FCT-1-1-01"


def test_subpart_separator_matches_and_display_comes_from_workbook() -> None:
    key = "HT-02-01-FCT-1-1-01"
    by_old = {key: frozenset({"20-002-22-001"})}
    old_display = {key: frozenset({"HT-02-01-FCT-1/1-01"})}

    result = match_file_name("HT-02-01-FCT-1_1-01 FRAME-1 v20.pdf", by_old, old_display)

    assert result.state == "matched"
    assert result.old_number == "HT-02-01-FCT-1/1-01"
    assert result.odoo_part == "20-002-22-001"


def test_extract_drawing_candidates_supports_both_phrases() -> None:
    assert extract_drawing_candidates("AS PER DRG NO: HT-01-01-AB-01") == ["HT-01-01-AB-01"]
    assert extract_drawing_candidates("AS PER PART NO HT-01-01-AB-02") == ["HT-01-01-AB-02"]


def test_find_odoo_part_is_strict() -> None:
    assert find_odoo_part("20-001-01-001 Frame.pdf") == "20-001-01-001"
    assert find_odoo_part("HT-01-01-AB-01 Frame.pdf") == ""


def test_match_is_not_tricked_by_removed_space() -> None:
    by_old = {
        "HT-01-01-AB-01": frozenset({"20-001-01-001"}),
        "HT-01-01-AB-010": frozenset({"20-001-01-010"}),
    }
    result = match_file_name("HT-01-01-AB-010 Spacer v2.pdf", by_old)
    assert result.state == "matched"
    assert result.old_number == "HT-01-01-AB-010"
    assert result.odoo_part == "20-001-01-010"


def test_match_requires_a_real_boundary() -> None:
    by_old = {"HT-01-01-AB-01": frozenset({"20-001-01-001"})}
    assert match_file_name("HT-01-01-AB-01A Frame.pdf", by_old).state == "no_match"


def test_already_odoo_wins_without_mapping() -> None:
    result = match_file_name("20-001-01-001 Frame.pdf", {})
    assert result.state == "already_odoo"
    assert result.odoo_part == "20-001-01-001"


def test_ambiguous_old_number_and_output_naming() -> None:
    by_old = {"HT-01-01-AB-01": frozenset({"20-001-01-001", "20-001-01-009"})}
    result = match_file_name("HT-01-01-AB-01 Frame v2.pdf", by_old)
    assert result.state == "ambiguous"
    assert output_file_name("20-001-01-001", "HT-01-01-AB-01 Frame v2.pdf") == (
        "20-001-01-001 HT-01-01-AB-01 Frame v2.pdf"
    )
