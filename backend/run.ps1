$ErrorActionPreference = "Stop"

$python = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"

if (-not (Test-Path -LiteralPath $python)) {
    Write-Error "Missing backend virtual environment. Create it first with: & 'C:\Users\Arter\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe' -m venv .venv"
}

& $python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
