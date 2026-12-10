from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from pathlib import Path

sys.modules.setdefault("pymupdf.layout", None)
sys.modules.setdefault("pymupdf4llm", None)
import pymupdf

from .models import ProcessingCancelled, ProcessingResult, VERIFICATION_FAILED, VERIFICATION_OK


def _arial_font() -> tuple[pymupdf.Font, str, str | None]:
    windir = os.environ.get("WINDIR", r"C:\Windows")
    font_file = Path(windir) / "Fonts" / "arial.ttf"
    if font_file.exists():
        return pymupdf.Font(fontfile=str(font_file)), "Arial", str(font_file)
    return pymupdf.Font("helv"), "helv", None


ARIAL_FONT, ARIAL_NAME, ARIAL_FILE = _arial_font()


@dataclass
class _Plan:
    label: pymupdf.Rect
    cell: pymupdf.Rect
    old_number: str
    old_rect: pymupdf.Rect
    base_size: float
    new_line: str
    page_index: int


@dataclass(frozen=True)
class _PageSnapshot:
    rect: tuple[float, float, float, float]
    rotation: int
    pixmap_size: tuple[int, int, int]
    pixels: bytes
    outside_words: tuple[tuple[str, ...], ...]


def _line_art(page: pymupdf.Page) -> tuple[list[tuple[float, float, float]], list[tuple[float, float, float]]]:
    verticals: list[tuple[float, float, float]] = []
    horizontals: list[tuple[float, float, float]] = []
    for drawing in page.get_drawings():
        rect = drawing["rect"]
        if rect.width < 1.2 and rect.height > 2:
            verticals.append((rect.x0, rect.y0, rect.y1))
        if rect.height < 1.2 and rect.width > 2:
            horizontals.append((rect.y0, rect.x0, rect.x1))
    return verticals, horizontals


def _find_cell(
    label: pymupdf.Rect,
    verticals: list[tuple[float, float, float]],
    horizontals: list[tuple[float, float, float]],
) -> pymupdf.Rect | None:
    lefts = [
        item
        for item in verticals
        if item[0] <= label.x0 + 0.6 and item[1] <= label.y0 + 1 and item[2] >= label.y1 - 1
    ]
    rights = [
        item
        for item in verticals
        if item[0] >= label.x1 - 0.6 and item[1] <= label.y0 + 1 and item[2] >= label.y1 - 1
    ]
    if not lefts or not rights:
        return None
    left = max(lefts, key=lambda item: item[0])[0]
    right = min(rights, key=lambda item: item[0])[0]
    tops = [
        item
        for item in horizontals
        if item[0] <= label.y0 + 0.6 and item[1] <= left + 1 and item[2] >= right - 1
    ]
    bottoms = [
        item
        for item in horizontals
        if item[0] >= label.y1 - 0.6 and item[1] <= left + 1 and item[2] >= right - 1
    ]
    if not tops or not bottoms:
        return None
    top = max(tops, key=lambda item: item[0])[0]
    bottom = min(bottoms, key=lambda item: item[0])[0]
    return pymupdf.Rect(left, top, right, bottom)


def _span_for_rect(page: pymupdf.Page, rect: pymupdf.Rect) -> dict | None:
    best: tuple[float, dict] | None = None
    for block in page.get_text("dict")["blocks"]:
        if block.get("type") != 0:
            continue
        for line in block["lines"]:
            for span in line["spans"]:
                span_rect = pymupdf.Rect(span["bbox"])
                if span_rect.intersects(rect):
                    intersection = span_rect & rect
                    area = intersection.width * intersection.height
                    if best is None or area > best[0]:
                        best = (area, span)
    return best[1] if best else None


def _span_texts_in_rect(page: pymupdf.Page, rect: pymupdf.Rect) -> list[str]:
    texts: list[str] = []
    for block in page.get_text("dict")["blocks"]:
        if block.get("type") != 0:
            continue
        for line in block["lines"]:
            for span in line["spans"]:
                if pymupdf.Rect(span["bbox"]).intersects(rect):
                    texts.append(span["text"])
    return texts


