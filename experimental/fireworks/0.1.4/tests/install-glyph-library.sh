#!/usr/bin/env bash
set -Eeuo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)"
exec python3 "$ROOT/tests/install-glyph-library.py" "$ROOT/fireworks-showcase/fireworks.lua" "$@"
