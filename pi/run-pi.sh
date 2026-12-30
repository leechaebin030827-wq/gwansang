#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
exec .pi-env/bin/python -B post.py --pi "$@"
