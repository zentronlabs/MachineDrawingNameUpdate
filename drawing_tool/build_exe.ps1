$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $root

python -m PyInstaller `
    --noconfirm `
    --clean `
    --onedir `
    --windowed `
    --noupx `
    --name DrawingRenameTool `
    --paths $root `
    --hidden-import tkinter.scrolledtext `
    --exclude-module pymupdf.layout `
    --exclude-module pymupdf4llm `
    --exclude-module onnxruntime `
    --exclude-module torch `
    --exclude-module pandas `
    --exclude-module matplotlib `
    --exclude-module IPython `
    --exclude-module pytest `
    main.py

Write-Host ""
Write-Host "Built: $root\dist\DrawingRenameTool\DrawingRenameTool.exe"
Write-Host "Distribute the complete dist\DrawingRenameTool folder, not only the EXE."
