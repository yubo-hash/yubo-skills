#!/usr/bin/env bash
# 把本仓库 skills/ 下的技能安装到本机 Agent 的 skills 目录。
# 默认目标：${CODEX_HOME:-$HOME/.codex}/skills
set -euo pipefail

FORCE=0
TARGET=""
SELECTED=()

usage() {
  cat <<'EOF'
用法：./install/install.sh [选项] [技能名...]

选项：
  -t, --target DIR   目标 skills 目录，默认 ${CODEX_HOME:-$HOME/.codex}/skills
  -f, --force        覆盖已存在的同名技能目录
  -h, --help         显示本帮助

示例：
  ./install/install.sh                          # 安装全部技能
  ./install/install.sh video-downloader         # 只装一个
  ./install/install.sh -t "$HOME/.claude/skills" # 装到 Claude Code
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    -t|--target) TARGET="$2"; shift 2 ;;
    -f|--force)  FORCE=1; shift ;;
    -h|--help)   usage; exit 0 ;;
    -*)          echo "未知选项：$1" >&2; usage; exit 1 ;;
    *)           SELECTED+=("$1"); shift ;;
  esac
done

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SKILLS_SRC="$REPO_ROOT/skills"

if [[ ! -d "$SKILLS_SRC" ]]; then
  echo "找不到 skills 目录：$SKILLS_SRC" >&2
  exit 1
fi

if [[ -z "$TARGET" ]]; then
  TARGET="${CODEX_HOME:-$HOME/.codex}/skills"
fi
mkdir -p "$TARGET"
TARGET="$(cd "$TARGET" && pwd)"

mapfile -t available < <(find "$SKILLS_SRC" -mindepth 1 -maxdepth 1 -type d -exec basename {} \; | sort)

if [[ ${#SELECTED[@]} -eq 0 ]]; then
  selected=("${available[@]}")
else
  selected=("${SELECTED[@]}")
  for name in "${selected[@]}"; do
    if [[ ! " ${available[*]} " =~ " ${name} " ]]; then
      echo "仓库里没有这个技能：$name" >&2
      echo "现有：${available[*]}" >&2
      exit 1
    fi
  done
fi

for name in "${selected[@]}"; do
  src="$SKILLS_SRC/$name"
  dst="$TARGET/$name"
  if [[ -e "$dst" ]]; then
    if [[ "$FORCE" -ne 1 ]]; then
      echo "[跳过] $dst 已存在（加 --force 覆盖）"
      continue
    fi
    # 只允许覆盖「目标目录直属、且含 SKILL.md」的子目录
    [[ "$(dirname "$dst")" == "$TARGET" ]] || { echo "拒绝覆盖目标目录之外的路径：$dst" >&2; exit 1; }
    [[ -f "$dst/SKILL.md" ]] || { echo "拒绝覆盖：$dst 里没有 SKILL.md，它可能不是技能目录" >&2; exit 1; }
    rm -rf "$dst"
  fi
  cp -R "$src" "$dst"
  # 去掉 Python 缓存
  find "$dst" -name '__pycache__' -type d -prune -exec rm -rf {} + 2>/dev/null || true
  find "$dst" -name '*.pyc' -type f -delete 2>/dev/null || true
  echo "[安装] $name -> $dst"
done

echo
echo "完成。已安装：${selected[*]}"
echo "如果 Agent 里没看到新技能，重启或刷新一下会话。"