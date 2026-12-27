#! /usr/bin/env bash
# Copyright (c) 2025, Tomasz Pakuła Using Arch BTW
# Copyright (c) 2026, Serhii Malieiev (Boxflat-Qt)

set -euo pipefail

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
            # Kept as a compatibility alias: Boxflat-Qt always installs Qt-only.
            shift
            ;;
        -h|--help)
            cat <<'HELP'
Usage: ./install.sh [OPTIONS]

Installs Boxflat-Qt only (native Qt6/KDE edition) into /usr/share/boxflat-qt.

Options:
  add-prefix <DIR>   Install into staging prefix <DIR>
  flatpak            Use Flatpak /app layout (bin/, share/) with add-prefix
  no-udev            Skip udev rule installation and udevadm reload (packaging)
  remove             Uninstall Boxflat-Qt files installed by this script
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

if [[ $FLATPAK -eq 1 ]]; then
    USR_ROOT="$PREFIX"
else
    USR_ROOT="$PREFIX/usr"
fi

APP_DIR="$USR_ROOT/share/boxflat-qt"
BIN_FILE="$USR_ROOT/bin/boxflat-qt"
DESKTOP_FILE="$USR_ROOT/share/applications/io.github.sexol123.boxflat-qt.desktop"
ICON_FILE="$USR_ROOT/share/icons/hicolor/scalable/apps/io.github.sexol123.boxflat-qt.svg"
LEGACY_ICON_FILE="$USR_ROOT/share/icons/hicolor/scalable/apps/boxflat-qt.svg"
METAINFO_FILE="$USR_ROOT/share/metainfo/io.github.sexol123.boxflat-qt.metainfo.xml"
UDEV_RULE="$USR_ROOT/lib/udev/rules.d/99-boxflat.rules"
DOC_DIR="$USR_ROOT/share/doc/boxflat-qt"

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
    rm -f "$BIN_FILE" "$DESKTOP_FILE" "$ICON_FILE" "$LEGACY_ICON_FILE" "$METAINFO_FILE"
    rm -rf "$APP_DIR" "$DOC_DIR"
    # Also clean up files from the old Qt-only layout when it is safe.
    cleanup_legacy_qt_layout
    # The udev rule is shared with classic Boxflat: keep it while GTK is installed.
    if [[ $FLATPAK -eq 0 && ! -f "$PREFIX/usr/bin/boxflat" ]]; then
        rm -f "$UDEV_RULE"
    fi
    exit 0
fi

cleanup_legacy_qt_layout

rm -rf "$APP_DIR" "$DOC_DIR"
# Earlier fork builds installed the icon under the short boxflat-qt name.
rm -f "$LEGACY_ICON_FILE"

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

install -m 755 "$SCRIPT_DIR/boxflat-qt.sh" "$BIN_FILE"
install -m 644 "$SCRIPT_DIR/entrypoint.py" "$APP_DIR/entrypoint.py"
cp -r "$SCRIPT_DIR/boxflat" "$APP_DIR/boxflat"
# Do not install the upstream GTK application/widgets; Qt uses boxflat.ui_qt.
rm -f "$APP_DIR/boxflat/app.py"
find "$APP_DIR/boxflat/widgets" -maxdepth 1 -type f -name '*.py' ! -name '__init__.py' -delete
cp -r "$SCRIPT_DIR/icons-qt" "$APP_DIR/icons-qt"
cp -r "$SCRIPT_DIR/udev" "$APP_DIR/udev"
cp -r "$SCRIPT_DIR/data/presets" "$APP_DIR/data/presets"

for data_file in \
    version \
    serial.yml \
    descriptions.yml \
    udev-warning-install.txt \
    udev-warning-guide.txt \
    autostart-qt.desktop; do
    install -m 644 "$SCRIPT_DIR/data/$data_file" "$APP_DIR/data/$data_file"
done

# Never ship build artifacts or the unused GTK-only data files.
find "$APP_DIR" -type d -name __pycache__ -prune -exec rm -rf {} +
find "$APP_DIR" -type f \( -name '*.pyc' -o -name '*.pyo' \) -delete

install -m 644 "$SCRIPT_DIR/io.github.sexol123.boxflat-qt.desktop" "$DESKTOP_FILE"
install -m 644 "$SCRIPT_DIR/icons-qt/scalable/apps/boxflat-qt.svg" "$ICON_FILE"
install -m 644 "$SCRIPT_DIR/io.github.sexol123.boxflat-qt.metainfo.xml" "$METAINFO_FILE"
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
