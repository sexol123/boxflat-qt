#! /usr/bin/env bash
# Copyright (c) 2025, Tomasz Pakuła Using Arch BTW
# Copyright (c) 2026, Serhii Malieiev (qBoxflat)

set -euo pipefail

ORIGINAL_ARGS=("$@")
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

PREFIX=""
REMOVE=0
NO_UDEV=0
FLATPAK=0

while [[ $# -gt 0 ]]; do
    case "$1" in
        add-prefix)
            if [[ -z "${2:-}" ]]; then
                echo "Error: add-prefix requires a directory argument" >&2
                exit 1
            fi
            PREFIX="$2"
            shift 2
            ;;
        remove)
            REMOVE=1
            shift
            ;;
        no-udev)
            NO_UDEV=1
            shift
            ;;
        flatpak|--flatpak)
            FLATPAK=1
            shift
            ;;
        --qt-only)
            # Kept as a compatibility alias: qBoxflat always installs Qt-only.
            shift
            ;;
        -h|--help)
            cat <<'HELP'
Usage: ./install.sh [OPTIONS]

Installs qBoxflat only (native Qt6/KDE edition) into /usr/share/qboxflat.

Options:
  add-prefix <DIR>   Install into staging prefix <DIR>
  flatpak            Use Flatpak /app layout (bin/, share/) with add-prefix
  no-udev            Skip udev rule installation and udevadm reload (packaging)
  remove             Uninstall qBoxflat files installed by this script
                     Native install/remove requests sudo automatically if needed
  --qt-only          Compatibility alias; installation is always Qt-only
  -h, --help         Show this help message
HELP
            exit 0
            ;;
        *)
            echo "Unknown option: $1" >&2
            exit 1
            ;;
    esac
done

if [[ $FLATPAK -eq 1 && -z "$PREFIX" ]]; then
    echo "Error: flatpak layout requires add-prefix <DIR>" >&2
    exit 1
fi

# Native installs and removals write system paths. Re-exec once through sudo
# when invoked as a regular user; staging/Flatpak prefixes remain unprivileged.
if [[ $EUID -ne 0 && -z "$PREFIX" ]]; then
    if ! command -v sudo >/dev/null 2>&1; then
        echo "Error: native installation requires root privileges, but sudo was not found." >&2
        exit 1
    fi
    echo "Requesting administrator privileges for system installation..."
    exec sudo -- "$SCRIPT_DIR/install.sh" "${ORIGINAL_ARGS[@]}"
fi

if [[ $FLATPAK -eq 1 ]]; then
    USR_ROOT="$PREFIX"
else
    USR_ROOT="$PREFIX/usr"
fi

APP_DIR="$USR_ROOT/share/qboxflat"
BIN_FILE="$USR_ROOT/bin/qboxflat"
DESKTOP_FILE="$USR_ROOT/share/applications/io.github.sexol123.qBoxflat.desktop"
ICON_FILE="$USR_ROOT/share/icons/hicolor/scalable/apps/io.github.sexol123.qBoxflat.svg"
METAINFO_FILE="$USR_ROOT/share/metainfo/io.github.sexol123.qBoxflat.metainfo.xml"
UDEV_RULE="$USR_ROOT/lib/udev/rules.d/99-boxflat.rules"
DOC_DIR="$USR_ROOT/share/doc/qboxflat"

# Previous fork naming (Boxflat-Qt) used these paths; clean them safely.
LEGACY_FORK_APP_DIR="$USR_ROOT/share/boxflat-qt"
LEGACY_FORK_BIN="$USR_ROOT/bin/boxflat-qt"
LEGACY_FORK_DESKTOP="$USR_ROOT/share/applications/io.github.sexol123.boxflat-qt.desktop"
LEGACY_FORK_METAINFO="$USR_ROOT/share/metainfo/io.github.sexol123.boxflat-qt.metainfo.xml"
LEGACY_FORK_ICON="$USR_ROOT/share/icons/hicolor/scalable/apps/io.github.sexol123.boxflat-qt.svg"
LEGACY_SHORT_ICON="$USR_ROOT/share/icons/hicolor/scalable/apps/boxflat-qt.svg"
LEGACY_QBOXFLAT_SHORT_ICON="$USR_ROOT/share/icons/hicolor/scalable/apps/qboxflat.svg"
LEGACY_FORK_DOC_DIR="$USR_ROOT/share/doc/boxflat-qt"

cleanup_legacy_fork_layout() {
    rm -rf "$LEGACY_FORK_APP_DIR" "$LEGACY_FORK_DOC_DIR"
    rm -f \
        "$LEGACY_FORK_BIN" \
        "$LEGACY_FORK_DESKTOP" \
        "$LEGACY_FORK_METAINFO" \
        "$LEGACY_FORK_ICON" \
        "$LEGACY_SHORT_ICON" \
        "$LEGACY_QBOXFLAT_SHORT_ICON"
}

