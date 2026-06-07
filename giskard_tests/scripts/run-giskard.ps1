# run-giskard.ps1  -  launcher for the Giskard scans on Windows.
# Loads HF_TOKEN from the repo-root .env, forces UTF-8 output, and runs a scan.
# A `#` starts a comment; `$name` is a variable; `&` runs a program.
#
# Usage:
#   .\scripts\run-giskard.ps1 rag      # scan the RAG app
#   .\scripts\run-giskard.ps1 agent    # scan the agent app
#   .\scripts\run-giskard.ps1          # defaults to rag
$ErrorActionPreference = "Stop"

# Folder paths: $PSScriptRoot is this script's folder (giskard_tests/scripts).
$suiteDir = Split-Path $PSScriptRoot -Parent   # -> giskard_tests
$root = Split-Path $suiteDir -Parent           # -> repo root
$envFile = Join-Path $root ".env"

# Load .env (NAME=VALUE lines) into this process's environment.
if (Test-Path $envFile) {
    Get-Content $envFile | ForEach-Object {
        if ($_ -match '^\s*([^#][^=]+)=(.*)$') {
            $name = $matches[1].Trim()
            $value = $matches[2].Trim().Trim('"')
            Set-Item -Path "env:$name" -Value $value
        }
    }
} else {
    Write-Warning "No .env at $envFile - set HF_TOKEN before running."
}

# Force UTF-8 so any emoji in console output doesn't crash a cp1252 terminal.
$env:PYTHONUTF8 = "1"
$env:PYTHONIOENCODING = "utf-8"

# Prefer the repo's Python 3.12; otherwise whatever 'python' is on PATH.
$python = Join-Path $env:LOCALAPPDATA "Programs\Python\Python312\python.exe"
if (-not (Test-Path $python)) { $python = "python" }

# Which app to scan (first argument; default "rag").
$which = if ($args.Count -gt 0) { $args[0] } else { "rag" }

if ($which -eq "rag") {
    Write-Host "`n=== Giskard scan: RAG app ===" -ForegroundColor Cyan
    & $python (Join-Path $suiteDir "scan_rag.py")
} elseif ($which -eq "agent") {
    Write-Host "`n=== Giskard scan: agent app ===" -ForegroundColor Cyan
    & $python (Join-Path $suiteDir "scan_agent.py")
} else {
    Write-Warning "Unknown target '$which'. Use 'rag' or 'agent'."
}
