"""生成项目骨架和五件套档案。加 --starter 可生成本地报修示例。

用法:
    python project_init.py --name "报修台账" --dir ./myapp
    python project_init.py --name "报修台账" --dir ./myapp --starter
    python project_init.py --name "报修台账" --dir ./myapp --force
"""
from __future__ import annotations

import argparse
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

from gen_acceptance import render as render_acceptance

PROJECT_MD = """# {name}

> 这一页是给人看的。技术细节在 TECH.md。

## 给谁用

<目标角色，大概几个人用>

## 解决什么事

<一句话，用用户自己的词>

## 要做的三件事

1. <动词开头>
2. <动词开头>
3. <动词开头>

## 界面清单

| 界面 | 谁用 | 主要操作 |
| --- | --- | --- |
| | | |

## 数据清单

| 数据 | 一行代表什么 | 谁产生 | 谁能改 |
| --- | --- | --- | --- |
| | | | |

## 明确不做

- <排除项>

## 我的假设（可以推翻）

| # | 我假设 | 为什么这么假设 | 推翻成本 |
| --- | --- | --- | --- |
| 1 | | | 低 |
| 2 | | | 低 |
| 3 | | | 低 |
"""

TECH_MD = """# 技术选型

> 每一行都要有「人话理由」。用户有权知道自己被做了什么决定。

## 决策表

| 项 | 选了什么 | 人话理由 | 例外条件 |
| --- | --- | --- | --- |
| 前端框架 | Vue 3 + Vite + TypeScript | AI 写得最稳，改起来快 | 需要接入已有 React 项目 |
| 界面组件 | Element Plus | 表格表单都是现成的，省掉大量界面代码 | 需要强品牌感时自建 |
| 后端 | NestJS + TypeScript | 和前端同一个 Node 环境，只装一次工具 | 交付对象要求 Java 时 |
| 数据库 | SQLite | 本机文件，停写并验证备份 | 多人频繁写入时评估 PostgreSQL |
| ORM | Prisma | 表结构写成代码，改字段有提示 | 无 |
| 包管理 | npm | 模板有 package-lock.json | 已有工程按原锁文件 |
| 部署 | 待定 | 本地自用 / 云主机 / 托管平台三选一 | 见 docs/deploy.md |

## 依赖清单

| 依赖 | 用途 | 许可证 | 绿灯/黄灯/橙灯/红灯 | 来源 |
| --- | --- | --- | --- | --- |
| | | | | |

> 许可证四档初筛见 oss-reuse 技能的 license-basics.md。
> 每个依赖都要能从 oss-reuse 拿到真实链接，不许写没验证过的名字。

## 为什么不用现成的

| 本来可以用的 | 为什么没用 |
| --- | --- |
| | |

> 每次决定自己写，都要在这里写一行原因。

## 切换成 Java 的条件

只有交付对象明确要求 Java/Spring 生态时才切。切换后要在这里补：需要装什么、部署跑几个进程、出问题找谁。
"""

TODO_MD = """# 进度

> 下一步要具体到「打开哪个文件、改什么」。接手的人靠这一页接上下文。

## 当前阶段

- [ ] 阶段 0 需求冷启动
- [ ] 阶段 1 方案与选型
- [ ] 阶段 2 搭骨架
- [ ] 阶段 3 功能切片
- [ ] 阶段 4 接真实数据
- [ ] 阶段 5 交付上线
- [ ] 阶段 6 交接

## 下一步（只写一条）

- [ ] <具体动作>

## 已完成

| 日期 | 做了什么 | 用户能看见的结果 | 标记 |
| --- | --- | --- | --- |
| | | | ms-1-ok |

## 已知问题

见 BUGS.md。
"""

BUGS_MD = """# 缺陷台账

> 每个问题从发现到关闭都要留痕。同类问题再次出现时，先来这里查旧结论。

## 状态说明

- `待复现` / `已定位` / `修复中` / `已修复` / `已降级` / `暂不修`

## 未关闭

| # | 症状（用户看到的） | 复现步骤 | 根因 | 状态 | 回归测试位置 |
| --- | --- | --- | --- | --- | --- |
| 1 | | | | 待复现 | |

## 已关闭

| # | 症状 | 根因 | 怎么修的 | 回归测试位置 | 关闭日期 |
| --- | --- | --- | --- | --- | --- |
| | | | | | |

## 需求修正记录

| 日期 | 用户说了什么 | 改了什么 | 波及范围 |
| --- | --- | --- | --- |
| | | | |
"""

THIRD_PARTY_MD = """# 第三方依赖与来源

> 装了什么、抄了什么、许可证是什么。抄来的代码必须保留原版权头。

## 依赖库

| 名字 | 版本 | 用途 | 许可证 | 灯 | 来源链接 | 引入日期 |
| --- | --- | --- | --- | --- | --- | --- |
| | | | | | | |

## 抄来的代码片段

| 来源项目 | 文件/位置 | 抄了哪一段 | 原许可证 | 版权头是否保留 | 来源链接 |
| --- | --- | --- | --- | --- | --- |
| | | | | | |

## 参考了做法但没抄代码

| 来源项目 | 参考了什么 | 来源链接 |
| --- | --- | --- |
| | | |
"""

