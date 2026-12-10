from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any


class Classification(str, Enum):
    OUTPUT = "output"
    UNDER_REVIEW = "under review"
    ALREADY_ODOO = "already having odoo"
    IGNORED = "ignored"
    OTHER = "other"


CLASSIFICATION_FOLDERS = tuple(item.value for item in Classification)

VERIFICATION_OK = "OK"
VERIFICATION_FAILED = "FAILED"
VERIFICATION_NOT_RUN = "NOT_RUN"


@dataclass
class ProcessingResult:
    success: bool
    verification_status: str
    notes: list[str] = field(default_factory=list)
    stamped_occurrences: int = 0
    cancelled: bool = False


@dataclass(frozen=True)
class ProgressUpdate:
    percent: float
    phase: str
    message: str = ""
    done: int = 0
    total: int = 0
    page: int = 0
    pages: int = 0
    elapsed: float = 0.0


class ProcessingCancelled(Exception):
    pass


@dataclass
class FileRecord:
    source_path: Path
    source_rel: Path
    directory_rel: Path
    classification: Classification
    odoo_part: str = ""
    old_number: str = ""
    subfolder: str = ""
    output_rel: Path | None = None
    verification_status: str = VERIFICATION_NOT_RUN
    notes: list[str] = field(default_factory=list)

    @property
    def file_name(self) -> str:
        return self.source_path.name

    @property
    def extension(self) -> str:
        return self.source_path.suffix.lower()

    def as_report_row(self) -> dict[str, Any]:
        return {
            "source_relative_path": self.source_rel.as_posix(),
            "file_name": self.file_name,
            "extension": self.extension,
            "classification": self.classification.value,
            "odoo_part": self.odoo_part,
            "old_number": self.old_number,
            "output_relative_path": (
                self.output_rel.as_posix() if self.output_rel is not None else ""
            ),
            "verification_status": self.verification_status,
            "notes": "; ".join(note for note in self.notes if note),
        }


@dataclass
class RunSummary:
    total_files: int = 0
    output_files: int = 0
    under_review_files: int = 0
    already_odoo_files: int = 0
    ignored_files: int = 0
    other_files: int = 0
    errors: int = 0
    cancelled: bool = False
    output_root: Path | None = None
    global_report: Path | None = None
    dry_run: bool = False

    def count(self, classification: Classification) -> None:
        self.total_files += 1
        if classification is Classification.OUTPUT:
            self.output_files += 1
        elif classification is Classification.UNDER_REVIEW:
            self.under_review_files += 1
        elif classification is Classification.ALREADY_ODOO:
            self.already_odoo_files += 1
        elif classification is Classification.IGNORED:
            self.ignored_files += 1
        elif classification is Classification.OTHER:
            self.other_files += 1
