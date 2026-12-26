"""巡检脚本：主动找出项目里的毛病。

用法:
    python doctor.py --dir .                 # L0 + L1
    python doctor.py --dir . --level 0       # 只跑构建/类型/测试
    python doctor.py --dir . --audit         # 加上依赖漏洞扫描（要联网）
    python doctor.py --dir . --json          # 机器可读

结论只分三档: P0 必须立刻修 / P1 本轮修 / P2 记台账。
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass, asdict, field
from pathlib import Path

P0, P1, P2, INFO = "P0", "P1", "P2", "INFO"
LEVEL_CN = {P0: "必须立刻修", P1: "本轮修", P2: "记台账排期", INFO: "说明"}
SKIP_DIRS = {"node_modules", ".git", "dist", "build", ".venv", "venv", "__pycache__",
             "coverage", ".next", ".nuxt", "out", "target", ".playwright", ".idea", ".vscode"}
SOURCE_EXT = {".ts", ".tsx", ".js", ".jsx", ".vue", ".py", ".java", ".kt", ".go", ".rb", ".php", ".env", ".yml", ".yaml", ".json"}
SECRET_PATTERNS = [
    (re.compile(r"\bsk-[A-Za-z0-9_\-]{16,}"), "OpenAI 风格密钥"),
    (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "AWS 访问密钥"),
    (re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}"), "GitHub 令牌"),
    (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"), "私钥文件内容"),
    (re.compile(r"(?i)\b(password|passwd|secret|api[_-]?key|access[_-]?token)\s*[:=]\s*[\"'][^\"'\s${}]{6,}[\"']"), "代码里写死的密码或密钥"),
]
EMPTY_CATCH = re.compile(r"catch\s*(\([^)]*\))?\s*\{\s*(//[^\n]*)?\s*\}", re.M)
ROUTE_DECOR = re.compile(r"@(Get|Post|Put|Patch|Delete|All)\s*\(")
ROUTE_EXPRESS = re.compile(r"\b(router|app)\.(get|post|put|patch|delete)\s*\(")
GUARD_HINT = re.compile(r"@UseGuards|AuthGuard|@Public|requireAuth|authGuard|isAuthenticated|@Roles|passport|@nestjs/passport|jwt", re.I)


@dataclass
class Finding:
    level: str
    title: str
    detail: str = ""
    fix: str = ""
    where: str = ""


@dataclass
class Report:
    findings: list[Finding] = field(default_factory=list)

    def add(self, level: str, title: str, detail: str = "", fix: str = "", where: str = "") -> None:
        self.findings.append(Finding(level, title, detail, fix, where))

    def of(self, level: str) -> list[Finding]:
        return [f for f in self.findings if f.level == level]


def _use_utf8() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            if not stream.isatty():
                stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass


def exe(name: str) -> str:
    if os.name == "nt" and not name.endswith(".cmd"):
        found = shutil.which(f"{name}.cmd") or shutil.which(name)
        return found or f"{name}.cmd"
    return shutil.which(name) or name


def run(cmd: list[str], cwd: Path, timeout: int = 600) -> tuple[int, str]:
    try:
        proc = subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True,
                              timeout=timeout, encoding="utf-8", errors="replace")
    except FileNotFoundError:
        return 127, f"找不到命令 {cmd[0]}"
    except subprocess.TimeoutExpired:
        return 124, f"命令超时: {' '.join(cmd)}"
    return proc.returncode, ((proc.stdout or "") + (proc.stderr or "")).strip()


def iter_files(root: Path):
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        if path.suffix.lower() in SOURCE_EXT or path.name in {".env", ".env.local", ".env.production"}:
            yield path


def scan_secrets(report: Report, root: Path) -> None:
    for path in iter_files(root):
        if path.name.startswith(".env.example"):
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if len(text) > 2_000_000:
            continue
        seen: set[tuple[str, int]] = set()
        for pattern, label in SECRET_PATTERNS:
            for match in pattern.finditer(text):
                line = text.count("\n", 0, match.start()) + 1
                key = (str(path.relative_to(root)), line)
                if key in seen:
                    continue
                seen.add(key)
                report.add(P0, f"疑似{label}",
                           f"第 {line} 行，内容已隐藏",
                           "先在本机核实。若是真实凭据，请轮换并移出源码，不要把原文发给别人。",
                           str(path.relative_to(root)))


def scan_swallowed(report: Report, root: Path) -> None:
    for path in iter_files(root):
        if path.suffix.lower() not in {".ts", ".tsx", ".js", ".jsx", ".vue", ".py"}:
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for match in EMPTY_CATCH.finditer(text):
            line = text.count("\n", 0, match.start()) + 1
            report.add(P1, "异常被吞掉了",
                       f"第 {line} 行有一个空的 catch，出错时不会有任何提示",
                       "至少记一行日志，或者把错误提示给用户看",
                       str(path.relative_to(root)))


def scan_lockfiles(report: Report, root: Path) -> None:
    has_pkg = (root / "package.json").exists()
    locks = ["package-lock.json", "pnpm-lock.yaml", "yarn.lock", "bun.lockb"]
    found = [l for l in locks if (root / l).exists()]
    if has_pkg and not found:
        report.add(P1, "依赖没有锁版本",
                   "没有 lock 文件，下次装出来的版本可能不一样，今天能跑明天可能就崩",
                   "跑一次 npm install，提交生成的 package-lock.json")


def scan_licenses(report: Report, root: Path) -> None:
    counts = {"绿灯": 0, "黄灯": 0, "橙灯": 0, "红灯": 0, "未知": 0}
    reds: list[str] = []
    oranges: list[str] = []
    unknowns: list[str] = []
    for modules in ("node_modules", "backend/node_modules", "frontend/node_modules"):
        base = root / modules
        if not base.is_dir():
            continue
        for pkg in [*base.glob("*/package.json"), *base.glob("@*/*/package.json")]:
            try:
                data = json.loads(pkg.read_text(encoding="utf-8", errors="replace"))
            except (json.JSONDecodeError, OSError):
                continue
            name = data.get("name") or pkg.parent.name
            lic = data.get("license")
            if isinstance(lic, dict):
                lic = lic.get("type")
            lic = lic if isinstance(lic, str) and lic else "UNKNOWN"
            upper = lic.upper()
            if upper in {"MIT", "APACHE-2.0", "BSD-2-CLAUSE", "BSD-3-CLAUSE", "ISC", "0BSD", "UNLICENSE"}:
                counts["绿灯"] += 1
            elif " AND " in upper or " OR " in upper or "LGPL" in upper or "MPL" in upper:
                counts["黄灯"] += 1
            elif "AGPL" in upper or upper in {"UNLICENSED", "NONE"}:
                counts["红灯"] += 1
                reds.append(f"{name} ({lic})")
            elif "GPL" in upper:
                counts["橙灯"] += 1
                oranges.append(f"{name} ({lic})")
            else:
                counts["未知"] += 1
                unknowns.append(f"{name} ({lic})")
    total = sum(counts.values())
    if total:
        summary = "、".join(f"{k} {v}" for k, v in counts.items() if v)
        detail = summary
        if reds:
            detail += "；红灯: " + "、".join(reds[:10])
        if oranges:
            detail += "；橙灯: " + "、".join(oranges[:10])
        if unknowns:
            detail += "；待核对: " + "、".join(unknowns[:10])
        if reds or oranges:
            report.add(P1, "对外分发或提供服务前请核对许可", detail,
                       "按实际使用方式核对原许可和替代方案，未确认前暂停引入。", "node_modules")
        elif unknowns or counts["黄灯"]:
            report.add(P2, "部分依赖许可需要确认", detail,
                       "发布前核对依赖目录中的 LICENSE、NOTICE 和使用条件。", "node_modules")
        else:
            report.add(INFO, "依赖许可证", summary, "", "node_modules")


def scan_deprecated(report: Report, root: Path) -> None:
    names: set[str] = set()
    for lock in ("package-lock.json", "backend/package-lock.json", "frontend/package-lock.json", "pnpm-lock.yaml"):
        path = root / lock
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        names = set(re.findall(r'"(?:name|version)":\s*"([^"]+)"', text)) if lock.endswith(".json") else set()
        deprecated = re.findall(r'"deprecated":\s*"([^"]+)"', text)
        if deprecated:
            report.add(P1, "有依赖被标记为废弃",
                       f"{len(deprecated)} 处: " + "；".join(deprecated[:5]),
                       "换成维护中的替代品")
        break


def scan_prisma_drift(report: Report, root: Path) -> None:
    schema = root / "prisma" / "schema.prisma"
    if not schema.exists():
        for candidate in ("backend/prisma/schema.prisma", "server/prisma/schema.prisma"):
            if (root / candidate).exists():
                schema = root / candidate
                break
    if not schema.exists():
        return
    text = schema.read_text(encoding="utf-8", errors="replace")
    models = re.findall(r"model\s+(\w+)\s*\{(.*?)\}", text, re.S)
    if not models:
        return
    sql_dir = schema.parent / "migrations"
    sql = ""
    if sql_dir.is_dir():
        for file in sorted(sql_dir.glob("*/migration.sql")):
            sql += file.read_text(encoding="utf-8", errors="replace")
    if not sql:
        report.add(P1, "Prisma 模型存在但没有迁移文件",
                   f"{len(models)} 个模型，没有 migrations 目录",
                   "按项目文档确认迁移目录和命令，模板在 backend 中使用 npm run prisma:migrate")
        return
    missing: list[str] = []
    model_names = {name for name, _ in models}
    for model, body in models:
        fields = re.findall(r"^\s+(\w+)[ \t]+(\w+)", body, re.M)
        for field, field_type in fields:
            if field_type in model_names or field in {"id", "createdAt", "updatedAt"}:
                continue
            if field.lower() not in sql.lower():
                missing.append(f"{model}.{field}")
    if missing:
        report.add(P1, "模型和数据库对不上",
                   "这些字段在迁移文件里找不到: " + "、".join(missing[:15]),
                   "先核对字段映射和迁移记录，确认缺失后按项目文档生成迁移。")


def scan_route_auth(report: Report, root: Path) -> None:
    suspects: list[str] = []
    total_routes = 0
    for path in iter_files(root):
        if path.suffix.lower() not in {".ts", ".tsx", ".js", ".jsx"}:
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        routes = len(ROUTE_DECOR.findall(text)) + len(ROUTE_EXPRESS.findall(text))
        if not routes:
            continue
        total_routes += routes
        if not GUARD_HINT.search(text):
            suspects.append(f"{path.relative_to(root)}（{routes} 个接口）")
    if suspects:
        report.add(P1, "有接口文件里看不到登录校验",
                   f"共 {total_routes} 个接口。以下文件的接口需要人工确认有没有鉴权: "
                   + "、".join(suspects[:10]),
                   "对照接口约定，确认该功能是否公开、是否统一处理了登录。")


def scan_env_leak(report: Report, root: Path) -> None:
    env = root / ".env"
    if env.exists():
        tracked = None
        if shutil.which("git") and (root / ".git").exists():
            code, out = run(["git", "ls-files"], root, timeout=30)
            tracked = [line for line in out.splitlines() if line.strip()]
        if tracked is not None:
            leaked = [t for t in tracked if Path(t).name == ".env"]
            if leaked:
                report.add(P0, ".env 进了版本库", "、".join(leaked),
                           "git rm --cached .env，并在 .gitignore 里加一行 .env")


def run_level0(report: Report, root: Path) -> None:
    targets = [root]
    for sub in ("backend", "frontend", "server", "api"):
        if (root / sub / "package.json").exists():
            targets.append(root / sub)
    found_any = False
    for target in targets:
        pkg_path = target / "package.json"
        if not pkg_path.exists():
            continue
        found_any = True
        try:
            scripts = json.loads(pkg_path.read_text(encoding="utf-8", errors="replace")).get("scripts", {}) or {}
        except json.JSONDecodeError:
            report.add(P1, "package.json 格式不对", str(pkg_path.relative_to(root)))
            continue
        for key, label in (("typecheck", "类型检查"), ("lint", "代码检查"), ("test", "单元测试"), ("build", "构建")):
            if key not in scripts:
                continue
            code, out = run([exe("npm"), "run", key], target)
            where = str(pkg_path.relative_to(root))
            if code == 0:
                report.add(INFO, f"{label}通过", where=where)
            else:
                tail = "\n".join(out.splitlines()[-15:])
                report.add(P1, f"{label}没通过", tail, "按上面的报错改，改完重跑", where)
    if not found_any:
        report.add(INFO, "没找到 package.json，跳过 L0 的构建和测试")


def run_audit(report: Report, root: Path) -> None:
    if not (root / "package.json").exists():
        return
    code, out = run([exe("npm"), "audit", "--json"], root, timeout=180)
    if code == 127:
        report.add(INFO, "没跑成漏洞扫描", "找不到 npm")
        return
    try:
        data = json.loads(out or "{}")
    except json.JSONDecodeError:
        report.add(INFO, "漏洞扫描没返回可解析的结果")
        return
    meta = data.get("metadata", {}).get("vulnerabilities", {})
    critical = meta.get("critical", 0)
    high = meta.get("high", 0)
    total = meta.get("total", 0)
    if critical:
        report.add(P0, f"依赖里有 {critical} 个严重漏洞", f"共 {total} 个漏洞，高危 {high} 个",
                   "npm audit fix 能修的先修；修不了换库")
    elif high:
        report.add(P1, f"依赖里有 {high} 个高危漏洞", f"共 {total} 个漏洞",
                   "npm audit fix 能修的先修")
    elif total:
        report.add(P2, f"依赖里有 {total} 个低危漏洞", "", "排期处理")
    else:
        report.add(INFO, "依赖漏洞扫描通过")


def render(report: Report) -> str:
    lines = ["", "=" * 60, "  项目巡检报告", "=" * 60]
    order = {P0: 0, P1: 1, P2: 2, INFO: 3}
    for finding in sorted(report.findings, key=lambda f: order.get(f.level, 4)):
        lines.append("")
        lines.append(f"[{finding.level}] {finding.title}")
        if finding.where:
            lines.append(f"      位置: {finding.where}")
        if finding.detail:
            for row in finding.detail.splitlines()[:6]:
                lines.append(f"      {row}")
        if finding.fix:
            lines.append(f"      怎么办: {finding.fix}")
    counts = {lvl: len(report.of(lvl)) for lvl in (P0, P1, P2, INFO)}
    lines += ["", "-" * 60,
              f"  P0 {counts[P0]} 个（必须立刻修）  P1 {counts[P1]} 个（本轮修）  P2 {counts[P2]} 个（记台账）",
              f"  结论: " + ("有必须立刻处理的问题" if counts[P0] else
                              "没有紧急问题，有本轮要修的" if counts[P1] else
                              "没有发现明显问题"),
              "-" * 60, ""]
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dir", default=".", help="项目目录")
    parser.add_argument("--level", type=int, default=1, choices=[0, 1], help="0=只跑构建测试，1=全量")
    parser.add_argument("--audit", action="store_true", help="加上依赖漏洞扫描（要联网）")
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    args = parser.parse_args()
    _use_utf8()

    root = Path(args.dir).resolve()
    report = Report()
    if not root.is_dir():
        parser.error("找不到项目目录，请核对 --dir")
    run_level0(report, root)
    if args.level >= 1:
        scan_secrets(report, root)
        scan_env_leak(report, root)
        scan_swallowed(report, root)
        scan_lockfiles(report, root)
        scan_licenses(report, root)
        scan_deprecated(report, root)
        scan_prisma_drift(report, root)
        scan_route_auth(report, root)
    if args.audit:
        run_audit(report, root)

    if args.json:
        print(json.dumps({"p0": len(report.of(P0)), "p1": len(report.of(P1)),
                          "p2": len(report.of(P2)),
                          "findings": [asdict(f) for f in report.findings]},
                         ensure_ascii=False, indent=2))
    else:
        print(render(report))
    return 1 if report.of(P0) or report.of(P1) else 0


if __name__ == "__main__":
    raise SystemExit(main())
