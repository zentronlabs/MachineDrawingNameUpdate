from __future__ import annotations

import csv
import os
import re
import shutil
import tempfile
import time
import uuid
import zipfile
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterator

from .excel_map import DrawingMap
from .filename_rules import canonical, find_odoo_part, match_file_name, output_file_name
from .models import Classification, FileRecord, ProcessingCancelled, ProgressUpdate, RunSummary
from .pdf_classifier import classify_pdf
from .pdf_processor import stamp_pdf


REPORT_FIELDS = [
    "source_relative_path",
    "file_name",
    "extension",
    "classification",
    "odoo_part",
    "old_number",
    "output_relative_path",
    "verification_status",
    "notes",
]
PDF_EXTENSIONS = {".pdf"}
CAD_EXTENSIONS = {".dxf", ".dwg", ".step", ".stp"}
SUPPORTED_EXTENSIONS = PDF_EXTENSIONS | CAD_EXTENSIONS
REVIEW_NOT_FOUND = "not found in excel"
REVIEW_MISMATCH = "mismatch in drawing number"
CATEGORY_ALREADY = "Already Having Odoo Numbers"
CATEGORY_NEW = "Newly Added Odoo Numbers"
CATEGORY_REVIEW = "Under Review"
CATEGORY_OTHER = "Other Files"
DUPLICATES_REPORT_FIELDS = [
    "number_type", "drawing_number", "repeat_count", "category",
    "output_relative_path", "source_relative_path",
]


class ToolError(RuntimeError):
    pass


@dataclass
class PlannedFile:
    source_path: Path
    source_rel: Path
    record: FileRecord


