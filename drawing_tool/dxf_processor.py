from __future__ import annotations

import re
import shutil
from pathlib import Path
from typing import Iterable

import ezdxf

from .filename_rules import canonical
from .models import ProcessingResult, VERIFICATION_FAILED, VERIFICATION_OK


def _iter_entities(document: ezdxf.document.Drawing) -> Iterable:
    for layout in document.layouts:
        yield from layout
    for block in document.blocks:
        if block.name.startswith("*"):
            continue
        yield from block


def _attrib_values(insert) -> Iterable:
    try:
        yield from insert.attribs
    except Exception:
        return


def _text_items(document: ezdxf.document.Drawing) -> list[tuple[str, object]]:
    items: list[tuple[str, object]] = []
    seen: set[str] = set()
    for entity in _iter_entities(document):
        kind = entity.dxftype()
        candidates: list[tuple[str, object]] = []
        if kind == "TEXT":
            candidates.append(("TEXT", entity))
        elif kind == "MTEXT":
            candidates.append(("MTEXT", entity))
        elif kind == "INSERT":
            for attrib in _attrib_values(entity):
                candidates.append(("ATTRIB", attrib))
        for item_kind, item in candidates:
            handle = getattr(item.dxf, "handle", "") or f"{item_kind}:{id(item)}"
            if handle in seen:
                continue
            seen.add(handle)
            items.append((item_kind, item))
    return items


def _get_text(kind: str, entity) -> str:
    if kind == "MTEXT":
        return entity.text
    return entity.dxf.text


def _set_text(kind: str, entity, value: str) -> None:
    if kind == "MTEXT":
        entity.text = value
    else:
        entity.dxf.text = value


def _replace_old(text: str, old_number: str, new_line: str) -> tuple[str, int]:
    if new_line in text:
        return text, 0
    pattern = re.compile(re.escape(old_number), re.IGNORECASE)
    return pattern.subn(new_line, text)


def _verify_saved_dxf(
    path: Path,
    new_line: str,
    old_number: str,
    replacements: int,
) -> list[str]:
    issues: list[str] = []
    try:
        document = ezdxf.readfile(path)
    except Exception as exc:
        return [f"Could not reopen saved DXF: {exc}"]
    values = [_get_text(kind, entity) for kind, entity in _text_items(document)]
    if replacements and not any(new_line in value for value in values):
        issues.append("New title-block text not found after save")
    for value in values:
        if old_number in value and new_line not in value:
            issues.append("Standalone old number still present in DXF text")
            break
    return issues


def stamp_dxf(
    source_path: Path,
    output_path: Path,
    odoo_part: str,
    old_number: str,
    possible_old_numbers: Iterable[str] | None = None,
) -> ProcessingResult:
    new_line = f"{odoo_part} @ {old_number}"
    old_key = canonical(old_number)
    known_old_keys = {
        key
        for key in (canonical(value) for value in (possible_old_numbers or []))
        if key
    }
    try:
        document = ezdxf.readfile(source_path)
    except Exception as exc:
        return ProcessingResult(
            success=False,
            verification_status=VERIFICATION_FAILED,
            notes=[f"DXF read error: {exc}"],
        )

    try:
        items = _text_items(document)
        for kind, entity in items:
            text = _get_text(kind, entity)
            if not text:
                continue
            key = canonical(text)
            if key in known_old_keys and key != old_key:
                return ProcessingResult(
                    success=False,
                    verification_status=VERIFICATION_FAILED,
                    notes=[f"DXF has conflicting old drawing number: {text}"],
                )
        if not items:
            output_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source_path, output_path)
            return ProcessingResult(
                success=True,
                verification_status=VERIFICATION_OK,
                notes=["DXF contains no title-block text; geometry copied unchanged"],
            )

        replacements = 0
        for kind, entity in items:
            text = _get_text(kind, entity)
            if not text or old_number.lower() not in text.lower():
                continue
            updated, count = _replace_old(text, old_number, new_line)
            if count:
                _set_text(kind, entity, updated)
                replacements += count

        if not replacements:
            return ProcessingResult(
                success=False,
                verification_status=VERIFICATION_FAILED,
                notes=["DXF has text but no title-block old drawing number match"],
            )

        output_path.parent.mkdir(parents=True, exist_ok=True)
        document.saveas(output_path)
    except Exception as exc:
        return ProcessingResult(
            success=False,
            verification_status=VERIFICATION_FAILED,
            notes=[f"DXF processing error: {exc}"],
        )

    issues = _verify_saved_dxf(output_path, new_line, old_number, replacements)
    if issues:
        return ProcessingResult(
            success=False,
            verification_status=VERIFICATION_FAILED,
            notes=issues,
            stamped_occurrences=replacements,
        )
    return ProcessingResult(
        success=True,
        verification_status=VERIFICATION_OK,
        notes=[f"Replaced {replacements} title-block text occurrence(s)"],
        stamped_occurrences=replacements,
    )