def _place_text(
    font: pymupdf.Font,
    text: str,
    base_size: float,
    label: pymupdf.Rect,
    cell: pymupdf.Rect,
) -> tuple[float, float, float, float]:
    margin_x = 2.0
    margin_y = 2.0
    available_width = cell.width - 2 * margin_x
    base_width = font.text_length(text, base_size)
    size = base_size if base_width <= available_width else base_size * available_width / base_width
    width = font.text_length(text, size)
    x = cell.x0 + (cell.width - width) / 2.0
    area_top = label.y1 + margin_y
    area_bottom = cell.y1 - margin_y
    height = (font.ascender - font.descender) * size
    if height > (area_bottom - area_top):
        size *= (area_bottom - area_top) / height
        width = font.text_length(text, size)
        x = cell.x0 + (cell.width - width) / 2.0
        height = (font.ascender - font.descender) * size
    top = area_top + ((area_bottom - area_top) - height) / 2.0
    baseline = top + font.ascender * size
    return x, baseline, size, width


def _find_labels(page: pymupdf.Page) -> list[pymupdf.Rect]:
    labels = page.search_for("DWG NO:")
    if not labels:
        labels = page.search_for("DWG NO")
    return labels


def _word_signature(word: tuple) -> tuple[float, float, float, float, str]:
    return (
        round(float(word[0]), 1),
        round(float(word[1]), 1),
        round(float(word[2]), 1),
        round(float(word[3]), 1),
        str(word[4]),
    )


def _snapshot_page(page: pymupdf.Page) -> _PageSnapshot:
    pixmap = page.get_pixmap(matrix=pymupdf.Matrix(1, 1), alpha=False)
    words = tuple(_word_signature(word) for word in page.get_text("words"))
    return _PageSnapshot(
        rect=(page.rect.x0, page.rect.y0, page.rect.x1, page.rect.y1),
        rotation=page.rotation,
        pixmap_size=(pixmap.width, pixmap.height, pixmap.n),
        pixels=bytes(pixmap.samples),
        outside_words=words,
    )


def _masked_pixels(page: pymupdf.Page, cells: list[pymupdf.Rect]) -> tuple[int, int, int, bytes]:
    pixmap = page.get_pixmap(matrix=pymupdf.Matrix(1, 1), alpha=False)
    pixels = bytearray(pixmap.samples)
    if cells:
        scale_x = pixmap.width / page.rect.width if page.rect.width else 1.0
        scale_y = pixmap.height / page.rect.height if page.rect.height else 1.0
        for cell in cells:
            x0 = max(0, int((cell.x0 - page.rect.x0) * scale_x))
            x1 = min(pixmap.width, int((cell.x1 - page.rect.x0) * scale_x) + 1)
            y0 = max(0, int((cell.y0 - page.rect.y0) * scale_y))
            y1 = min(pixmap.height, int((cell.y1 - page.rect.y0) * scale_y) + 1)
            for y in range(y0, y1):
                start = (y * pixmap.width + x0) * pixmap.n
                end = (y * pixmap.width + x1) * pixmap.n
                pixels[start:end] = b"\xff" * (end - start)
    return pixmap.width, pixmap.height, pixmap.n, bytes(pixels)


def _words_outside_cells(page: pymupdf.Page, cells: list[pymupdf.Rect]) -> tuple[tuple[float, float, float, float, str], ...]:
    words: list[tuple[float, float, float, float, str]] = []
    for word in page.get_text("words"):
        word_rect = pymupdf.Rect(word[:4])
        if any(word_rect.intersects(cell) for cell in cells):
            continue
        words.append(_word_signature(word))
    return tuple(sorted(words))


def _plan_page(page: pymupdf.Page, page_index: int, old_number: str, odoo_part: str) -> tuple[list[_Plan], list[str], bool]:
    labels = _find_labels(page)
    if not labels:
        return [], ["No DWG NO label found"], False

    verticals, horizontals = _line_art(page)
    plans: list[_Plan] = []
    notes: list[str] = []
    mismatch = False
    new_line = f"{odoo_part} @ {old_number}"

    for label in labels:
        cell = _find_cell(label, verticals, horizontals)
        if cell is None:
            notes.append("DWG NO label found but cell borders not found")
            mismatch = True
            continue
        old_rects = page.search_for(old_number, clip=cell)
        if not old_rects:
            cell_texts = [text.strip() for text in _span_texts_in_rect(page, cell) if text.strip()]
            if cell_texts:
                notes.append("DWG NO cell contains different text: " + " | ".join(cell_texts))
                mismatch = True
            else:
                notes.append("DWG NO cell is blank; skipped")
            continue
        seen: list[pymupdf.Rect] = []
        for old_rect in old_rects:
            if any(
                abs(old_rect.x0 - existing.x0) < 0.5
                and abs(old_rect.y0 - existing.y0) < 0.5
                for existing in seen
            ):
                continue
            seen.append(old_rect)
            span = _span_for_rect(page, old_rect)
            base_size = float(span["size"]) if span else 12.0
            plans.append(
                _Plan(
                    label=label,
                    cell=cell,
                    old_number=old_number,
                    old_rect=old_rect,
                    base_size=base_size,
                    new_line=new_line,
                    page_index=page_index,
                )
            )
    return plans, notes, mismatch


