import sys


def _show_startup_error(error: Exception) -> None:
    message = (
        "DrawingRenameTool could not start its PDF engine.\n\n"
        f"{error}\n\n"
        "This is usually caused by Windows Application Control blocking "
        "the bundled MuPDF DLL. Copy the complete DrawingRenameTool folder "
        "to a trusted location such as C:\\Program Files\\DrawingRenameTool "
        "or ask IT to allow the bundled _mupdf DLL."
    )
    if len(sys.argv) > 1:
        print(message, file=sys.stderr)
        return
    try:
        import tkinter as tk
        from tkinter import messagebox

        root = tk.Tk()
        root.withdraw()
        messagebox.showerror("DrawingRenameTool could not start", message)
        root.destroy()
    except Exception:
        print(message, file=sys.stderr)


if len(sys.argv) > 1:
    try:
        from drawing_tool.cli import main
    except (ImportError, OSError) as exc:
        _show_startup_error(exc)
        raise SystemExit(1)
    raise SystemExit(main())
else:
    try:
        from drawing_tool.gui import run_gui
    except (ImportError, OSError) as exc:
        _show_startup_error(exc)
        raise SystemExit(1)
    run_gui()
