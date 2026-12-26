"""一键体检。给不懂技术的人一个判断「系统好不好」的把手。

用法:
    python verify.py                 # 在项目目录里跑
    python verify.py --dir ./myapp
    python verify.py --json          # 机器可读输出
    python verify.py --fast          # 不跑测试和构建，只做静态检查
    python verify.py --url http://localhost:3000/health

结论为全部正常、基本正常但有提醒、或有问题。
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from dataclasses import dataclass, field, asdict
from pathlib import Path

OK, WARN, ERROR, INFO = "ok", "warn", "error", "info"
ORDER = {OK: 0, INFO: 1, WARN: 2, ERROR: 3}
LEVEL_CN = {OK: "正常", INFO: "说明", WARN: "注意", ERROR: "问题"}
DOCS = ("PROJECT.md", "TECH.md", "TODO.md", "BUGS.md", "THIRD_PARTY.md")
LOCKS = ("package-lock.json", "pnpm-lock.yaml", "yarn.lock", "bun.lockb", "uv.lock", "poetry.lock", "requirements.txt", "Pipfile.lock", "pom.xml", "go.sum")
MANIFESTS = ("package.json", "requirements.txt", "pyproject.toml", "pom.xml", "go.mod", "Cargo.toml")


@dataclass
class Check:
    name: str
    level: str = OK
    detail: str = ""
    fix: str = ""


@dataclass
class Report:
    checks: list[Check] = field(default_factory=list)

    def add(self, name: str, level: str = OK, detail: str = "", fix: str = "") -> None:
        self.checks.append(Check(name, level, detail, fix))

    @property
    def errors(self) -> list[Check]:
        return [c for c in self.checks if c.level == ERROR]

    @property
    def warns(self) -> list[Check]:
        return [c for c in self.checks if c.level == WARN]

    @property
    def verdict(self) -> str:
        if self.errors:
            return "有问题"
        if self.warns:
            return "基本正常，但有需要注意的地方"
        return "全部正常"


def run(cmd: list[str], cwd: Path, timeout: int = 180) -> tuple[int, str]:
    try:
        proc = subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True,
                              timeout=timeout, encoding="utf-8", errors="replace")
    except FileNotFoundError:
        return 127, f"找不到命令: {cmd[0]}"
    except subprocess.TimeoutExpired:
        return 124, f"命令超时: {' '.join(cmd)}"
    output = (proc.stdout or "") + (proc.stderr or "")
    return proc.returncode, output.strip()


def exe(name: str) -> str:
    if os.name == "nt" and not name.endswith(".cmd"):
        found = shutil.which(f"{name}.cmd") or shutil.which(name)
        return found or f"{name}.cmd"
    return shutil.which(name) or name


def check_tools(report: Report) -> None:
    report.add("工具 Python", OK, sys.version.split()[0])
    for name, label, install in (
        ("node", "Node.js", "https://nodejs.org/  下载 LTS 版本"),
        ("npm", "npm", "随 Node.js 一起装"),
        ("git", "Git", "https://git-scm.com/download/win"),
    ):
        path = shutil.which(name)
        if not path:
            report.add(f"工具 {label}", INFO if name == "git" else ERROR, "没找到", install)
            continue
        code, out = run([exe(name), "--version"], Path.cwd(), timeout=30)
        version = out.splitlines()[0] if out else "?"
        if name == "node":
            major = re.search(r"v(\d+)", version)
            if major and int(major.group(1)) < 18:
                report.add(f"工具 {label}", WARN, f"{version}，版本偏旧，建议 18 以上")
            else:
                report.add(f"工具 {label}", OK, version)
        else:
            report.add(f"工具 {label}", OK, version)
    docker = shutil.which("docker")
    if docker:
        report.add("工具 Docker", INFO, "已安装，PostgreSQL 可以用容器跑")
    else:
        report.add("工具 Docker", INFO, "没装。SQLite 不需要它；要用 PostgreSQL 可以改用托管服务")


def check_project(report: Report, root: Path) -> None:
    found = [m for m in MANIFESTS if (root / m).exists()]
    found.extend(f"{part}/package.json" for part in ("backend", "frontend")
                 if (root / part / "package.json").is_file())
    if not found:
        report.add("项目文件", ERROR, "这个目录里没找到 package.json / requirements.txt 等项目标志文件",
                   "确认目录对不对，或者先跑 project_init.py 建骨架")
        return
    report.add("项目文件", OK, "找到 " + "、".join(found))

    for folder in ("backend", "frontend"):
        if (root / folder / "package.json").exists():
            report.add(f"{folder} 依赖", OK if (root / folder / "node_modules").exists() else WARN,
                       "已安装" if (root / folder / "node_modules").exists() else "node_modules 不存在",
                       "" if (root / folder / "node_modules").exists() else f"cd {folder} && npm ci")
    if (root / "package.json").exists():
        report.add("根目录依赖", OK if (root / "node_modules").exists() else WARN,
                   "已安装" if (root / "node_modules").exists() else "node_modules 不存在",
                   "" if (root / "node_modules").exists() else "npm ci")

    for folder in (root, root / "backend", root / "frontend"):
        if not (folder / "package.json").exists():
            continue
        has_lock = any((folder / lock).exists() or (root / lock).exists() for lock in LOCKS)
        report.add(f"{folder.name} 版本锁定", OK if has_lock else WARN,
                   "锁文件在" if has_lock else "没找到锁文件，依赖版本会漂",
                   "" if has_lock else "确认项目使用的包管理器和锁文件")


def check_secrets(report: Report, root: Path) -> None:
    folder = root / "backend" if (root / "backend/.env.example").exists() else root
    env = folder / ".env"
    example = folder / ".env.example"
    if example.exists() and not env.exists():
        report.add("本机配置 .env", WARN, "还没有 .env", f"参考 {example.relative_to(root)} 生成 .env，模板可运行 setup")
    elif env.exists():
        report.add("本机配置 .env", OK, "已存在")
    ignore = root / ".gitignore"
    if ignore.exists():
        text = ignore.read_text(encoding="utf-8", errors="replace")
        report.add(".env 已忽略", OK if ".env" in text else ERROR,
                   "已加入 .gitignore" if ".env" in text else ".gitignore 里没有 .env，有泄露风险",
                   "" if ".env" in text else "在 .gitignore 里加一行 .env")
    if shutil.which("git") and (root / ".git").exists():
        code, out = run(["git", "ls-files"], root, timeout=30)
        tracked = [line for line in out.splitlines() if line.strip()]
        leaked = [t for t in tracked if t.endswith(".env") or ".env" == Path(t).name]
        if leaked:
            report.add("密钥是否进了仓库", ERROR, "这些文件被 Git 跟踪了: " + "、".join(leaked),
                       "git rm --cached <文件> 并在 .gitignore 里加一行")
        elif tracked:
            report.add("密钥是否进了仓库", OK, f"已跟踪 {len(tracked)} 个文件，没有 .env")
        else:
            report.add("密钥是否进了仓库", INFO, "还没有提交过文件")
    else:
        report.add("密钥是否进了仓库", INFO, "不是 Git 仓库，跳过")


def check_docs(report: Report, root: Path) -> None:
    missing, empty = [], []
    for name in DOCS:
        path = root / name
        if not path.exists():
            missing.append(name)
        elif path.stat().st_size < 50:
            empty.append(name)
    if missing:
        report.add("项目档案", ERROR, "缺: " + "、".join(missing),
                   "python project_init.py --name <项目名> --dir . 生成档案模板")
    elif empty:
        report.add("项目档案", WARN, "内容几乎是空的: " + "、".join(empty), "把这些档案填上，换个人才能接手")
    else:
        report.add("项目档案", OK, "五件套齐全")


def check_data(report: Report, root: Path) -> None:
    if (root / "backend/prisma/schema.prisma").exists():
        root = root / "backend"
    db = list(root.glob("*.db")) + list(root.glob("*.sqlite")) + list(root.glob("prisma/*.db"))
    if db:
        report.add("数据库文件", OK, "找到 " + "、".join(p.name for p in db))
    elif (root / "docker-compose.yml").exists() or (root / "compose.yaml").exists():
        report.add("数据库", INFO, "用容器起数据库，先确认容器在跑")
    elif (root / ".env").exists() and "DATABASE_URL" in (root / ".env").read_text(encoding="utf-8", errors="replace"):
        report.add("数据库", INFO, "配了 DATABASE_URL，但本地没找到数据文件，确认迁移跑过没有")
    else:
        report.add("数据库", WARN, "没找到数据库文件", "核对项目的本地建库步骤")


def check_scripts(report: Report, root: Path, fast: bool, prefix: str = "") -> None:
    pkg_path = root / "package.json"
    if not pkg_path.exists():
        return
    try:
        pkg = json.loads(pkg_path.read_text(encoding="utf-8", errors="replace"))
    except json.JSONDecodeError:
        report.add("package.json", ERROR, "格式不对，JSON 解析失败")
        return
    scripts = pkg.get("scripts", {}) or {}
    if not scripts:
        report.add("可用脚本", WARN, "package.json 里没有 scripts")
        return
    report.add("可用脚本", OK, "、".join(sorted(scripts)[:12]))
    if fast:
        report.add("测试与构建", INFO, "按 --fast 跳过")
        return
    for key, label in (("typecheck", "类型检查"), ("lint", "代码检查"), ("test", "单元测试"), ("build", "构建")):
        if key not in scripts:
            continue
        code, out = run([exe("npm"), "run", key], root, timeout=600)
        if code == 0:
            report.add(prefix + label, OK, "通过")
        else:
            tail = "\n".join(out.splitlines()[-12:])
            report.add(prefix + label, ERROR, "没通过", tail)


def check_health(report: Report, root: Path, url: str | None) -> None:
    if not url:
        env = root / ".env"
        if env.exists():
            match = re.search(r"^PORT=(\d+)", env.read_text(encoding="utf-8", errors="replace"), re.M)
            if match:
                url = f"http://localhost:{match.group(1)}/health"
                report.add("健康检查地址", INFO, f"从 .env 读到 {url}")
    if not url:
        report.add("服务是否活着", INFO, "没指定 --url，跳过。启动后可以跑: python verify.py --url http://localhost:3000/health")
        return
    try:
        with urllib.request.urlopen(url, timeout=8) as response:
            body = response.read(400).decode("utf-8", errors="replace")
            report.add("服务是否活着", OK, f"{url} 返回 {response.status}", body[:200])
    except urllib.error.HTTPError as exc:
        report.add("服务是否活着", ERROR, f"{url} 返回 {exc.code}")
    except Exception as exc:  # noqa: BLE001
        report.add("服务是否活着", WARN, f"连不上 {url}（{exc}）",
                   "先启动服务再跑体检，或检查端口对不对")


def render(report: Report) -> str:
    lines = ["", "=" * 56, "  项目体检结果", "=" * 56, ""]
    for check in sorted(report.checks, key=lambda c: ORDER.get(c.level, 1)):
        icon = {OK: "[正常]", INFO: "[说明]", WARN: "[注意]", ERROR: "[问题]"}[check.level]
        lines.append(f"{icon} {check.name}")
        if check.detail:
            lines.append(f"        {check.detail}")
        if check.fix and check.level != OK:
            lines.append(f"        怎么办: {check.fix}")
    lines += ["", "-" * 56, f"  结论: {report.verdict}"]
    if report.errors:
        lines.append(f"  必须处理 {len(report.errors)} 项，注意 {len(report.warns)} 项")
    elif report.warns:
        lines.append(f"  没有致命问题，注意 {len(report.warns)} 项")
    else:
        lines.append("  可以继续往下做")
    lines += ["=" * 56, ""]
    return "\n".join(lines)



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
    parser.add_argument("--dir", default=".", help="项目目录，默认当前目录")
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    parser.add_argument("--fast", action="store_true", help="不跑测试和构建")
    parser.add_argument("--url", help="健康检查地址")
    args = parser.parse_args()

    root = Path(args.dir).resolve()
    report = Report()
    check_tools(report)
    check_project(report, root)
    check_secrets(report, root)
    check_docs(report, root)
    check_data(report, root)
    for part in ("", "backend", "frontend"):
        check_scripts(report, root / part, args.fast, part + " " if part else "")
    if not args.fast or args.url:
        check_health(report, root, args.url)

    if args.json:
        print(json.dumps({"verdict": report.verdict,
                          "checks": [asdict(c) for c in report.checks]},
                         ensure_ascii=False, indent=2))
    else:
        print(render(report))
    return 1 if report.errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