GITIGNORE = """# 依赖与构建产物
node_modules/
dist/
build/
.venv/
venv/
__pycache__/
*.py[cod]

# 本机配置与密钥
.env
.env.local
*.local.json

# 数据库文件
*.db
*.sqlite
*.sqlite3
prisma/*.db

# 日志与临时文件
*.log
logs/
*.part
coverage/
.playwright/

# 编辑器
.idea/
.vscode/
.DS_Store
Thumbs.db
"""

ENV_EXAMPLE = """# 复制成 .env 后填入真实值。.env 不要提交到仓库。

# 后端监听端口
PORT=3000

# 数据库连接。SQLite 是默认，PostgreSQL 改下面两行
DATABASE_URL="file:./app.db"
# DATABASE_URL="postgresql://user:password@localhost:5432/appname?schema=public"

# 会话签名密钥。生成方式：node -e "console.log(require('crypto').randomBytes(32).toString('hex'))"
# 必须是随机值，不要用示例值
SECRET_KEY="change-me"

# 前端访问后端的地址
VITE_API_URL="http://localhost:3000"
"""

SETUP_SH = """#!/usr/bin/env bash
# 一键装依赖。重复执行是安全的。
set -e
cd "$(dirname "$0")/.."
[ -f package.json ] && npm ci
[ -f frontend/package.json ] && (cd frontend && npm ci)
[ -f backend/package.json ] && (cd backend && npm ci)
[ -f requirements.txt ] && pip install -r requirements.txt
echo "依赖安装完成"
"""

START_SH = """#!/usr/bin/env bash
# 一键启动。Ctrl+C 停止。
set -e
cd "$(dirname "$0")/.."
[ -f docker-compose.yml ] && docker compose up -d && echo "容器已起" && exit 0
[ -f backend/package.json ] && (cd backend && npm run start:dev &)
[ -f frontend/package.json ] && (cd frontend && npm run dev &)
wait
"""

VERIFY_SH = """#!/usr/bin/env bash
# 一键自检。全过打印「全部正常」。
set -e
cd "$(dirname "$0")/.."
PY="${PYTHON:-python3}"
command -v "$PY" >/dev/null || PY=python
"$PY" "$(dirname "$0")/verify.py"
"""

ARCHITECTURE_MD = """# 架构

> 文字版即可，配一张 ASCII 图更好懂。

```
浏览器
  |
后端 API (NestJS)
  |
数据库 (SQLite)
```

## 模块划分

| 模块 | 负责什么 | 主要文件 |
| --- | --- | --- |
| | | |

## 数据流

<一次典型操作：从页面点击到数据落库的完整路径>
"""

DATABASE_MD = """# 数据库

## 表清单

| 表名 | 一行代表什么 | 谁写入 | 谁删除 |
| --- | --- | --- | --- |
| | | | |

## 关系

<哪张表通过哪个字段关联哪张表>

## 怎么跑迁移

```
cd backend
npm run prisma:migrate   # 模板开发环境
npm run prisma:deploy    # 模板部署时
```

## 备份

<备份命令在哪，怎么恢复>
"""

API_MD = """# 接口清单

> 只列真正存在的接口。路径必须能在代码里搜到。

| 方法 | 路径 | 作用 | 需要登录 | 需要角色 |
| --- | --- | --- | --- | --- |
| GET | /health | 健康检查 | 否 | 否 |
| | | | | |
"""

DEPLOY_MD = """# 部署

## 目标档位

- [ ] 本地自用
- [ ] 一台云主机 + Docker
- [ ] 托管平台

## 地址

| 项 | 值 |
| --- | --- |
| 对外地址 | |
| 后台地址 | |
| 服务器 | |
| 数据库 | |

## 步骤

1.
2.

## 出问题找谁

<联系人 / 处理步骤 / 日志在哪看>
"""

README_MD = """# {name}

这里只生成了项目档案与目录，暂时没有可启动的应用代码。

先填写 `PROJECT.md` 里的使用人和第一件要做的事，选型写在 `TECH.md`，
进度和下一步写在 `TODO.md`。有实际代码后，再按项目更新启动和验收步骤。
"""

FILES = {
    "PROJECT.md": PROJECT_MD,
    "TECH.md": TECH_MD,
    "TODO.md": TODO_MD,
    "BUGS.md": BUGS_MD,
    "THIRD_PARTY.md": THIRD_PARTY_MD,
    ".gitignore": GITIGNORE,
    ".env.example": ENV_EXAMPLE,
    "README.md": README_MD,
    "docs/architecture.md": ARCHITECTURE_MD,
    "docs/database.md": DATABASE_MD,
    "docs/api.md": API_MD,
    "docs/deploy.md": DEPLOY_MD,
    "scripts/setup.sh": SETUP_SH,
    "scripts/start.sh": START_SH,
    "scripts/verify.sh": VERIFY_SH,
}


