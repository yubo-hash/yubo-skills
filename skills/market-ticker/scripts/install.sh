#!/usr/bin/env bash
# --check 仅检查，--no-launch 仅安装，--codex 同时注册 Codex 插件。
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
for py in python3 python; do
  if command -v "$py" >/dev/null 2>&1 &&
     "$py" -c 'import sys; sys.exit(sys.version_info < (3, 8))' 2>/dev/null; then
    exec "$py" "$SCRIPT_DIR/install_app.py" "$@"
  fi
done
echo "找不到 Python 3.8 或更高版本。" >&2
exit 1
