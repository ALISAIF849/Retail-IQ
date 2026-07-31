# Bootstraps a local development environment for RetailIQ on Windows.
# Usage: ./scripts/setup_dev_env.ps1

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot

Write-Host "Creating virtual environment (.venv)..."
python -m venv (Join-Path $RepoRoot ".venv")

Write-Host "Installing dependencies..."
& (Join-Path $RepoRoot ".venv\Scripts\pip.exe") install --upgrade pip
& (Join-Path $RepoRoot ".venv\Scripts\pip.exe") install -r (Join-Path $RepoRoot "requirements.txt")

$EnvFile = Join-Path $RepoRoot ".env"
$EnvExample = Join-Path $RepoRoot ".env.example"
if (-not (Test-Path $EnvFile)) {
    Copy-Item $EnvExample $EnvFile
    Write-Host "Created .env from .env.example — edit it with real local values."
} else {
    Write-Host ".env already exists — leaving it untouched."
}

Write-Host "Done. Activate the environment with: .venv\Scripts\Activate.ps1"
