<#
.SYNOPSIS
    Idempotent Windows development bootstrap script for Xerxes.
.DESCRIPTION
    Verifies required tools (uv, node, pnpm), syncs Python dependencies via uv,
    installs Xerxes Studio dependencies via pnpm, and ensures runtime directories exist.
    Does not require Administrator privileges and never installs Raspberry Pi Linux-only extras.
#>

$ErrorActionPreference = "Stop"

function Write-Step {
    param([string]$Message)
    Write-Host "`n==> $Message" -ForegroundColor Cyan
}

function Ensure-Command {
    param(
        [string]$Name,
        [string]$Hint
    )
    if (-not (Get-Command $Name -ErrorAction SilentlyContinue)) {
        Write-Error "Required tool '$Name' was not found in PATH. $Hint"
        exit 1
    }
}

$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..\..")
Push-Location $RepoRoot

try {
    Write-Step "Checking toolchain prerequisites"
    Ensure-Command "uv" "Install with: winget install --id astral-sh.uv -e"
    Ensure-Command "node" "Install Node.js LTS (>=20) via fnm or https://nodejs.org"
    Ensure-Command "pnpm" "Install with: winget install --id pnpm.pnpm -e (or corepack enable)"

    Write-Step "Creating runtime directories"
    $RuntimeDirs = @("runtime\logs", "runtime\recordings", "runtime\telemetry", "runtime\cache")
    foreach ($Dir in $RuntimeDirs) {
        if (-not (Test-Path $Dir)) {
            New-Item -ItemType Directory -Path $Dir -Force | Out-Null
        }
    }

    if (-not (Test-Path ".env") -and (Test-Path ".env.example")) {
        Write-Step "Creating .env from .env.example"
        Copy-Item ".env.example" ".env"
    }

    Write-Step "Syncing Python environment with uv"
    uv sync

    Write-Step "Installing Node workspace dependencies with pnpm"
    pnpm install

    Write-Step "Verifying Xerxes CLI"
    uv run xerxes --version
    uv run xerxes doctor

    Write-Host "`nXerxes Windows bootstrap completed successfully." -ForegroundColor Green
}
finally {
    Pop-Location
}
