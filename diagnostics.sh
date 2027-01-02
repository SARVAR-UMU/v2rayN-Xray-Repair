#!/bin/sh
# CLI defaults to local-only; explicitly pass arguments for other modes.
set -eu
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
if [ "$#" -eq 0 ]; then set -- --local-only; fi
exec python3 "$ROOT/diagnose.py" "$@"
