from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import pymupdf

from .filename_rules import canonical, find_odoo_part
from .models import ProcessingCancelled


TOKEN_RE = re.compile(
    r"(?<![A-Za-z0-9])([A-Za-z0-9]+(?:[-_/.][A-Za-z0-9()]+){2,})(?![A-Za-z0-9])"
)
DWG_LABEL_RE = re.compile(r"DWG\s+NO(?:\s*:)?", re.IGNORECASE)
DATE_TOKEN_RE = re.compile(r"^\d{1,4}[-/.]\d{1,2}[-/.]\d{1,4}$")
FIELD_PREFIXES = ("DATE", "LENGTH", "WIDTH", "HEIGHT", "WEIGHT", "SHEET", "REVISION", "SCALE", "MATERIAL", "QTY")


@dataclass(frozen=True)
class PdfPageInspection:
    page_index: int
    numbers: tuple[str, ...]
    has_label: bool


@dataclass(frozen=True)
class PdfInspection:
    pages: tuple[PdfPageInspection, ...]

    @property
    def numbers(self) -> list[str]:
        values: list[str] = []
        for page in self.pages:
            values.extend(page.numbers)
        return values


def _candidate_tokens(text: str) -> list[tuple[int, str, str]]:
    tokens: list[tuple[int, str, str]] = []
    for match in TOKEN_RE.finditer(text):
        raw = match.group(1).strip(".,;:")
        key = canonical(raw)
        if len(key) >= 8 and sum(key.count(separator) for separator in "-_/.") >= 2:
            tokens.append((match.start(), raw.upper(), key))
    return tokens


def _is_date_token(value: str) -> bool:
    return bool(DATE_TOKEN_RE.fullmatch(value.replace(" ", "")))


def _is_title_block_field(value: str) -> bool:
    return value.upper().startswith(FIELD_PREFIXES)


def inspect_pdf(source_path: Path, known_old_keys: set[str] | None = None, page_callback=None, should_cancel=None) -> PdfInspection:
    known = known_old_keys or set()
    document = pymupdf.open(source_path)
    pages: list[PdfPageInspection] = []
    try:
        for page_index, page in enumerate(document):
            if should_cancel and should_cancel():
                raise ProcessingCancelled("Cancelled during PDF reading")
            text = page.get_text("text")
            label_matches = list(DWG_LABEL_RE.finditer(text))
            tokens = _candidate_tokens(text)
            known_tokens = [item for item in tokens if item[2] in known and not _is_date_token(item[1])]

            chosen: list[tuple[int, str, str]] = []
            if label_matches:
                # The DWG label is authoritative. Never let a mapped date or dimension
                # elsewhere on the page override the value next to that label.
                for index, label in enumerate(label_matches):
                    end = label_matches[index + 1].start() if index + 1 < len(label_matches) else len(text)
                    after_label = [item for item in tokens if label.end() <= item[0] < end]
                    known_after = [item for item in after_label if item[2] in known and not _is_date_token(item[1])]
                    odoo_after = [item for item in after_label if find_odoo_part(item[1])]
                    usable_after = [item for item in after_label if not _is_date_token(item[1]) and not _is_title_block_field(item[1])]
                    chosen.extend((known_after or odoo_after or usable_after)[:1])
            elif known_tokens:
                # Compatibility fallback for PDFs whose text layer has no DWG label.
                chosen = known_tokens

            page_numbers = tuple(dict.fromkeys(item[1] for item in chosen))
            pages.append(
                PdfPageInspection(
                    page_index=page_index,
                    numbers=page_numbers,
                    has_label=bool(label_matches),
                )
            )
            if page_callback:
                page_callback(page_index + 1, document.page_count)
    finally:
        document.close()
    return PdfInspection(pages=tuple(pages))


__all__ = ["PdfInspection", "PdfPageInspection", "inspect_pdf"]
