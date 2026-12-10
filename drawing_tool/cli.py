from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from .pipeline import DrawingTool, ToolError
from .models import RunSummary


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Rename and stamp PDF/DXF drawings from an Odoo mapping workbook.",
    )
    parser.add_argument("--source", required=True, type=Path, help="Source ZIP archive or folder")
    parser.add_argument("--excel", required=True, type=Path, help="Odoo mapping Excel workbook")
    parser.add_argument("--output", required=True, type=Path, help="Output root folder")
    parser.add_argument("--dry-run", action="store_true", help="Classify files without writing output")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return parser


def _print_summary(summary: RunSummary) -> None:
    print()
    print("Summary")
    print(f"  Processed:    {summary.total_files}")
    print(f"  Output:       {summary.output_files}")
    print(f"  Under review: {summary.under_review_files}")
    print(f"  Already Odoo: {summary.already_odoo_files}")
    print(f"  Other files:  {summary.other_files}")
    print(f"  Ignored:      {summary.ignored_files}")
    print(f"  Errors:       {summary.errors}")
    if summary.dry_run:
        print("  Dry run:      no output written")
    elif summary.global_report:
        print(f"  Report:       {summary.global_report}")
        print(f"  Duplicates:   {summary.global_report.parent / 'duplicates_report.csv'}")
    if summary.cancelled:
        print("  Cancelled:    yes")


def _print_progress(update) -> None:
    if update.done == update.total or update.done % 50 == 0 or update.page:
        page = f" page {update.page}/{update.pages}" if update.pages else ""
        print(f"{update.percent:5.1f}% {update.phase}: {update.message}{page}", flush=True)


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        summary = DrawingTool(
            source=args.source,
            excel=args.excel,
            output=args.output,
            dry_run=args.dry_run,
            log=lambda message: print(message, flush=True),
            progress=_print_progress,
            should_cancel=lambda: False,
        ).run()
    except ToolError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("\nCancelled by user.", file=sys.stderr)
        return 130
    except Exception as exc:
        print(f"Unexpected error: {exc}", file=sys.stderr)
        return 1

    _print_summary(summary)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