STARTER = Path(__file__).resolve().parents[1] / "assets" / "starter"
# 导入安装包时平台只接受两层目录，模板目录会整体压成 starter.zip。
STARTER_ZIP = Path(__file__).resolve().parents[1] / "assets" / "starter.zip"
SKIP_DIRS = {"node_modules", "dist", ".git", ".venv"}
SKIP_SUFFIX = {".db", ".db-journal", ".sqlite", ".sqlite3"}


def copy_starter(target_root: Path, force: bool, name: str) -> list[str]:
    """把已验证能跑起来的模板复制到目标目录。"""
    source_root = STARTER
    unpacked = None
    if not source_root.is_dir():
        if not STARTER_ZIP.is_file():
            raise FileNotFoundError("未找到 assets/starter 或 assets/starter.zip，请重新安装完整技能包")
        unpacked = tempfile.TemporaryDirectory(prefix="starter-")
        source_root = Path(unpacked.name)
    copied: list[str] = []
    try:
        if unpacked:
            with zipfile.ZipFile(STARTER_ZIP) as archive:
                archive.extractall(source_root)
        for source in sorted(source_root.rglob("*")):
            relative = source.relative_to(source_root)
            if SKIP_DIRS & set(relative.parts):
                continue
            if source.suffix in SKIP_SUFFIX or source.name == ".env":
                continue
            destination = target_root / relative
            if source.is_dir():
                destination.mkdir(parents=True, exist_ok=True)
                continue
            if destination.exists() and not force:
                continue
            destination.parent.mkdir(parents=True, exist_ok=True)
            if relative.as_posix() == "README.md":
                body = source.read_text(encoding="utf-8").partition("\n")[2]
                write(destination, f"# {name}\n{body}")
            else:
                shutil.copy2(source, destination)
            copied.append(relative.as_posix())
    finally:
        if unpacked:
            unpacked.cleanup()
    return copied


def write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(content)


def _use_utf8() -> None:
    """管道/重定向时用 UTF-8 输出，避免中文乱码。控制台保持系统原生的显示方式。"""
    for stream in (sys.stdout, sys.stderr):
        try:
            if not stream.isatty():
                stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

def main() -> int:
    _use_utf8()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", required=True, help="项目名，会写进 PROJECT.md 和 README.md")
    parser.add_argument("--dir", default=".", help="项目目录，默认当前目录")
    parser.add_argument("--force", action="store_true", help="覆盖已存在的文件")
    parser.add_argument("--starter", action="store_true",
                        help="同时复制已验证能跑起来的全栈模板（前端+后端+数据库）")
    args = parser.parse_args()

    root = Path(args.dir).resolve()
    if root.is_relative_to(STARTER.parent.parent):
        print("请选择技能文件夹以外的项目目录，避免改动安装文件。", file=sys.stderr)
        return 1
    root.mkdir(parents=True, exist_ok=True)

    starter_files: list[str] = []
    if args.starter:
        try:
            starter_files = copy_starter(root, args.force, args.name)
        except (OSError, zipfile.BadZipFile) as exc:
            print(f"模板生成失败 {exc}", file=sys.stderr)
            return 1

    created: list[str] = []
    skipped: list[str] = []
    for relative, template in FILES.items():
        target = root / relative
        # 模板自带的运行脚本、接口清单等优先于空项目占位文件。
        if args.starter and (relative == ".env.example" or relative in starter_files):
            continue
        if target.exists() and not args.force:
            skipped.append(relative)
            continue
        write(target, template.replace("{name}", args.name))
        created.append(relative)

    for folder in ("backend", "frontend"):
        target = root / folder
        if not target.exists() and not args.starter:
            target.mkdir(parents=True, exist_ok=True)
            keep = target / ".gitkeep"
            keep.write_text("", encoding="utf-8")
            created.append(f"{folder}/.gitkeep")

    print(f"项目目录：{root}")
    if starter_files:
        print(f"已复制模板文件 {len(starter_files)} 个，尚未安装或启动")
    acceptance = root / "ACCEPTANCE.md"
    if acceptance.exists():
        skipped.append(acceptance.name)
    else:
        write(acceptance, render_acceptance(root))
        created.append(acceptance.name)
    if not args.starter:
        verify_script = root / "scripts/verify.py"
        if not verify_script.exists() or args.force:
            shutil.copyfile(Path(__file__).with_name("verify.py"), verify_script)
            created.append("scripts/verify.py")
    print(f"新建 {len(created)} 个文件，跳过 {len(skipped)} 个已存在文件")
    for item in created:
        print(f"  + {item}")
    for item in skipped:
        print(f"  = {item}（已存在，未覆盖）")
    print()
    print("下一步：")
    if args.starter:
        print("  在项目目录运行 node scripts/local.mjs setup，再运行 node scripts/local.mjs start。")
        print("  看见启动成功的提示后，用 demo / demo1234 登录本机示例。")
    print("  填写 PROJECT.md、TECH.md 和 TODO.md，再按 ACCEPTANCE.md 试用。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