class DrawingTool:
    def __init__(
        self,
        source: Path,
        excel: Path,
        output: Path,
        clean_start: bool = True,
        dry_run: bool = False,
        log: Callable[[str], None] | None = None,
        progress: Callable[[ProgressUpdate], None] | None = None,
        should_cancel: Callable[[], bool] | None = None,
    ) -> None:
        self.source = Path(source).expanduser().resolve()
        self.excel = Path(excel).expanduser().resolve()
        self.selected_output = Path(output).expanduser().resolve()
        self.output = self.selected_output / "Output"
        self.clean_start = False
        self.dry_run = dry_run
        self._log_callback = log or (lambda _message: None)
        self._progress_callback = progress or (lambda _update: None)
        self._started_at = time.monotonic()
        self._should_cancel = should_cancel or (lambda: False)
        self.summary = RunSummary(dry_run=dry_run, output_root=self.output)
        self.source_label = self.source.stem if self.source.suffix.lower() == ".zip" else self.source.name

    def _log(self, message: str) -> None:
        self._log_callback(message)

    def _progress(self, phase: str, done: float, total: int, message: str = "", page: int = 0, pages: int = 0) -> None:
        weights = {
            "Loading Excel": (0.00, 0.02),
            "Extracting ZIP": (0.02, 0.17),
            "Collecting files": (0.17, 0.20),
            "Classifying PDFs": (0.20, 0.50),
            "Writing PDFs": (0.50, 0.75),
            "Matching CAD files": (0.75, 0.90),
            "Copying other files": (0.90, 0.95),
            "Writing reports": (0.95, 1.00),
        }
        start, end = weights.get(phase, (0.0, 1.0))
        fraction = min(1.0, max(0.0, (done / total) if total else 0.0))
        self._progress_callback(ProgressUpdate(
            percent=(start + (end - start) * fraction) * 100,
            phase=phase,
            message=message,
            done=int(done),
            total=total,
            page=page,
            pages=pages,
            elapsed=time.monotonic() - self._started_at,
        ))

    def _check_cancel(self) -> bool:
        if self._should_cancel():
            self.summary.cancelled = True
            self._log("Cancelled by user")
            return True
        return False

    def _validate(self) -> None:
        if not self.source.exists():
            raise ToolError(f"Source path does not exist: {self.source}")
        if not self.excel.is_file():
            raise ToolError(f"Excel file does not exist: {self.excel}")
        if self._is_relative_to(self.excel, self.output):
            raise ToolError("Output folder cannot contain or overwrite the Excel workbook")
        if not self.source.is_dir() and self.source.suffix.lower() != ".zip":
            raise ToolError("Source must be a folder or a .zip file")
        if not self.dry_run and self.output.exists() and self.output.is_file():
            raise ToolError("Output path points to a file, not a folder")

    @staticmethod
    def _is_relative_to(path: Path, parent: Path) -> bool:
        try:
            path.relative_to(parent)
            return True
        except ValueError:
            return False

    @contextmanager
    def _prepared_source(self) -> Iterator[Path]:
        if self.source.is_dir():
            yield self.source
            return
        with tempfile.TemporaryDirectory(prefix="drawing_tool_source_") as temp_dir:
            root = Path(temp_dir)
            with zipfile.ZipFile(self.source) as archive:
                entries = archive.infolist()
                total_bytes = sum(info.file_size for info in entries if not info.is_dir())
                self._log(f"ZIP: {len(entries)} entries, {total_bytes / 1024 / 1024:.1f} MB")
                extracted_bytes = 0
                cancelled = False
                for index, info in enumerate(entries, 1):
                    if self._check_cancel():
                        self._log(f"Extraction cancelled at {index - 1}/{len(entries)}")
                        cancelled = True
                        break
                    self._extract_zip_member(archive, info, root)
                    extracted_bytes += info.file_size
                    if index == len(entries) or index % 100 == 0 or extracted_bytes // (25 * 1024 * 1024) != max(0, (extracted_bytes - info.file_size) // (25 * 1024 * 1024)):
                        self._log(f"Extracted {index}/{len(entries)} entries ({extracted_bytes / 1024 / 1024:.1f} MB / {total_bytes / 1024 / 1024:.1f} MB)")
                    self._progress("Extracting ZIP", index, len(entries), "extracting")
                if cancelled:
                    self.summary.cancelled = True
            yield root

    @staticmethod
    def _sanitized_zip_parts(entry_name: str) -> list[str]:
        parts: list[str] = []
        for raw in entry_name.replace("\\", "/").split("/"):
            if raw in ("", "."):
                continue
            if raw == ".." or ":" in raw:
                raise ToolError(f"Unsafe ZIP entry: {entry_name}")
            cleaned = raw.rstrip(" .")
            if cleaned:
                parts.append(cleaned)
        return parts

    @classmethod
    def _extract_zip_member(cls, archive: zipfile.ZipFile, info: zipfile.ZipInfo, root: Path) -> None:
        parts = cls._sanitized_zip_parts(info.filename)
        if not parts:
            return
        target = root.joinpath(*parts)
        if not cls._is_relative_to(target.resolve(), root.resolve()):
            raise ToolError(f"Unsafe ZIP entry: {info.filename}")
        if info.is_dir():
            target.mkdir(parents=True, exist_ok=True)
            return
        target.parent.mkdir(parents=True, exist_ok=True)
        with archive.open(info) as source, target.open("wb") as destination:
            shutil.copyfileobj(source, destination)

    def _prepare_output(self) -> None:
        if self.dry_run:
            return
        self.output.mkdir(parents=True, exist_ok=True)
        (self.output / CATEGORY_OTHER).mkdir(parents=True, exist_ok=True)

    def _collect_files(self, source_root: Path) -> tuple[list[tuple[Path, Path]], list[FileRecord]]:
        files: list[tuple[Path, Path]] = []
        ignored: list[FileRecord] = []
        for directory, dirnames, filenames in os.walk(source_root):
            dirnames[:] = sorted(
                name for name in dirnames
                if name.casefold() != "old files" and name.casefold() != "output"
            )
            directory_path = Path(directory)
            for name in sorted(filenames):
                source_path = directory_path / name
                source_rel = source_path.relative_to(source_root)
                files.append((source_path, source_rel))
            if Path(directory).name.casefold() == "old files":
                continue
        # os.walk prunes old-files directories, so record their files explicitly.
        for directory, _dirnames, filenames in os.walk(source_root):
            path = Path(directory)
            if path.name.casefold() == "old files" or any(p.casefold() == "old files" for p in path.parts):
                for name in sorted(filenames):
                    file_path = path / name
                    rel = file_path.relative_to(source_root)
                    ignored.append(self._ignored_record(file_path, rel, "Excluded: inside old files folder"))
                continue
        return files, ignored

    @staticmethod
    def _ignored_record(source_path: Path, source_rel: Path, note: str) -> FileRecord:
        return FileRecord(
            source_path=source_path,
            source_rel=source_rel,
            directory_rel=source_rel.parent,
            classification=Classification.IGNORED,
            notes=[note],
        )

    def _set_source_label(self, source_root: Path) -> None:
        if self.source.is_dir():
            top_level = sorted(path.name for path in source_root.iterdir() if path.name.casefold() != "output")
            if self.source.name.casefold() == "part drawings":
                self.source_label = self.source.name
            else:
                self.source_label = top_level[0] if len(top_level) == 1 and (source_root / top_level[0]).is_dir() else self.source.name
            return
        top_level = sorted(path.name for path in source_root.iterdir())
        self.source_label = top_level[0] if len(top_level) == 1 else self.source.stem

    def _mirror_rel(self, relative_dir: Path) -> Path:
        if relative_dir == Path("."):
            relative_dir = Path()
        if relative_dir.parts and relative_dir.parts[0].casefold() == self.source_label.casefold():
            return Path(*relative_dir.parts[1:])
        return relative_dir

    def _output_directory_for_dir(self, relative_dir: Path) -> Path:
        return self.output / self._mirror_rel(relative_dir)

    def _output_directory(self, source_rel: Path) -> Path:
        relative_dir = source_rel.parent
        return self._output_directory_for_dir(relative_dir)

    @staticmethod
    def _version_number(file_name: str) -> int | None:
        match = re.search(r"(?:^|[\s._-])v-?(\d+)(?=$|[\s._-])", Path(file_name).stem, re.IGNORECASE)
        return int(match.group(1)) if match else None


    def run(self) -> RunSummary:
        self._validate()
        mapping = DrawingMap.from_workbook(self.excel)
        if not mapping.by_old:
            raise ToolError("No old drawing numbers were found in the Excel workbook")
        self._log(
            f"Loaded {mapping.rows_mapped} mapped rows from {len(mapping.sheets)} sheet(s): "
            f"{mapping.old_number_count} old numbers"
        )
        if mapping.ambiguous:
            self._log(f"Excel has {len(mapping.ambiguous)} ambiguous old numbers")
        self._progress("Loading Excel", 1, 1, "Excel loaded")

        self._prepare_output()
        with self._prepared_source() as source_root:
            if self.summary.cancelled:
                return self.summary
            self._set_source_label(source_root)
            self._progress("Collecting files", 0, 1, "collecting files")
            files, ignored_records = self._collect_files(source_root)
            self._log(f"Collected {len(files)} files and {len(ignored_records)} excluded files")
            self._progress("Collecting files", 1, 1, "files collected")
            self.summary.ignored_files = 0
            pdf_files = [(path, rel) for path, rel in files if path.suffix.lower() in PDF_EXTENSIONS]
            cad_files = [(path, rel) for path, rel in files if path.suffix.lower() in CAD_EXTENSIONS]
            other_files = [
                (path, rel) for path, rel in files
                if path.suffix.lower() not in SUPPORTED_EXTENSIONS
            ]
            total = len(files)
            done = 0

            pdf_records: dict[Path, FileRecord] = {}
            pdf_total = len(pdf_files)
            for pdf_index, (source_path, source_rel) in enumerate(pdf_files, 1):
                if self._check_cancel():
                    break
                done += 1
                self._progress("Classifying PDFs", pdf_index, pdf_total, f"Reading {source_path.name}")
                self._log(f"[{done}/{total}] Processing PDF: {source_path.name}")
                try:
                    pdf_records[source_rel] = self._classify_pdf(
                        source_path, source_rel, mapping,
                        page_callback=lambda page, pages: self._progress(
                            "Classifying PDFs", max(0, pdf_index - 1) + page / max(1, pages), pdf_total,
                            f"Reading {source_path.name}", page, pages,
                        ),
                    )
                except ProcessingCancelled:
                    self.summary.cancelled = True
                    break
                except Exception as exc:
                    self.summary.errors += 1
                    pdf_records[source_rel] = self._error_record(
                        source_path,
                        source_rel,
                        source_rel.parent,
                        self._output_directory(source_rel),
                        exc,
                    )

            final_records: list[FileRecord] = list(ignored_records)
            write_total = len(pdf_records)
            for write_index, (source_rel, record) in enumerate(pdf_records.items(), 1):
                if self._check_cancel():
                    break
                self._progress("Writing PDFs", write_index - 1, write_total, f"Writing {record.file_name}")
                final_records.append(self._write_record(record, write_index, write_total))
                self._log(f"[{done}/{total}] {record.classification.value}: {record.file_name}")
                if self.summary.cancelled:
                    break

            for source_path, source_rel in cad_files:
                if self._check_cancel():
                    break
                done += 1
                cad_index = done - len(pdf_files)
                self._progress("Matching CAD files", cad_index, len(cad_files), f"Matching {source_path.name}")
                self._log(f"[{done}/{total}] Processing {source_path.suffix.lstrip('.').upper()}: {source_path.name}")
                matched_pdfs = self._find_matching_pdfs(source_rel, pdf_records, mapping)
                cad_record = self._classify_cad(source_path, source_rel, matched_pdfs)
                final_records.append(self._write_record(cad_record, done, total))

            for other_index, (source_path, source_rel) in enumerate(other_files, 1):
                if self._check_cancel():
                    break
                done += 1
                self._progress("Copying other files", other_index, len(other_files), f"Copying {source_path.name}")
                self._log(f"[{done}/{total}] Copying other file: {source_path.name}")
                other_record = self._classify_other(source_path, source_rel)
                final_records.append(self._write_record(other_record, done, total))

            for record in final_records:
                self.summary.count(record.classification)

            if not self.dry_run:
                self._progress("Writing reports", 0, 1, "Writing reports")
                self._log("Writing reports")
                self._write_empty_directory_outputs(source_root)
                self._write_reports(final_records)
                self._write_duplicates_report(final_records, mapping)
                self._progress("Writing reports", 1, 1, "Done")
                self._log("Done")
        return self.summary

    def _destination_folder(self, source_rel: Path, record: FileRecord) -> Path:
        base = self._output_directory(source_rel)
        if record.classification is Classification.ALREADY_ODOO:
            folder = self.output / CATEGORY_ALREADY / self._mirror_rel(record.directory_rel)
        elif record.classification is Classification.OUTPUT:
            folder = self.output / CATEGORY_NEW / self._mirror_rel(record.directory_rel)
        elif record.classification is Classification.UNDER_REVIEW:
            folder = self.output / CATEGORY_REVIEW / (record.subfolder or REVIEW_MISMATCH) / self._mirror_rel(record.directory_rel)
        elif record.classification is Classification.OTHER:
            folder = self.output / CATEGORY_OTHER
        else:
            folder = base
        folder.mkdir(parents=True, exist_ok=True) if not self.dry_run else None
        return folder

    def _classify_pdf(self, source_path: Path, source_rel: Path, mapping: DrawingMap, page_callback=None) -> FileRecord:
        filename_match = match_file_name(source_path.name, mapping.by_old, mapping.old_display)
        if filename_match.state == "already_odoo":
            internal = classify_pdf(source_path, set(mapping.by_old), page_callback, self._should_cancel)
            old_number = internal.internal_number if internal.state == "matched" else ""
            return FileRecord(
                source_path=source_path,
                source_rel=source_rel,
                directory_rel=source_rel.parent,
                classification=Classification.ALREADY_ODOO,
                odoo_part=filename_match.odoo_part,
                old_number=old_number,
                notes=list(filename_match.notes),
            )

        internal = classify_pdf(source_path, set(mapping.by_old), page_callback, self._should_cancel)
        if internal.state == "ambiguous":
            return FileRecord(
                source_path=source_path,
                source_rel=source_rel,
                directory_rel=source_rel.parent,
                classification=Classification.UNDER_REVIEW,
                subfolder=REVIEW_MISMATCH,
                notes=list(internal.notes),
            )
        if internal.state != "matched":
            return FileRecord(
                source_path=source_path,
                source_rel=source_rel,
                directory_rel=source_rel.parent,
                classification=Classification.UNDER_REVIEW,
                subfolder=REVIEW_MISMATCH,
                notes=list(internal.notes or ("No internal PDF old number",)),
            )

        internal_key = canonical(internal.internal_number)
        odoo_parts = mapping.by_old.get(internal_key, frozenset())
        if not odoo_parts:
            return FileRecord(
                source_path=source_path,
                source_rel=source_rel,
                directory_rel=source_rel.parent,
                classification=Classification.UNDER_REVIEW,
                old_number=internal.internal_number,
                subfolder=REVIEW_NOT_FOUND,
                notes=["Internal PDF old number is not mapped in Excel"],
            )
        if len(odoo_parts) != 1:
            return FileRecord(
                source_path=source_path,
                source_rel=source_rel,
                directory_rel=source_rel.parent,
                classification=Classification.UNDER_REVIEW,
                old_number=internal.internal_number,
                subfolder=REVIEW_MISMATCH,
                notes=["Internal old number maps to multiple Odoo parts: " + ", ".join(sorted(odoo_parts))],
            )
        if filename_match.state != "matched" or canonical(filename_match.old_number) != internal_key:
            return FileRecord(
                source_path=source_path,
                source_rel=source_rel,
                directory_rel=source_rel.parent,
                classification=Classification.UNDER_REVIEW,
                odoo_part=next(iter(odoo_parts)),
                old_number=internal.internal_number,
                subfolder=REVIEW_MISMATCH,
                notes=["Filename old number does not match internal PDF old number"],
            )
        return FileRecord(
            source_path=source_path,
            source_rel=source_rel,
            directory_rel=source_rel.parent,
            classification=Classification.OUTPUT,
            odoo_part=next(iter(odoo_parts)),
            old_number=internal.internal_number,
            notes=list(filename_match.notes),
        )

    def _find_matching_pdfs(
        self,
        dxf_rel: Path,
        pdf_records: dict[Path, FileRecord],
        mapping: DrawingMap,
    ) -> list[tuple[Path, FileRecord]]:
        dxf_stem = canonical(dxf_rel.stem)
        dxf_odoo = find_odoo_part(dxf_rel.name)
        dxf_version = self._version_number(dxf_rel.name)
        filename_match = match_file_name(dxf_rel.name, mapping.by_old, mapping.old_display)
        dxf_filename_key = (
            canonical(filename_match.old_number)
            if filename_match.state == "matched" and filename_match.old_number
            else None
        )
        current = dxf_rel.parent
        while True:
            level = [(pdf_rel, record) for pdf_rel, record in pdf_records.items() if pdf_rel.parent == current]
            exact = [(pdf_rel, record) for pdf_rel, record in level if canonical(pdf_rel.stem) == dxf_stem]
            if exact:
                return exact

            identity_matches = []
            for pdf_rel, record in level:
                if dxf_odoo and record.odoo_part == dxf_odoo:
                    identity_matches.append((pdf_rel, record))
                elif record.old_number and canonical(record.old_number) in dxf_stem:
                    identity_matches.append((pdf_rel, record))
            if identity_matches:
                return self._select_by_version(identity_matches, dxf_version)

            if dxf_filename_key:
                filename_matches = []
                for pdf_rel, record in level:
                    pdf_match = match_file_name(
                        pdf_rel.name, mapping.by_old, mapping.old_display
                    )
                    if (
                        pdf_match.state == "matched"
                        and pdf_match.old_number
                        and canonical(pdf_match.old_number) == dxf_filename_key
                    ):
                        filename_matches.append((pdf_rel, record))
                if filename_matches:
                    return self._select_by_version(filename_matches, dxf_version)

            if current == Path():
                break
            current = current.parent
        return []

    @staticmethod
    def _select_by_version(
        matches: list[tuple[Path, FileRecord]],
        dxf_version: int | None,
    ) -> list[tuple[Path, FileRecord]]:
        if dxf_version is not None:
            version_matches = [
                (pdf_rel, record)
                for pdf_rel, record in matches
                if DrawingTool._version_number(pdf_rel.name) == dxf_version
            ]
            if version_matches:
                return version_matches
        return matches

    def _classify_cad(
        self,
        source_path: Path,
        source_rel: Path,
        pdf_matches: list[tuple[Path, FileRecord]],
    ) -> FileRecord:
        label = source_path.suffix.lstrip(".").upper()
        cad_odoo = find_odoo_part(source_path.name)
        if cad_odoo:
            return FileRecord(
                source_path=source_path,
                source_rel=source_rel,
                directory_rel=source_rel.parent,
                classification=Classification.ALREADY_ODOO,
                odoo_part=cad_odoo,
                notes=[f"Odoo number found in {label} file name"],
            )
        if not pdf_matches:
            return FileRecord(
                source_path=source_path,
                source_rel=source_rel,
                directory_rel=source_rel.parent,
                classification=Classification.UNDER_REVIEW,
                subfolder=REVIEW_NOT_FOUND,
                notes=[f"No matching PDF found for {label}"],
            )
        if len(pdf_matches) > 1:
            return FileRecord(
                source_path=source_path,
                source_rel=source_rel,
                directory_rel=source_rel.parent,
                classification=Classification.UNDER_REVIEW,
                subfolder=REVIEW_MISMATCH,
                notes=["Multiple matching PDFs found: " + ", ".join(path.as_posix() for path, _record in pdf_matches)],
            )
        pdf_rel, pdf_record = pdf_matches[0]
        return FileRecord(
            source_path=source_path,
            source_rel=source_rel,
            directory_rel=source_rel.parent,
            classification=pdf_record.classification,
            odoo_part=pdf_record.odoo_part,
            old_number=pdf_record.old_number,
            subfolder=pdf_record.subfolder,
            notes=[f"Matched PDF: {pdf_rel.as_posix()}"],
        )

    def _classify_other(self, source_path: Path, source_rel: Path) -> FileRecord:
        return FileRecord(
            source_path=source_path,
            source_rel=source_rel,
            directory_rel=source_rel.parent,
            classification=Classification.OTHER,
            notes=["Copied without drawing-number matching"],
        )

    def _write_record(self, record: FileRecord, progress_done: int = 0, progress_total: int = 0) -> FileRecord:
        folder = self._destination_folder(record.source_rel, record)
        if record.classification is Classification.OUTPUT and record.source_path.suffix.lower() == ".pdf":
            output_name = output_file_name(record.odoo_part, record.source_path.name)
            if self.dry_run:
                record.output_rel = (folder / output_name).relative_to(self.output)
                return record
            temp_path = folder / f".processing_{uuid.uuid4().hex}.pdf"
            result = stamp_pdf(
                record.source_path,
                temp_path,
                record.odoo_part,
                record.old_number,
                page_callback=lambda stage, page, pages: self._progress(
                    "Writing PDFs", max(0, progress_done - 1) + page / max(1, pages), progress_total,
                    f"{stage} {record.file_name} ({progress_done}/{progress_total})", page, pages,
                ),
                should_cancel=self._should_cancel,
            )
            if result.cancelled:
                self.summary.cancelled = True
                temp_path.unlink(missing_ok=True)
                return record
            if not result.success:
                temp_path.unlink(missing_ok=True)
                record.classification = Classification.UNDER_REVIEW
                record.subfolder = REVIEW_MISMATCH
                record.notes.extend(result.notes)
                folder = self._destination_folder(record.source_rel, record)
                destination = self._unique_destination(folder / record.source_path.name)
                if not self.dry_run:
                    shutil.copy2(record.source_path, destination)
            else:
                destination = self._unique_destination(folder / output_name)
                if not self.dry_run:
                    os.replace(temp_path, destination)
                temp_path.unlink(missing_ok=True)
                record.verification_status = result.verification_status
                record.notes.extend(result.notes)
        else:
            is_cad = record.source_path.suffix.lower() in CAD_EXTENSIONS
            should_prefix = is_cad and (
                record.classification is Classification.OUTPUT
                or (
                    bool(record.odoo_part)
                    and find_odoo_part(record.source_path.name) != record.odoo_part
                )
            )
            name = (
                output_file_name(record.odoo_part, record.source_path.name)
                if should_prefix and record.odoo_part
                else record.source_path.name
            )
            destination = self._unique_destination(folder / name)
            if not self.dry_run:
                shutil.copy2(record.source_path, destination)
        record.output_rel = destination.relative_to(self.output)
        return record

    def _unique_destination(self, path: Path) -> Path:
        if not path.exists():
            return path
        for index in range(2, 10000):
            candidate = path.with_name(f"{path.stem} ({index}){path.suffix}")
            if not candidate.exists():
                return candidate
        raise ToolError(f"Could not create a unique file name for {path.name}")

    def _error_record(
        self,
        source_path: Path,
        source_rel: Path,
        relative_dir: Path,
        output_dir: Path,
        error: Exception,
    ) -> FileRecord:
        record = FileRecord(
            source_path=source_path,
            source_rel=source_rel,
            directory_rel=relative_dir,
            classification=Classification.UNDER_REVIEW,
            subfolder=REVIEW_MISMATCH,
            verification_status="FAILED",
            notes=[f"Unexpected error: {error}"],
        )
        return record

    def _write_reports(self, records: list[FileRecord]) -> None:
        self.summary.global_report = self.output / "report.csv"
        self._write_report(self.summary.global_report, [record.as_report_row() for record in records])

    def _write_duplicates_report(self, records: list[FileRecord], mapping: DrawingMap | None = None) -> None:
        groups: dict[tuple[str, Path, str], list[FileRecord]] = {}
        for record in records:
            if record.extension != ".pdf":
                continue
            if record.classification is Classification.OUTPUT:
                number_type = "old"
                number = record.old_number or self._filename_old_number(record.file_name, mapping)
                category = CATEGORY_NEW
            elif record.classification is Classification.ALREADY_ODOO:
                number_type = "odoo"
                number = find_odoo_part(record.file_name)
                category = CATEGORY_ALREADY
            else:
                continue
            if number:
                groups.setdefault((number_type, record.source_rel.parent, canonical(number)), []).append(record)
        rows: list[dict[str, str | int]] = []
        for (number_type, _folder, key), entries in groups.items():
            if len(entries) < 2:
                continue
            number = entries[0].old_number if number_type == "old" and entries[0].old_number else (
                self._filename_old_number(entries[0].file_name, mapping) if number_type == "old"
                else find_odoo_part(entries[0].file_name)
            )
            category = CATEGORY_NEW if number_type == "old" else CATEGORY_ALREADY
            for record in entries:
                rows.append({
                    "number_type": number_type,
                    "drawing_number": number,
                    "repeat_count": len(entries),
                    "category": category,
                    "output_relative_path": record.output_rel.as_posix() if record.output_rel else "",
                    "source_relative_path": record.source_rel.as_posix(),
                })
        self._write_report(self.output / "duplicates_report.csv", rows, DUPLICATES_REPORT_FIELDS)

    @staticmethod
    def _filename_old_number(file_name: str, mapping: DrawingMap | None = None) -> str:
        stem = Path(file_name).stem
        pattern = re.compile(r"(?<![A-Za-z0-9])([A-Za-z0-9]+(?:[-_.][A-Za-z0-9]+){2,})(?![A-Za-z0-9])")
        for match in pattern.finditer(stem):
            candidate = match.group(1)
            if mapping is None:
                return candidate
            cut_points = [index for index, char in enumerate(candidate) if char in "-_."]
            for cut in [len(candidate), *reversed(cut_points)]:
                trial = candidate[:cut].rstrip("-_.")
                if trial and canonical(trial) in mapping.by_old:
                    return trial
        return ""

    def _write_empty_directory_outputs(self, source_root: Path) -> None:
        for directory, dirnames, _filenames in os.walk(source_root):
            dirnames[:] = sorted(
                name for name in dirnames
                if name.casefold() != "old files" and name.casefold() != "output"
            )
            relative_dir = Path(directory).relative_to(source_root)
            mirror = self._mirror_rel(relative_dir)
            for category in (CATEGORY_ALREADY, CATEGORY_NEW):
                (self.output / category / mirror).mkdir(parents=True, exist_ok=True)
            for reason in (REVIEW_MISMATCH, REVIEW_NOT_FOUND):
                (self.output / CATEGORY_REVIEW / reason / mirror).mkdir(parents=True, exist_ok=True)

    @staticmethod
    def _write_report(path: Path, rows: list[dict], fields: list[str] | None = None) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", newline="", encoding="utf-8-sig") as handle:
            writer = csv.DictWriter(handle, fieldnames=fields or REPORT_FIELDS)
            writer.writeheader()
            writer.writerows(rows)
