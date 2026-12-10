from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path


ODOO_PART_RE = re.compile(r"(?<!\d)(\d{2}-\d{3}-\d{2}-\d{3,4})(?!\d)")
DRAWING_TOKEN_RE = re.compile(r"[A-Za-z0-9]+(?:[-_/.][A-Za-z0-9()]+)+")
DRAWING_PHRASE_RE = re.compile(
    r"AS\s+PER\s+(?:DRG|DRAWING|PART)\s+NO\.?:?\s*",
    re.IGNORECASE,
)
DASH_TRANSLATION = str.maketrans(
    {
        "\u2010": "-",
        "\u2011": "-",
        "\u2012": "-",
        "\u2013": "-",
        "\u2014": "-",
        "\u2212": "-",
        "\u00a0": " ",
    }
)


def canonical(value: str) -> str:
    text = normalize_hyphen_spacing(value).strip()
    text = text.replace("_", "-").replace("/", "-")
    text = re.sub(r"\s+", "", text)
    text = text.upper()
    return text.strip(".,;:")


def comparison_text(value: str) -> str:
    text = normalize_hyphen_spacing(value).strip().upper()
    return text.replace("_", "-").replace("/", "-")


def normalize_hyphen_spacing(value: str) -> str:
    return re.sub(r"\s*-\s*", "-", value.translate(DASH_TRANSLATION))


def extract_drawing_numbers(description: str) -> list[tuple[str, str]]:
    if not description:
        return []
    normalized = normalize_hyphen_spacing(description)
    parts = DRAWING_PHRASE_RE.split(normalized)
    candidates: list[tuple[str, str]] = []
    for part in parts[1:]:
        for match in DRAWING_TOKEN_RE.finditer(part):
            display = normalize_hyphen_spacing(match.group(0)).strip().rstrip("-_/.").upper()
            key = canonical(display)
            if key and any(ch.isdigit() for ch in key):
                candidates.append((key, display))
                break
    return candidates


def extract_drawing_candidates(description: str) -> list[str]:
    return [key for key, _display in extract_drawing_numbers(description)]


def find_odoo_part(file_name: str) -> str:
    match = ODOO_PART_RE.search(file_name)
    return match.group(1) if match else ""


@dataclass(frozen=True)
class FilenameMatch:
    state: str
    old_number: str = ""
    odoo_part: str = ""
    notes: tuple[str, ...] = ()


def match_file_name(
    file_name: str,
    by_old: dict[str, frozenset[str]],
    old_display: dict[str, frozenset[str]] | None = None,
) -> FilenameMatch:
    odoo = find_odoo_part(file_name)
    if odoo:
        return FilenameMatch(
            state="already_odoo",
            odoo_part=odoo,
            notes=("Odoo number found in file name",),
        )

    stem = Path(file_name).stem
    canonical_stem = canonical(stem)
    comparison_stem = comparison_text(stem)
    candidates: list[tuple[int, str, frozenset[str]]] = []
    for old_number, odoo_parts in by_old.items():
        if not old_number:
            continue
        if canonical_stem == old_number:
            candidates.append((len(old_number), old_number, odoo_parts))
            continue
        if not comparison_stem.startswith(old_number):
            continue
        next_char = comparison_stem[len(old_number) : len(old_number) + 1]
        if next_char and next_char.isalnum():
            continue
        candidates.append((len(old_number), old_number, odoo_parts))

    if not candidates:
        return FilenameMatch(state="no_match", notes=("No old drawing number match",))

    candidates.sort(key=lambda item: item[0], reverse=True)
    longest = candidates[0][0]
    best = [item for item in candidates if item[0] == longest]
    if len(best) > 1:
        old_numbers = ", ".join(sorted(item[1] for item in best))
        return FilenameMatch(
            state="ambiguous",
            notes=(f"Multiple old drawing numbers match the file name: {old_numbers}",),
        )

    _, old_number, odoo_parts = best[0]
    if len(odoo_parts) > 1:
        return FilenameMatch(
            state="ambiguous",
            old_number=old_number,
            notes=(
                "Old drawing number has multiple Odoo matches: "
                + ", ".join(sorted(odoo_parts)),
            ),
        )
    display_old = old_number
    if old_display:
        options = old_display.get(old_number)
        if options:
            display_old = sorted(options)[0]
    return FilenameMatch(
        state="matched",
        old_number=display_old,
        odoo_part=next(iter(odoo_parts)),
    )


def output_file_name(odoo_part: str, original_file_name: str) -> str:
    return f"{odoo_part} {original_file_name}"


def stamped_text(odoo_part: str, old_number: str) -> str:
    return f"{odoo_part} @ {old_number}"
