# Windows deployment

The distributable is built as an **onedir** application so PyMuPDF's native
DLLs are loaded from the application folder instead of a temporary PyInstaller
`_MEI` directory.

Distribute the entire folder:

```text
dist/DrawingRenameTool/
```

Do not copy only `DrawingRenameTool.exe`; the `_internal` folder and its DLLs
are required. On a managed PC, copy the folder to a trusted location such as
`C:\Program Files\DrawingRenameTool` if permitted by IT.

The application bundles Python and its required modules. Python does not need
to be installed separately. If Windows still reports that `_mupdf` was blocked,
the computer's Application Control/Code Integrity policy must allow the native
DLL or the application must be code-signed by the organisation.
