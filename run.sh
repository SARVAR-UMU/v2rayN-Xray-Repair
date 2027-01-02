#!/bin/sh
# Portable launcher for a Python 3.10+ installation with Tk.
set -eu
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
exec python3 "$ROOT/app.py" "$@"
