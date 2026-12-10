from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .pdf_inspector import inspect_pdf
from .filename_rules import canonical


@dataclass(frozen=True)
class PdfClassification:
    state: str
    internal_number: str
    notes: tuple[str, ...]


def classify_pdf(source_path: Path, known_old_keys: set[str] | None = None, page_callback=None, should_cancel=None) -> PdfClassification:
    inspection = inspect_pdf(source_path, known_old_keys, page_callback, should_cancel)
    if not inspection.pages:
        return PdfClassification(state="no_match", internal_number="", notes=("No DWG NO title-block label found",))
    if any(not page.numbers for page in inspection.pages):
        return PdfClassification(
            state="ambiguous",
            internal_number="",
            notes=("A PDF page has a blank or unreadable DWG NO cell",),
        )
    numbers = list(dict.fromkeys(inspection.numbers))
    keys = {canonical(number) for number in numbers if canonical(number)}
    if not keys:
        return PdfClassification(state="no_match", internal_number="", notes=("No title-block old number found",))
    if len(keys) > 1:
        return PdfClassification(
            state="ambiguous",
            internal_number="",
            notes=(f"Multiple old numbers found in PDF: {', '.join(sorted(keys))}",),
        )
    number = numbers[0]
    key = canonical(number)
    if not key:
        return PdfClassification(state="no_match", internal_number="", notes=("Internal PDF old number is invalid",))
    return PdfClassification(state="matched", internal_number=number, notes=("Internal PDF old number detected",))


__all__ = ["PdfClassification", "classify_pdf"]
