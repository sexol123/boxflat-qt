#!/usr/bin/env sh
# Copyright (c) 2026, Boxflat Qt/KDE contributors

APP_ID="io.github.sexol123.boxflat-qt"
ENTRYPOINT="/usr/share/boxflat-qt/entrypoint.py"
EXTRA_ARGS=""

if [ "${FLATPAK_ID:-}" = "$APP_ID" ] || [ -f "/app/share/boxflat-qt/entrypoint.py" ]; then
    ENTRYPOINT="/app/share/boxflat-qt/entrypoint.py"
    EXTRA_ARGS="--flatpak"
fi

exec python3 "$ENTRYPOINT" $EXTRA_ARGS --ui qt "$@"
