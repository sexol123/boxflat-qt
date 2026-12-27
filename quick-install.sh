#!/usr/bin/env bash
# Copyright (c) 2026, Serhii Malieiev (qBoxflat)
# Quick native installer for the latest GitHub release.

set -euo pipefail

REPOSITORY="sexol123/qBoxflat"
LATEST_RELEASE_URL="https://github.com/${REPOSITORY}/releases/latest"

usage() {
    cat <<'HELP'
Quick native qBoxflat installer.

Run as your regular user. The script installs dependencies, downloads the
latest release, installs qBoxflat, and starts it. It supports apt, dnf, and
pacman based distributions.

One-line use:
  curl -fsSL https://raw.githubusercontent.com/sexol123/qBoxflat/main/quick-install.sh | bash
HELP
}

if [[ "${1:-}" == "-h" || "${1:-}" == "--help" ]]; then
    usage
    exit 0
fi

if ! command -v curl >/dev/null 2>&1; then
    echo "Error: curl is required to download qBoxflat." >&2
    exit 1
fi

if [[ $EUID -ne 0 ]] && ! command -v sudo >/dev/null 2>&1; then
    echo "Error: sudo is required to install system dependencies." >&2
    exit 1
fi

run_root() {
    if [[ $EUID -eq 0 ]]; then
        "$@"
    else
        sudo "$@"
    fi
}

if [[ $EUID -ne 0 ]]; then
    sudo -v
fi

if command -v apt-get >/dev/null 2>&1; then
    run_root apt-get update
    run_root apt-get install -y \
        ca-certificates curl tar python3 \
        python3-pyqt6 python3-pyqt6.qtsvg python3-serial python3-yaml \
        python3-evdev python3-psutil
elif command -v dnf >/dev/null 2>&1; then
    run_root dnf install -y \
        ca-certificates curl tar python3 \
        python3-pyqt6 python3-pyserial python3-pyyaml \
        python3-evdev python3-psutil
elif command -v pacman >/dev/null 2>&1; then
    run_root pacman -S --needed --noconfirm \
        ca-certificates curl tar python \
        python-pyqt6 python-pyserial python-yaml python-evdev python-psutil
else
    echo "Error: unsupported package manager. Supported: apt, dnf, pacman." >&2
    exit 1
fi

latest_url="$(curl -fsSL -o /dev/null -w '%{url_effective}' "$LATEST_RELEASE_URL")"
tag="${latest_url##*/}"
if [[ -z "$tag" || "$tag" == "latest" ]]; then
    echo "Error: could not determine the latest qBoxflat release tag." >&2
    exit 1
fi

archive_url="https://github.com/${REPOSITORY}/archive/refs/tags/${tag}.tar.gz"
temp_dir="$(mktemp -d)"
cleanup() {
    rm -rf "$temp_dir"
}
trap cleanup EXIT

archive="$temp_dir/qboxflat-${tag}.tar.gz"
echo "Downloading qBoxflat ${tag}..."
curl -fL "$archive_url" -o "$archive"
tar -xzf "$archive" -C "$temp_dir"
install_script="$(find "$temp_dir" -mindepth 2 -maxdepth 3 -type f -name install.sh -print -quit)"
if [[ -z "$install_script" ]]; then
    echo "Error: the release archive does not contain install.sh." >&2
    exit 1
fi

bash "$install_script"
echo "Starting qBoxflat..."
qboxflat
