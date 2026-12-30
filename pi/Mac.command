#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
runtime="../../work/env"
if [[ ! -x "$runtime/bin/python" ]]; then
    runtime=.mac-env
    if [[ ! -x "$runtime/bin/python" ]]; then
        /usr/local/bin/python3.12 -m venv "$runtime"
    fi
    if [[ ! -f "$runtime/installed" ]] || ! cmp -s mac.lock "$runtime/installed"; then
        "$runtime/bin/python" -m pip install --require-hashes --only-binary=:all: --index-url https://pypi.org/simple -r mac.lock
        cp mac.lock "$runtime/installed"
    fi
fi
exec "$runtime/bin/python" -B post.py --demo