def _verify_saved_pdf(path: Path, plans: list[_Plan], odoo_part: str, page_callback=None, should_cancel=None) -> list[str]:
    issues: list[str] = []
    document = pymupdf.open(path)
    try:
        by_page: dict[int, list[_Plan]] = {}
        for plan in plans:
            by_page.setdefault(plan.page_index, []).append(plan)
        for page_index, page_plans in by_page.items():
            if should_cancel and should_cancel():
                raise ProcessingCancelled
            if page_index >= document.page_count:
                issues.append(f"page {page_index + 1} disappeared after save")
                continue
            page = document[page_index]
            for plan in page_plans:
                spans = []
                for block in page.get_text("dict")["blocks"]:
                    if block.get("type") != 0:
                        continue
                    for line in block["lines"]:
                        for span in line["spans"]:
                            if pymupdf.Rect(span["bbox"]).intersects(plan.cell):
                                spans.append(span)
                matches = [span for span in spans if plan.new_line in span["text"]]
                if not matches:
                    issues.append(f"page {page_index + 1}: new line not found: {plan.new_line}")
                else:
                    new_rect = pymupdf.Rect(matches[0]["bbox"])
                    if not plan.cell.contains(new_rect):
                        issues.append(f"page {page_index + 1}: new line outside cell")
                    if new_rect.intersects(plan.label):
                        issues.append(f"page {page_index + 1}: new line overlaps DWG NO label")
                for span in spans:
                    text = span["text"]
                    if plan.old_number in text and not text.strip().startswith(odoo_part):
                        issues.append(f"page {page_index + 1}: standalone old number still present")
                        break
            if page_callback:
                page_callback("Verifying", page_index + 1, document.page_count)
    finally:
        document.close()
    return issues


def _verify_unchanged_content(
    source_snapshots: list[_PageSnapshot],
    output_path: Path,
    plans: list[_Plan],
    page_callback=None,
    should_cancel=None,
) -> list[str]:
    issues: list[str] = []
    output = pymupdf.open(output_path)
    try:
        if output.page_count != len(source_snapshots):
            return [f"page count changed from {len(source_snapshots)} to {output.page_count}"]
        for page_index, source_snapshot in enumerate(source_snapshots):
            if should_cancel and should_cancel():
                raise ProcessingCancelled
            page = output[page_index]
            rect = (page.rect.x0, page.rect.y0, page.rect.x1, page.rect.y1)
            if rect != source_snapshot.rect:
                issues.append(f"page {page_index + 1}: page rectangle changed")
            if page.rotation != source_snapshot.rotation:
                issues.append(f"page {page_index + 1}: page rotation changed")

            page_plans = [plan for plan in plans if plan.page_index == page_index]
            cells = [plan.cell for plan in page_plans]
            width, height, channels, pixels = _masked_pixels(page, cells)
            if (width, height, channels) != source_snapshot.pixmap_size:
                issues.append(f"page {page_index + 1}: rendered page size changed")
            else:
                source_pixels = bytearray(source_snapshot.pixels)
                if cells:
                    # The source pixels are masked using the output page geometry,
                    # which is required to be unchanged above.
                    scale_x = width / page.rect.width if page.rect.width else 1.0
                    scale_y = height / page.rect.height if page.rect.height else 1.0
                    for cell in cells:
                        x0 = max(0, int((cell.x0 - page.rect.x0) * scale_x))
                        x1 = min(width, int((cell.x1 - page.rect.x0) * scale_x) + 1)
                        y0 = max(0, int((cell.y0 - page.rect.y0) * scale_y))
                        y1 = min(height, int((cell.y1 - page.rect.y0) * scale_y) + 1)
                        for y in range(y0, y1):
                            start = (y * width + x0) * channels
                            end = (y * width + x1) * channels
                            source_pixels[start:end] = b"\xff" * (end - start)
                if bytes(source_pixels) != pixels:
                    issues.append(f"page {page_index + 1}: visible content changed outside DWG NO cells")

            source_words = source_snapshot.outside_words
            output_words = _words_outside_cells(page, cells)
            source_filtered = tuple(
                sorted(
                    word for word in source_words
                    if not any(pymupdf.Rect(word[:4]).intersects(cell) for cell in cells)
                )
            )
            if source_filtered != output_words:
                issues.append(f"page {page_index + 1}: text changed outside DWG NO cells")
            if page_callback:
                page_callback("Verifying", page_index + 1, len(source_snapshots))
    finally:
        output.close()
    return issues


