#!/usr/bin/env bash
# 构建书源并生成 GitHub Release 所需的分发文件（dist/release/）。
# 依赖：Rust（含 wasm32-unknown-unknown target）、Python 3 + Pillow。
set -euo pipefail
cd "$(dirname "$0")"
PYTHON="${PYTHON:-python3}"
command -v "$PYTHON" >/dev/null 2>&1 || PYTHON=python
exec "$PYTHON" scripts/build.py "$@"
