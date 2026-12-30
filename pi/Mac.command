#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
runtime=.mac-env
if [[ ! -x "$runtime/bin/python" ]]; then
    python3.12 -m venv "$runtime"
fi
if [[ ! -f "$runtime/installed" ]] || ! cmp -s mac.lock "$runtime/installed"; then
    "$runtime/bin/python" -m pip install --require-hashes --only-binary=:all: --index-url https://pypi.org/simple -r mac.lock
    cp mac.lock "$runtime/installed"
fi
exec "$runtime/bin/python" -B post.py --demo
