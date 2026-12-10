from __future__ import annotations

import os
import queue
import subprocess
import threading
import time
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from tkinter.scrolledtext import ScrolledText

from .models import ProgressUpdate, RunSummary
from .pipeline import DrawingTool


class DrawingToolApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Drawing Rename and Stamp Tool")
        self.root.geometry("940x680")
        self.root.minsize(780, 560)
        self.queue: queue.Queue = queue.Queue()
        self.worker: threading.Thread | None = None
        self.cancel_event = threading.Event()

        self.source_var = tk.StringVar()
        self.excel_var = tk.StringVar()
        self.output_var = tk.StringVar()
        self.dry_run_var = tk.BooleanVar(value=False)
        self.status_var = tk.StringVar(value="Ready")
        self.detail_var = tk.StringVar(value="")
        self.last_progress_at = 0.0
        self.last_watchdog_at = 0.0
        self.target_percent = 0.0
        self.shown_percent = 0.0
        self.bar_mode = "determinate"
        self.current_work = ""
        self.hidden_log_buffer: list[str] = []
        self.running = False
        self.minimized = False

        self._build()
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self.root.bind("<Unmap>", self._on_unmap)
        self.root.bind("<Map>", self._on_map)
        self.root.after(50, self._render_tick)
        self.root.after(50, self._poll)

    def _build(self) -> None:
        style = ttk.Style(self.root)
        style.theme_use("clam")
        background = "#f4f7fb"
        card = "#ffffff"
        ink = "#172033"
        muted = "#667085"
        accent = "#2563eb"
        self.root.configure(bg=background)
        style.configure("TFrame", background=background)
        style.configure("Card.TFrame", background=card, relief="flat")
        style.configure("Header.TFrame", background="#172554")
        style.configure("Title.TLabel", background="#172554", foreground="#ffffff", font=("Segoe UI", 18, "bold"))
        style.configure("Subtitle.TLabel", background="#172554", foreground="#bfdbfe", font=("Segoe UI", 9))
        style.configure("TLabel", background=background, foreground=ink, font=("Segoe UI", 9))
        style.configure("Muted.TLabel", background=background, foreground=muted, font=("Segoe UI", 8))
        style.configure("TEntry", padding=7)
        style.configure("TButton", padding=(12, 7), font=("Segoe UI", 9, "bold"))
        style.configure("Accent.TButton", background=accent, foreground="#ffffff", padding=(16, 8), font=("Segoe UI", 10, "bold"))
        style.map("Accent.TButton", background=[("active", "#1d4ed8")])
        style.configure("Horizontal.TProgressbar", troughcolor="#dbeafe", background=accent, thickness=10)

        main = ttk.Frame(self.root, padding=18)
        main.grid(row=0, column=0, sticky="nsew")
        self.root.rowconfigure(0, weight=1)
        self.root.columnconfigure(0, weight=1)
        main.columnconfigure(1, weight=1)
        main.rowconfigure(10, weight=1)

        header = ttk.Frame(main, style="Header.TFrame", padding=(18, 14))
        header.grid(row=0, column=0, columnspan=3, sticky="ew", pady=(0, 14))
        header.columnconfigure(0, weight=1)
        ttk.Label(header, text="Drawing Rename Studio", style="Title.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(header, text="PDF-first matching  |  Excel mapping  |  DXF companion handling", style="Subtitle.TLabel").grid(
            row=1, column=0, sticky="w", pady=(3, 0)
        )

        ttk.Label(main, text="Drawings ZIP or folder:").grid(row=1, column=0, sticky="w", pady=6)
        ttk.Entry(main, textvariable=self.source_var).grid(row=1, column=1, sticky="ew", padx=10, pady=6)
        source_buttons = ttk.Frame(main)
        source_buttons.grid(row=1, column=2, sticky="e")
        ttk.Button(source_buttons, text="ZIP...", width=8, command=self._browse_zip).pack(side="left")
        ttk.Button(source_buttons, text="Folder...", width=9, command=self._browse_source_folder).pack(
            side="left", padx=(4, 0)
        )

        ttk.Label(main, text="Odoo Excel mapping:").grid(row=2, column=0, sticky="w", pady=6)
        ttk.Entry(main, textvariable=self.excel_var).grid(row=2, column=1, sticky="ew", padx=10, pady=6)
        ttk.Button(main, text="Browse...", command=self._browse_excel).grid(row=2, column=2, sticky="e")

        ttk.Label(main, text="Output root:").grid(row=3, column=0, sticky="w", pady=6)
        ttk.Entry(main, textvariable=self.output_var).grid(row=3, column=1, sticky="ew", padx=10, pady=6)
        ttk.Button(main, text="Browse...", command=self._browse_output).grid(row=3, column=2, sticky="e")

        options = ttk.Frame(main)
        options.grid(row=4, column=0, columnspan=3, sticky="w", pady=(12, 4))
        ttk.Checkbutton(options, text="Dry run", variable=self.dry_run_var).pack(side="left")
        ttk.Label(options, text="Classify only; write nothing.", style="Muted.TLabel").pack(
            side="left", padx=(8, 0)
        )

        actions = ttk.Frame(main)
        actions.grid(row=5, column=0, columnspan=3, sticky="ew", pady=(12, 6))
        self.start_button = ttk.Button(actions, text="Start processing", style="Accent.TButton", command=self._start)
        self.start_button.pack(side="left")
        self.cancel_button = ttk.Button(
            actions, text="Cancel", command=self._cancel, state="disabled"
        )
        self.cancel_button.pack(side="left", padx=(8, 0))
        ttk.Button(actions, text="Open Output", command=self._open_output).pack(
            side="left", padx=(8, 0)
        )

        progress_frame = ttk.Frame(main)
        progress_frame.grid(row=6, column=0, columnspan=3, sticky="ew", pady=(10, 4))
        progress_frame.columnconfigure(0, weight=1)
        self.progress = ttk.Progressbar(progress_frame, mode="determinate", maximum=100)
        self.progress.grid(row=0, column=0, sticky="ew")
        ttk.Label(progress_frame, textvariable=self.status_var, width=38, anchor="e").grid(
            row=0, column=1, padx=(8, 0)
        )
        ttk.Label(main, textvariable=self.detail_var, style="Muted.TLabel").grid(
            row=7, column=0, columnspan=3, sticky="w"
        )

        self.summary_var = tk.StringVar(value="Ready for a run")
        ttk.Label(main, textvariable=self.summary_var, style="Muted.TLabel").grid(
            row=8, column=0, columnspan=3, sticky="w", pady=(6, 4)
        )

        ttk.Label(main, text="Activity log").grid(row=9, column=0, columnspan=3, sticky="w", pady=(8, 2))
        log_frame = ttk.Frame(main)
        log_frame.grid(row=10, column=0, columnspan=3, sticky="nsew")
        log_frame.rowconfigure(0, weight=1)
        log_frame.columnconfigure(0, weight=1)
        self.log = ScrolledText(
            log_frame,
            height=20,
            wrap="word",
            state="disabled",
            font=("Cascadia Mono", 9),
        )
        self.log.grid(row=0, column=0, sticky="nsew")

    def _append_log(self, message: str) -> None:
        self._append_log_batch([message])

    def _append_log_batch(self, messages: list[str]) -> None:
        if not messages:
            return
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.log.configure(state="normal")
        self.log.insert("end", "".join(f"[{timestamp}] {message}\n" for message in messages))
        line_count = int(self.log.index("end-1c").split(".")[0])
        if line_count > 5000:
            self.log.delete("1.0", "1001.0")
        self.log.see("end")
        self.log.configure(state="disabled")

    def _browse_zip(self) -> None:
        initial = self._initial_dir(self.source_var.get())
        path = filedialog.askopenfilename(
            title="Select drawings ZIP",
            initialdir=initial,
            filetypes=[("ZIP archives", "*.zip"), ("All files", "*.*")],
        )
        if path:
            self.source_var.set(path)

    def _browse_source_folder(self) -> None:
        initial = self._initial_dir(self.source_var.get())
        path = filedialog.askdirectory(title="Select drawings folder", initialdir=initial)
        if path:
            self.source_var.set(path)

    def _browse_excel(self) -> None:
        initial = self._initial_dir(self.excel_var.get())
        path = filedialog.askopenfilename(
            title="Select Odoo mapping workbook",
            initialdir=initial,
            filetypes=[("Excel workbooks", "*.xlsx *.xlsm"), ("All files", "*.*")],
        )
        if path:
            self.excel_var.set(path)

    def _browse_output(self) -> None:
        initial = self._initial_dir(self.output_var.get())
        path = filedialog.askdirectory(title="Select output root", initialdir=initial)
        if path:
            self.output_var.set(path)

    @staticmethod
    def _initial_dir(value: str) -> str:
        if not value:
            return str(Path.cwd())
        path = Path(value)
        if path.is_file():
            return str(path.parent)
        if path.is_dir():
            return str(path)
        return str(path.parent if path.parent.exists() else Path.cwd())

    def _start(self) -> None:
        if self.worker and self.worker.is_alive():
            return
        source = self.source_var.get().strip()
        excel = self.excel_var.get().strip()
        output = self.output_var.get().strip()
        if not source or not excel or not output:
            messagebox.showwarning(
                "Missing path",
                "Select the drawings path, Excel mapping, and output root before starting.",
            )
            return

        self.start_button.configure(state="disabled")
        self.cancel_button.configure(state="normal")
        self.progress.configure(value=0)
        self.status_var.set("Starting...")
        self.cancel_event.clear()
        self.running = True
        self.last_progress_at = time.monotonic()
        self.last_watchdog_at = self.last_progress_at
        self.target_percent = 0.0
        self.shown_percent = 0.0
        self.bar_mode = "determinate"
        self._append_log("Starting run")
        self._append_log(f"Source: {source}")
        self._append_log(f"Excel: {excel}")
        self._append_log(f"Output: {output}")
        self._append_log(f"Dry run: {'yes' if self.dry_run_var.get() else 'no'}")

        self.worker = threading.Thread(
            target=self._run_worker,
            args=(source, excel, output, self.dry_run_var.get()),
            daemon=True,
        )
        self.worker.start()

    def _run_worker(
        self,
        source: str,
        excel: str,
        output: str,
        dry_run: bool,
    ) -> None:
        try:
            summary = DrawingTool(
                source=Path(source),
                excel=Path(excel),
                output=Path(output),
                dry_run=dry_run,
                log=lambda message: self.queue.put(("log", message)),
                progress=lambda update: self.queue.put(("progress", update)),
                should_cancel=self.cancel_event.is_set,
            ).run()
            self.queue.put(("done", (summary, None)))
        except Exception as exc:
            self.queue.put(("done", (None, exc)))

    def _cancel(self) -> None:
        self.cancel_event.set()
        self.cancel_button.configure(state="disabled")
        self.status_var.set("Cancelling...")
        self._append_log("Cancellation requested; stopping after the current file")

    def _poll(self) -> None:
        latest_progress = None
        log_lines: list[str] = []
        handled = 0
        try:
            while handled < 120:
                kind, payload = self.queue.get_nowait()
                handled += 1
                if kind == "log":
                    log_lines.append(str(payload))
                elif kind == "progress":
                    latest_progress = payload
                elif kind == "done":
                    summary, error = payload
                    self._handle_done(summary, error)
        except queue.Empty:
            pass
        if log_lines:
            if self.minimized:
                self.hidden_log_buffer.extend(log_lines)
            else:
                pending = self.hidden_log_buffer + log_lines
                self.hidden_log_buffer.clear()
                self._append_log_batch(pending[:300])
                if len(pending) > 300:
                    self.hidden_log_buffer.extend(pending[300:])
        if latest_progress is not None:
            self._handle_progress(latest_progress)
        self.root.after(50, self._poll)

    def _render_tick(self) -> None:
        now = time.monotonic()
        if self.running:
            idle = now - self.last_progress_at
            if idle > 3 and self.bar_mode != "indeterminate":
                self.progress.stop()
                self.progress.configure(mode="indeterminate")
                self.progress.start(12)
                self.bar_mode = "indeterminate"
                self.status_var.set("Working... (this file is taking longer than usual)")
            elif idle <= 3 and self.bar_mode == "indeterminate":
                self.progress.stop()
                self.progress.configure(mode="determinate")
                self.bar_mode = "determinate"
            if self.bar_mode == "determinate" and not self.minimized:
                delta = self.target_percent - self.shown_percent
                self.shown_percent = self.target_percent if abs(delta) < 0.2 else self.shown_percent + delta * 0.2
                self.progress.configure(value=self.shown_percent)
            if now - self.last_watchdog_at >= 10 and self.current_work:
                self._append_log(f"Still working on {self.current_work}")
                self.last_watchdog_at = now
        if not self.minimized and self.hidden_log_buffer:
            self._append_log_batch(self.hidden_log_buffer[:300])
            del self.hidden_log_buffer[:300]
        self.root.after(50, self._render_tick)

    def _on_unmap(self, _event=None) -> None:
        self.minimized = True

    def _on_map(self, _event=None) -> None:
        self.minimized = False

    def _handle_progress(self, update: ProgressUpdate) -> None:
        now = time.monotonic()
        self.last_progress_at = now
        if update.message != self.current_work:
            self.current_work = update.message
            self.last_watchdog_at = now
        self.target_percent = max(self.target_percent, update.percent)
        if self.bar_mode == "indeterminate":
            self.progress.stop()
            self.progress.configure(mode="determinate")
            self.bar_mode = "determinate"
        location = f"Page {update.page}/{update.pages}" if update.pages else ""
        self.status_var.set(f"{update.percent:5.1f}%  {update.phase}")
        self.detail_var.set(f"{update.message}  {update.done}/{update.total}  {location}  Elapsed {update.elapsed:.0f}s")

    def _handle_done(self, summary: RunSummary | None, error: Exception | None) -> None:
        self.start_button.configure(state="normal")
        self.cancel_button.configure(state="disabled")
        self.running = False
        self.progress.stop()
        self.target_percent = 100.0 if summary and not summary.cancelled else self.target_percent
        self.shown_percent = self.target_percent
        self.progress.configure(mode="determinate")
        if error is not None:
            self.progress.configure(value=0)
            self.status_var.set("Failed")
            self.summary_var.set("Run failed. See the activity log for details.")
            self._append_log(f"ERROR: {error}")
            messagebox.showerror("Run failed", str(error))
            return

        assert summary is not None
        if summary.dry_run:
            self.progress.configure(value=100)
            self.status_var.set("Dry run complete")
        elif summary.cancelled:
            self.status_var.set("Cancelled")
        else:
            self.progress.configure(value=100)
            self.status_var.set("Finished")

        self.summary_var.set(
            f"Output {summary.output_files}  |  Review {summary.under_review_files}  |  "
            f"Already Odoo {summary.already_odoo_files}  |  Errors {summary.errors}"
        )

        message = (
            f"Output: {summary.output_files}\n"
            f"Under review: {summary.under_review_files}\n"
            f"Already Odoo: {summary.already_odoo_files}\n"
            f"Ignored: {summary.ignored_files}\n"
            f"Errors: {summary.errors}"
        )
        if summary.dry_run:
            message += "\n\nDry run: no output was written."
        elif summary.global_report:
            message += f"\n\nReport:\n{summary.global_report}"
            message += f"\nDuplicates report:\n{summary.global_report.parent / 'duplicates_report.csv'}"

        if summary.cancelled:
            messagebox.showwarning("Cancelled", message)
        elif summary.errors:
            messagebox.showwarning("Finished with errors", message)
        else:
            messagebox.showinfo("Finished", message)

    def _open_output(self) -> None:
        value = self.output_var.get().strip()
        if not value:
            messagebox.showinfo("Open output", "Select an output root first.")
            return
        path = Path(value) / "Output"
        if not path.exists():
            messagebox.showinfo("Open output", "The output root does not exist yet.")
            return
        try:
            if os.name == "nt":
                os.startfile(path)  # type: ignore[attr-defined]
            elif os.name == "posix":
                subprocess.Popen(["xdg-open", str(path)])
            else:
                messagebox.showinfo("Open output", str(path))
        except Exception as exc:
            messagebox.showerror("Could not open output", str(exc))

    def _on_close(self) -> None:
        if self.worker and self.worker.is_alive():
            if not messagebox.askyesno(
                "Run in progress",
                "A run is still in progress. Cancel it and close the window?",
            ):
                return
            self.cancel_event.set()
        self.root.destroy()


def run_gui() -> None:
    root = tk.Tk()
    DrawingToolApp(root)
    root.mainloop()
