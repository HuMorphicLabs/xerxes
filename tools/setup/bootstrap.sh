#!/usr/bin/env bash
set -euo pipefail

# Idempotent Linux/macOS development bootstrap script for Xerxes.
# Avoids unnecessary sudo/root elevation and installs only core + dev + studio deps.

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"
cd "${REPO_ROOT}"

step() {
  printf "\n==> %s\n" "$1"
}

require_cmd() {
  local cmd="$1"
  local hint="$2"
  if ! command -v "${cmd}" >/dev/null 2>&1; then
    printf "ERROR: '%s' not found in PATH. %s\n" "${cmd}" "${hint}" >&2
    exit 1
  fi
}

step "Checking toolchain prerequisites"
require_cmd uv "Install uv: curl -LsSf https://astral.sh/uv/install.sh | sh"
require_cmd node "Install Node.js LTS (>=20) via nvm/fnm or your package manager"
require_cmd pnpm "Install pnpm: npm install -g pnpm (or corepack enable)"

step "Ensuring runtime directories"
mkdir -p runtime/logs runtime/recordings runtime/telemetry runtime/cache

if [[ ! -f ".env" && -f ".env.example" ]]; then
  step "Creating .env from .env.example"
  cp .env.example .env
fi

step "Syncing Python environment with uv"
uv sync

step "Installing Node workspace dependencies with pnpm"
pnpm install

step "Verifying Xerxes CLI"
uv run xerxes --version
uv run xerxes doctor

printf "\nXerxes Linux bootstrap completed successfully.\n"
