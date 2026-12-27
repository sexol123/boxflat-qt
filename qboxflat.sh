#!/usr/bin/env sh
# Copyright (c) 2026, qBoxflat contributors

APP_ID="io.github.sexol123.qBoxflat"
ENTRYPOINT="/usr/share/qboxflat/entrypoint.py"
EXTRA_ARGS=""

if [ "${FLATPAK_ID:-}" = "$APP_ID" ] || [ -f "/app/share/qboxflat/entrypoint.py" ]; then
    ENTRYPOINT="/app/share/qboxflat/entrypoint.py"
    EXTRA_ARGS="--flatpak"
fi

exec python3 "$ENTRYPOINT" $EXTRA_ARGS --ui qt "$@"
