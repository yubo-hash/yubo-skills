#!/usr/bin/env bash
# 安装桌面行情挂件：复制程序、生成各 Agent 的 MCP 配置片段、拉起后台服务。
#
# 用法:
#   bash scripts/install.sh              正常安装并启动
#   bash scripts/install.sh --check      只检查，不改动任何东西
#
# 桌面小挂件在 Windows 上是原生实现；macOS 和 Linux 走 Tk 版本。

set -euo pipefail

SKILL_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
APP_HOME="${MARKET_TICKER_HOME:-$HOME/.market-ticker}"
APP_DIR="$APP_HOME/app"
ADAPTER_DIR="$APP_HOME/adapters"
SOURCE_DIR="$SKILL_ROOT/assets/market-ticker"
SOURCE_ZIP="$SKILL_ROOT/assets/market-ticker.zip"

CHECK_ONLY=0
for arg in "$@"; do
  case "$arg" in
    --check) CHECK_ONLY=1 ;;
    *) echo "未知参数：$arg" >&2; exit 2 ;;
  esac
done

step() { echo "==> $1"; }
ok()   { echo "    [OK] $1"; }
bad()  { echo "    [缺] $1"; }

PY=""
for candidate in python3 python; do
  if command -v "$candidate" >/dev/null 2>&1; then
    if "$candidate" -c 'import sys; raise SystemExit(0 if sys.version_info[:2] >= (3, 8) else 1)' 2>/dev/null; then
      PY="$candidate"; break
    fi
  fi
done

echo
echo "桌面行情挂件 · 安装程序"
echo "------------------------"
echo "技能目录：$SKILL_ROOT"

if [ -z "$PY" ]; then
  bad "没找到可用的 Python 3.8+，请先安装 Python。"
  exit 1
fi
ok "使用 Python：$PY"

if [ "$CHECK_ONLY" = "1" ]; then
  step "检查安装状态"
  if "$PY" -c 'import PIL' 2>/dev/null; then ok "Pillow 已安装"; else bad "缺 Pillow，执行：$PY -m pip install pillow"; fi
  if [ -f "$APP_DIR/market_ticker/__main__.py" ]; then ok "程序已安装：$APP_DIR"; else bad "程序还没装好，先跑一次不带 --check 的安装"; fi
  echo; echo "检查完成。"; exit 0
fi
step "安装程序到 $APP_DIR"
mkdir -p "$APP_DIR"
if [ -d "$APP_DIR/market_ticker" ]; then
  find "$APP_DIR/market_ticker" -mindepth 1 -delete
fi
mkdir -p "$APP_DIR/market_ticker"
if [ -f "$SOURCE_ZIP" ]; then
  # 导入安装包时平台只接受两层目录，程序目录会整体压成 market-ticker.zip。
  unzip -q -o "$SOURCE_ZIP" -d "$APP_DIR/market_ticker"
  ok "已从 $SOURCE_ZIP 解压"
elif [ -d "$SOURCE_DIR/market_ticker" ]; then
  cp -R "$SOURCE_DIR/market_ticker/." "$APP_DIR/market_ticker/"
  ok "已从 $SOURCE_DIR 复制"
else
  echo "找不到程序源码：$SOURCE_DIR 或 $SOURCE_ZIP" >&2
  exit 1
fi
find "$APP_DIR/market_ticker" -name '__pycache__' -type d -prune -exec rm -rf {} + 2>/dev/null || true

step "生成各 Agent 的 MCP 配置片段"
mkdir -p "$ADAPTER_DIR"
PY_ABS="$(command -v "$PY")"
cat > "$ADAPTER_DIR/mcp.json" <<JSON
{
  "mcpServers": {
    "market-ticker": {
      "type": "stdio",
      "command": "$PY_ABS",
      "args": ["-m", "market_ticker", "mcp"],
      "cwd": "$APP_DIR",
      "env": {
        "PYTHONPATH": "$APP_DIR",
        "PYTHONIOENCODING": "utf-8",
        "MARKET_TICKER_HOME": "$APP_HOME"
      }
    }
  }
}
JSON
for name in minimax-code z-code doubao workbuddy codex-cli; do
  mkdir -p "$ADAPTER_DIR/$name"
  cp "$ADAPTER_DIR/mcp.json" "$ADAPTER_DIR/$name/mcp.json"
done
ok "配置片段：$ADAPTER_DIR"

step "启动后台服务"
MARKET_TICKER_HOME="$APP_HOME" PYTHONPATH="$APP_DIR" nohup "$PY" -m market_ticker daemon >/dev/null 2>&1 &
sleep 2
ok "后台服务已启动"

echo
ok "安装完成"
echo
echo "接下来："
echo "  1. 把 $ADAPTER_DIR/mcp.json 的内容粘进对应助手的 MCP 服务器设置；"
echo "  2. 自检：python3 scripts/selfcheck.py"
echo