cleanup_legacy_qt_layout() {
    # Earlier branch builds installed Qt-only files into /usr/share/boxflat.
    # Remove that legacy layout only when classic GTK Boxflat is not installed
    # (recognized by /usr/bin/boxflat); never touch a real GTK installation.
    if [[ $FLATPAK -eq 0 ]]; then
        LEGACY_DIR="$PREFIX/usr/share/boxflat"
        if [[ -d "$LEGACY_DIR/icons-qt" ]]; then
            rm -rf "$LEGACY_DIR/icons-qt"
        fi
        if [[ ! -f "$PREFIX/usr/bin/boxflat" && -f "$LEGACY_DIR/entrypoint.py" ]]; then
            rm -rf "$LEGACY_DIR"
        fi
    fi
}

if [[ $REMOVE -eq 1 ]]; then
    rm -f "$BIN_FILE" "$DESKTOP_FILE" "$ICON_FILE" "$METAINFO_FILE"
    rm -rf "$APP_DIR" "$DOC_DIR"
    cleanup_legacy_fork_layout
    # Also clean up files from the older Qt-only layout when it is safe.
    cleanup_legacy_qt_layout
    # The udev rule is shared with classic Boxflat: keep it while GTK is installed.
    if [[ $FLATPAK -eq 0 && ! -f "$PREFIX/usr/bin/boxflat" ]]; then
        rm -f "$UDEV_RULE"
    fi
    exit 0
fi

cleanup_legacy_fork_layout
cleanup_legacy_qt_layout

rm -rf "$APP_DIR" "$DOC_DIR"

install -d \
    "$USR_ROOT/bin" \
    "$USR_ROOT/share/applications" \
    "$USR_ROOT/share/metainfo" \
    "$USR_ROOT/share/icons/hicolor/scalable/apps" \
    "$APP_DIR/data" \
    "$DOC_DIR"

if [[ $FLATPAK -eq 0 ]]; then
    install -d "$USR_ROOT/lib/udev/rules.d"
fi

install -m 755 "$SCRIPT_DIR/qboxflat.sh" "$BIN_FILE"
install -m 644 "$SCRIPT_DIR/entrypoint.py" "$APP_DIR/entrypoint.py"
cp -r "$SCRIPT_DIR/boxflat" "$APP_DIR/boxflat"
# Do not install the upstream GTK application/widgets; Qt uses boxflat.ui_qt.
rm -f "$APP_DIR/boxflat/app.py"
find "$APP_DIR/boxflat/widgets" -maxdepth 1 -type f -name '*.py' ! -name '__init__.py' -delete
cp -r "$SCRIPT_DIR/icons-qt" "$APP_DIR/icons-qt"
cp -r "$SCRIPT_DIR/udev" "$APP_DIR/udev"
cp -r "$SCRIPT_DIR/data/presets" "$APP_DIR/data/presets"
cp -r "$SCRIPT_DIR/data/i18n" "$APP_DIR/data/i18n"

for data_file in \
    version \
    serial.yml \
    descriptions.yml \
    udev-warning-install.txt \
    udev-warning-guide.txt \
    autostart-qboxflat.desktop; do
    install -m 644 "$SCRIPT_DIR/data/$data_file" "$APP_DIR/data/$data_file"
done

# Never ship build artifacts or the unused GTK-only data files.
find "$APP_DIR" -type d -name __pycache__ -prune -exec rm -rf {} +
find "$APP_DIR" -type f \( -name '*.pyc' -o -name '*.pyo' \) -delete

install -m 644 "$SCRIPT_DIR/io.github.sexol123.qBoxflat.desktop" "$DESKTOP_FILE"
install -m 644 "$SCRIPT_DIR/icons-qt/scalable/apps/qboxflat.svg" "$ICON_FILE"
install -m 644 "$SCRIPT_DIR/io.github.sexol123.qBoxflat.metainfo.xml" "$METAINFO_FILE"
install -m 644 "$SCRIPT_DIR/LICENSE" "$DOC_DIR/LICENSE"
install -m 644 "$SCRIPT_DIR/README.md" "$DOC_DIR/README.md"
install -m 644 "$SCRIPT_DIR/README-QT.md" "$DOC_DIR/README-QT.md"

if [[ $FLATPAK -eq 0 ]]; then
    install -m 644 "$SCRIPT_DIR/udev/99-boxflat.rules" "$UDEV_RULE"
fi

# Refresh udev only for a real host installation, never for staged builds.
if [[ -z "$PREFIX" && $FLATPAK -eq 0 && "$NO_UDEV" -eq 0 ]]; then
    if command -v udevadm >/dev/null 2>&1; then
        udevadm control --reload || true
        udevadm trigger --attr-match=subsystem=tty || true
    fi
fi