def stamp_pdf(
    source_path: Path,
    output_path: Path,
    odoo_part: str,
    old_number: str,
    page_callback=None,
    should_cancel=None,
) -> ProcessingResult:
    notes: list[str] = []
    plans: list[_Plan] = []
    source_snapshots: list[_PageSnapshot] = []
    document = None
    try:
        document = pymupdf.open(source_path)
        for page_index, page in enumerate(document):
            if should_cancel and should_cancel():
                raise ProcessingCancelled
            source_snapshots.append(_snapshot_page(page))
            if page_callback:
                page_callback("Reading", page_index + 1, document.page_count)
        for page_index, page in enumerate(document):
            if should_cancel and should_cancel():
                raise ProcessingCancelled
            page_plans, page_notes, mismatch = _plan_page(page, page_index, old_number, odoo_part)
            notes.extend(f"page {page_index + 1}: {note}" for note in page_notes)
            if mismatch:
                return ProcessingResult(
                    success=False,
                    verification_status=VERIFICATION_FAILED,
                    notes=notes,
                    stamped_occurrences=0,
                )
            if page_callback:
                page_callback("Stamping", page_index + 1, document.page_count)
            if not page_plans:
                continue
            for plan in page_plans:
                page.add_redact_annot(plan.old_rect, fill=None)
            page.apply_redactions(
                images=pymupdf.PDF_REDACT_IMAGE_NONE,
                graphics=pymupdf.PDF_REDACT_LINE_ART_NONE,
                text=pymupdf.PDF_REDACT_TEXT_REMOVE,
            )
            for plan in page_plans:
                if page.search_for(plan.old_number, clip=plan.cell):
                    return ProcessingResult(
                        success=False,
                        verification_status=VERIFICATION_FAILED,
                        notes=notes + [f"page {page_index + 1}: redaction failed"],
                        stamped_occurrences=0,
                    )
            for plan in page_plans:
                x, baseline, size, _ = _place_text(
                    ARIAL_FONT,
                    plan.new_line,
                    plan.base_size,
                    plan.label,
                    plan.cell,
                )
                page.insert_text(
                    (x, baseline),
                    plan.new_line,
                    fontname=ARIAL_NAME,
                    fontfile=ARIAL_FILE,
                    fontsize=size,
                    color=(0, 0, 0),
                    set_simple=1,
                )
            plans.extend(page_plans)

        if not plans:
            notes.append("No old drawing number found in any DWG NO cell")
            return ProcessingResult(
                success=False,
                verification_status=VERIFICATION_FAILED,
                notes=notes,
                stamped_occurrences=0,
            )

        output_path.parent.mkdir(parents=True, exist_ok=True)
        document.save(output_path, garbage=4, deflate=True)
    except ProcessingCancelled:
        if output_path.exists():
            output_path.unlink(missing_ok=True)
        return ProcessingResult(
            success=False,
            verification_status=VERIFICATION_FAILED,
            notes=["Cancelled during PDF processing"],
            cancelled=True,
        )
    except Exception as exc:
        return ProcessingResult(
            success=False,
            verification_status=VERIFICATION_FAILED,
            notes=notes + [f"PDF processing error: {exc}"],
            stamped_occurrences=0,
        )
    finally:
        if document is not None:
            document.close()

    try:
        issues = _verify_saved_pdf(output_path, plans, odoo_part, page_callback, should_cancel)
        issues.extend(_verify_unchanged_content(source_snapshots, output_path, plans, page_callback, should_cancel))
    except ProcessingCancelled:
        output_path.unlink(missing_ok=True)
        return ProcessingResult(
            success=False,
            verification_status=VERIFICATION_FAILED,
            notes=["Cancelled during PDF verification"],
            cancelled=True,
        )
    if issues:
        return ProcessingResult(
            success=False,
            verification_status=VERIFICATION_FAILED,
            notes=notes + issues,
            stamped_occurrences=len(plans),
        )
    notes.append(f"Stamped {len(plans)} title-block occurrence(s)")
    return ProcessingResult(
        success=True,
        verification_status=VERIFICATION_OK,
        notes=notes,
        stamped_occurrences=len(plans),
    )
