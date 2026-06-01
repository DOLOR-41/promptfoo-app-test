# Load HF_TOKEN (and other vars) from assignment root .env, then run promptfoo.
$ErrorActionPreference = "Stop"
$root = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
$envFile = Join-Path $root ".env"
if (Test-Path $envFile) {
    Get-Content $envFile | ForEach-Object {
        if ($_ -match '^\s*([^#][^=]+)=(.*)$') {
            $name = $matches[1].Trim()
            $value = $matches[2].Trim().Trim('"')
            Set-Item -Path "env:$name" -Value $value
        }
    }
}

$python312 = Join-Path $env:LOCALAPPDATA "Programs\Python\Python312\python.exe"
if (Test-Path $python312) {
    $env:PROMPTFOO_PYTHON = $python312
}

if ($env:HF_TOKEN) {
    $env:OPENAI_API_KEY = $env:HF_TOKEN
} elseif (-not (Test-Path $envFile)) {
    Write-Warning "No .env at $envFile — set HF_TOKEN before running promptfoo."
} else {
    Write-Warning "HF_TOKEN missing in $envFile — llm-rubric grading will fail."
}

Set-Location (Split-Path $PSScriptRoot -Parent)
npx promptfoo eval @args
