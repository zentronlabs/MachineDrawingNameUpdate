from __future__ import annotations

import sys

def _show_startup_error(error: Exception) -> None:
    message = (
        "DrawingRenameTool could not start its PDF engine.\n\n"
        f"{error}\n\n"
        "Windows Application Control may be blocking the bundled MuPDF DLL. "
        "Copy the complete application folder to a trusted location or ask IT "
        "to allow _mupdf."
    )
    print(message, file=sys.stderr)

from .cli import main


if __name__ == "__main__":
    if len(sys.argv) == 1:
        try:
            from .gui import run_gui
        except (ImportError, OSError) as exc:
            _show_startup_error(exc)
            raise SystemExit(1)

        run_gui()
    else:
        try:
            raise SystemExit(main())
        except (ImportError, OSError) as exc:
            _show_startup_error(exc)
            raise SystemExit(1)
