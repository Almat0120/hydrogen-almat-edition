#!/bin/sh
set -eu
cd "$(dirname "$0")"
if [ -n "${TELEMETRY_PYTHON:-}" ]; then
    exec "$TELEMETRY_PYTHON" -m studio "$@"
fi

python=.venv/bin/python
if [ ! -x "$python" ]; then
    if command -v python3.11 >/dev/null 2>&1; then
        bootstrap=python3.11
    else
        bootstrap=python3
    fi
    "$bootstrap" -c 'import sys; assert sys.version_info >= (3, 11), "Python 3.11+ required"'
    "$bootstrap" -m venv .venv
fi

# Retry installation on the next launch if it was interrupted.
stamp=.venv/.telemetry-ready
if [ ! -f "$stamp" ] || [ requirements.txt -nt "$stamp" ]; then
    "$python" -m pip install -r requirements.txt
    touch "$stamp"
fi
exec "$python" -m studio "$@"
