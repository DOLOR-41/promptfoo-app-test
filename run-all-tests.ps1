# run-all-tests.ps1  -  run EVERY test layer for both apps, one after another.
#
# Layers, in order (cheap/fast first, expensive/slow last):
#   1. promptfoo   - correctness on curated examples       (RAG, agent)
#   2. DeepEval    - retrieval & tool-use quality metrics  (RAG, agent)
#   3. Giskard     - adversarial / vulnerability scan      (RAG, agent)
#
# Each step runs even if a previous one fails (so one 402/credit error doesn't
# stop the rest). A pass/fail summary is printed at the end.
#
# Usage:
#   .\run-all-tests.ps1                 # run all six
#   .\run-all-tests.ps1 promptfoo       # only the promptfoo layer
#   .\run-all-tests.ps1 deepeval        # only the DeepEval layer
#   .\run-all-tests.ps1 giskard         # only the Giskard layer
#
# (If PowerShell blocks the script:  Set-ExecutionPolicy -Scope Process Bypass )

# Keep going after a failing command instead of aborting the whole script.
$ErrorActionPreference = "Continue"

$root = $PSScriptRoot                       # this script lives at the repo root.
$envFile = Join-Path $root ".env"

# --- Load .env into the environment (NAME=VALUE lines) ----------------------
if (Test-Path $envFile) {
    Get-Content $envFile | ForEach-Object {
        if ($_ -match '^\s*([^#][^=]+)=(.*)$') {
            $name = $matches[1].Trim()
            $value = $matches[2].Trim().Trim('"')
            Set-Item -Path "env:$name" -Value $value
        }
    }
} else {
    Write-Warning "No .env at $envFile - HF_TOKEN-dependent tests will fail."
}

# promptfoo's llm-rubric grader reads OPENAI_API_KEY; reuse the HF token for it.
if ($env:HF_TOKEN) { $env:OPENAI_API_KEY = $env:HF_TOKEN }

# Force UTF-8 so DeepEval/Giskard emoji output doesn't crash the console.
$env:PYTHONUTF8 = "1"
$env:PYTHONIOENCODING = "utf-8"
$env:DEEPEVAL_TELEMETRY_OPT_OUT = "YES"

# Prefer the repo's Python 3.12; else whatever 'python' is on PATH.
$python = Join-Path $env:LOCALAPPDATA "Programs\Python\Python312\python.exe"
if (-not (Test-Path $python)) { $python = "python" }

# Which layer(s) to run (first arg; default "all").
$which = if ($args.Count -gt 0) { $args[0].ToLower() } else { "all" }

# Collect results here for the final summary.
$results = [ordered]@{}

# --- Helper: run one step, time it, record pass/fail ------------------------
function Invoke-Step {
    param([string]$Label, [scriptblock]$Action)

    Write-Host ""
    Write-Host ("=" * 70) -ForegroundColor DarkGray
    Write-Host ">>> $Label" -ForegroundColor Cyan
    Write-Host ("=" * 70) -ForegroundColor DarkGray

    $global:LASTEXITCODE = 0
    $start = Get-Date
    try {
        & $Action                                   # run the actual command(s).
        $ok = ($LASTEXITCODE -eq 0)                 # native tools report status here.
    } catch {
        Write-Host $_.Exception.Message -ForegroundColor Red
        $ok = $false
    }
    $secs = [int]((Get-Date) - $start).TotalSeconds
    $results[$Label] = if ($ok) { "PASS ($secs s)" } else { "FAIL ($secs s)" }
}

# --- Layer 1: promptfoo -----------------------------------------------------
if ($which -eq "all" -or $which -eq "promptfoo") {
    Invoke-Step "promptfoo - RAG" {
        Push-Location (Join-Path $root "rag"); npx promptfoo eval; Pop-Location
    }
    Invoke-Step "promptfoo - agent" {
        Push-Location (Join-Path $root "agent"); npx promptfoo eval; Pop-Location
    }
}

# --- Layer 2: DeepEval ------------------------------------------------------
if ($which -eq "all" -or $which -eq "deepeval") {
    Invoke-Step "DeepEval - RAG" {
        & $python (Join-Path $root "deepeval_tests\test_rag_deepeval.py")
    }
    Invoke-Step "DeepEval - agent" {
        & $python (Join-Path $root "deepeval_tests\test_agent_deepeval.py")
    }
}

# --- Layer 3: Giskard -------------------------------------------------------
if ($which -eq "all" -or $which -eq "giskard") {
    Invoke-Step "Giskard - RAG" {
        & $python (Join-Path $root "giskard_tests\scan_rag.py")
    }
    Invoke-Step "Giskard - agent" {
        & $python (Join-Path $root "giskard_tests\scan_agent.py")
    }
}

# --- Final summary ----------------------------------------------------------
Write-Host ""
Write-Host ("=" * 70) -ForegroundColor DarkGray
Write-Host "SUMMARY" -ForegroundColor Yellow
Write-Host ("=" * 70) -ForegroundColor DarkGray
foreach ($k in $results.Keys) {
    $status = $results[$k]
    $color = if ($status -like "PASS*") { "Green" } else { "Red" }
    Write-Host ("{0,-22} {1}" -f $k, $status) -ForegroundColor $color
}
Write-Host ""
Write-Host "Giskard HTML reports (if generated): giskard_tests\giskard_report_*.html"
