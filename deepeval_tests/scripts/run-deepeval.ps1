# run-deepeval.ps1  -  convenience launcher for the DeepEval suites on Windows.
# It loads HF_TOKEN from the repo-root .env, forces UTF-8 output (DeepEval's
# tables use emoji that crash a default Windows console), and runs the scripts.
#
# In PowerShell, a `#` starts a comment. `$name` is a variable. `&` runs a program.
#
# Usage:
#   .\scripts\run-deepeval.ps1            # run both suites
#   .\scripts\run-deepeval.ps1 rag        # RAG suite only
#   .\scripts\run-deepeval.ps1 agent      # agent suite only

# Stop the whole script if any command errors (instead of stumbling onward).
$ErrorActionPreference = "Stop"

# Work out folder paths. $PSScriptRoot = the folder THIS script lives in
# (deepeval_tests/scripts). Split-Path ... -Parent walks one folder up.
$suiteDir = Split-Path $PSScriptRoot -Parent   # -> deepeval_tests
$root = Split-Path $suiteDir -Parent           # -> repo root
$envFile = Join-Path $root ".env"              # -> repo-root/.env

# Load the .env file line by line into this process's environment variables.
if (Test-Path $envFile) {                                  # only if the .env exists...
    Get-Content $envFile | ForEach-Object {                # read each line, one at a time...
        # This regex matches lines shaped like  NAME=VALUE  (ignoring # comments).
        if ($_ -match '^\s*([^#][^=]+)=(.*)$') {
            $name = $matches[1].Trim()                     # text before the '='  (the var name)
            $value = $matches[2].Trim().Trim('"')          # text after  the '='  (the value)
            Set-Item -Path "env:$name" -Value $value       # set it as an environment variable.
        }
    }
} else {
    Write-Warning "No .env at $envFile - set HF_TOKEN before running."
}

# Force UTF-8 so DeepEval's emoji output doesn't crash the cp1252 Windows console,
# and opt out of telemetry. `$env:NAME = "value"` sets an env var in PowerShell.
$env:PYTHONUTF8 = "1"
$env:PYTHONIOENCODING = "utf-8"
$env:DEEPEVAL_TELEMETRY_OPT_OUT = "YES"

# Prefer the Python 3.12 install used elsewhere in this repo; otherwise just
# trust whatever `python` is on PATH.
$python = Join-Path $env:LOCALAPPDATA "Programs\Python\Python312\python.exe"
if (-not (Test-Path $python)) { $python = "python" }

# Decide which suite(s) to run, based on the first argument passed to the script.
# $args is the list of arguments; if none given, default to "both".
$which = if ($args.Count -gt 0) { $args[0] } else { "both" }

# Run the RAG suite if asked for "rag" or "both".
if ($which -eq "rag" -or $which -eq "both") {
    Write-Host "`n=== RAG DeepEval suite ===" -ForegroundColor Cyan   # "`n" = a newline.
    & $python (Join-Path $suiteDir "test_rag_deepeval.py")            # & runs python on the script.
}
# Run the agent suite if asked for "agent" or "both".
if ($which -eq "agent" -or $which -eq "both") {
    Write-Host "`n=== Agent DeepEval suite ===" -ForegroundColor Cyan
    & $python (Join-Path $suiteDir "test_agent_deepeval.py")
}
