#!/usr/bin/env bash
set -euo pipefail

# Idempotent Raspberry Pi 5 (ARM64 Linux) setup script for Xerxes.
# Installs core dependencies plus Raspberry Pi hardware extras (`rpi`).
# Only invokes sudo when installing systemd unit files if explicitly requested.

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

if [[ "$(uname -s)" != "Linux" ]]; then
  printf "ERROR: deployment/raspberry_pi/setup.sh must be run on Linux (Raspberry Pi OS).\n" >&2
  exit 1
fi

step "Checking Raspberry Pi toolchain"
require_cmd uv "Install uv: curl -LsSf https://astral.sh/uv/install.sh | sh"

step "Ensuring runtime directories"
mkdir -p runtime/logs runtime/recordings runtime/telemetry runtime/cache

if [[ ! -f ".env" && -f ".env.example" ]]; then
  step "Creating .env from .env.example (default profile remains mock until calibrated)"
  cp .env.example .env
fi

step "Syncing Python environment with Raspberry Pi hardware extras"
uv sync --extra rpi

step "Checking device groups (dialout, i2c, spi, gpio)"
for grp in dialout i2c spi gpio; do
  if getent group "${grp}" >/dev/null 2>&1; then
    if ! id -nG "${USER}" | tr ' ' '\n' | grep -qx "${grp}"; then
      printf "NOTE: User '%s' is not in group '%s'. Run: sudo usermod -aG %s %s\n" "${USER}" "${grp}" "${grp}" "${USER}"
    fi
  fi
done

step "Verifying Xerxes CLI"
uv run xerxes --version
uv run xerxes doctor

printf "\nRaspberry Pi setup complete. Review deployment/raspberry_pi/systemd/xerxes.service for service installation.\n"
