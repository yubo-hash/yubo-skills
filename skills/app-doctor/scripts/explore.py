#!/usr/bin/env python3
"""AI 自驱探索（T1：接口层）。自己去找 bug，不用人报。

不需要浏览器，任何能跑起来的服务都能扫。专门找四类问题：
  1. 漏鉴权   —— 没登录就能读写数据（P0）
  2. 校验缺失 —— 空参数、超长输入、奇怪字符被直接接受，或者直接把服务搞崩（P1）
  3. 幂等缺失 —— 同一个请求发两次会造出两条数据（P1）
  4. 异常泄漏 —— 500 响应里带出了堆栈或数据库细节（P1）

用法:
    python explore.py --base http://localhost:3000
    python explore.py --base http://localhost:3000 --api-doc docs/api.md
    python explore.py --base http://localhost:3000 --user demo --pass demo1234
    python explore.py --base http://localhost:3000 --json
"""
from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request
from dataclasses import dataclass, asdict, field
from pathlib import Path

P0, P1, P2, INFO = "P0", "P1", "P2", "INFO"
LEVEL_CN = {P0: "必须立刻修", P1: "本轮修", P2: "记台账排期", INFO: "说明"}

LONG_TEXT = "超长输入" + "啊" * 3000
WEIRD_VALUES = [
    "<script>alert(1)</script>",
    "'; DROP TABLE tickets; --",
    "../../etc/passwd",
    "🙂🙂🙂",
    "%00",
]

GENERIC_BODY = {
    "title": "探索测试",
    "name": "探索测试",
    "username": "explore_probe",
    "email": "explore@example.com",
    "password": "Explore1234",
    "content": "探索测试",
    "description": "探索测试",
    "phone": "13800000000",
    "value": "explore",
    "status": "open",
}


@dataclass
class Finding:
    level: str
    title: str
    detail: str = ""
    fix: str = ""
    where: str = ""


@dataclass
class Route:
    method: str
    path: str
    note: str = ""
    needs_auth: bool = True
    roles: str = ""


@dataclass
class Report:
    findings: list[Finding] = field(default_factory=list)
    probes: int = 0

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


def parse_api_doc(path: Path) -> list[Route]:
    """读 docs/api.md 里的接口表。列：方法 | 路径 | 作用 | 需要登录 | 需要角色"""
    routes: list[Route] = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) < 2:
            continue
        method = cells[0].upper()
        if method not in {"GET", "POST", "PUT", "PATCH", "DELETE"}:
            continue
        url = cells[1]
        note = cells[2] if len(cells) > 2 else ""
        needs_auth = True
        roles = ""
        if len(cells) > 3:
            flag = cells[3]
            if flag in {"否", "不需要登录", "no", "No"}:
                needs_auth = False
            roles = cells[4] if len(cells) > 4 else ""
        routes.append(Route(method, url, note, needs_auth, roles))
    return routes


def probe(base: str, method: str, path: str, token: str | None = None,
          body: object | None = None) -> tuple[int, str]:
    """打一个请求，返回 (状态码, 响应体前 500 字)。"""
    url = base.rstrip("/") + path
    data = None
    headers = {"Accept": "*/*"}
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = "Bearer " + token
    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            return response.status, response.read(500).decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read(500).decode("utf-8", errors="replace")
    except Exception as exc:  # noqa: BLE001
        # 令牌之类如果带了非 ASCII 字符，请求头根本发不出去
        if isinstance(exc, UnicodeEncodeError):
            return 0, "请求头里有非 ASCII 字符，发不出去：" + str(exc)
        return 0, str(exc)


def login(base: str, username: str, password: str, login_path: str) -> str | None:
    status, body = probe(base, "POST", login_path, body={"username": username, "password": password})
    if status not in (200, 201):
        return None
    try:
        return json.loads(body).get("accessToken")
    except (json.JSONDecodeError, AttributeError):
        return None


def stack_leak(body: str) -> bool:
    markers = ["at Object.", ".ts:", ".js:", "PrismaClientKnownRequestError", "node_modules",
               "SQLITE_", "SELECT ", "INSERT INTO", "Traceback (most recent call"]
    return any(marker in body for marker in markers)


def explore_route(base: str, route: Route, token: str | None, report: Report) -> None:
    where = f"{route.method} {route.path}"

    if route.needs_auth:
        status, body = probe(base, route.method, route.path, token=None)
        report.probes += 1
        if status == 0:
            report.add(P1, "请求失败", f"没登录时请求直接失败：{body[:200]}", "先确认服务是活的", where)
        elif status in (200, 201):
            report.add(P0, "没登录就能访问这个接口",
                       f"不带任何登录信息也返回了 {status}，返回内容：{body[:200]}",
                       "这个接口必须加登录校验，属于严重问题", where)
        elif status not in (401, 403, 405):
            report.add(P1, "没登录时的返回不对",
                       f"期望 401 或 403，实际 {status}",
                       "统一改成 401 并给出「请先登录」", where)

        status, body = probe(base, route.method, route.path, token="not-a-real-token")
        report.probes += 1
        if status in (200, 201):
            report.add(P0, "拿一个乱写的令牌也能访问",
                       f"返回了 {status}",
                       "令牌校验形同虚设", where)
        elif status not in (401, 403):
            report.add(P1, "令牌无效时的返回不对", f"实际 {status}", "应该是 401", where)

    if route.method in {"POST", "PUT", "PATCH"}:
        status, body = probe(base, route.method, route.path, token=token, body={})
        report.probes += 1
        if status == 0:
            report.add(P1, "空参数把服务打挂了", body[:200], "入口要校验必填项", where)
        elif status >= 500:
            report.add(P1, "空参数导致服务端报错",
                       f"返回 {status}，内容：{body[:200]}",
                       "缺参数要返回 400，不要让服务抛异常", where)
        elif status in (200, 201):
            report.add(P1, "空参数也被接受了",
                       f"返回 {status}，内容：{body[:200]}",
                       "必填项要在入口校验掉", where)

        status, body = probe(base, route.method, route.path, token=token,
                             body={"title": LONG_TEXT, "name": LONG_TEXT, "content": LONG_TEXT})
        report.probes += 1
        if status == 0 or status >= 500:
            report.add(P1, "超长输入把服务打挂了",
                       f"返回 {status}，内容：{body[:200]}",
                       "限制长度，或者至少不要崩", where)

        for weird in WEIRD_VALUES:
            status, body = probe(base, route.method, route.path, token=token,
                                 body={"title": weird, "name": weird, "content": weird,
                                       "username": weird, "email": weird})
            report.probes += 1
            if status == 0 or status >= 500:
                report.add(P1, "奇怪字符把服务打挂了",
                           f"输入 {weird[:30]!r} 时返回 {status}",
                           "检查有没有拼接 SQL，或者没做长度和类型校验", where)
                break

    status, body = probe(base, route.method, route.path, token=token)
    report.probes += 1
    if status >= 500 and stack_leak(body):
        report.add(P1, "报错时把内部细节漏出来了",
                   f"返回 {status}，内容里能看到代码或数据库信息",
                   "生产环境不要把堆栈返回给前端", where)


def check_idempotency(base: str, route: Route, token: str | None, report: Report) -> None:
    """同一个请求发两次，看会不会造出两条数据。"""
    status1, body1 = probe(base, route.method, route.path, token=token, body=GENERIC_BODY)
    if status1 not in (200, 201):
        return
    status2, body2 = probe(base, route.method, route.path, token=token, body=GENERIC_BODY)
    report.probes += 2
    if status2 not in (200, 201):
        return
    try:
        first = json.loads(body1)
        second = json.loads(body2)
    except json.JSONDecodeError:
        return
    first_id = first.get("id") if isinstance(first, dict) else None
    second_id = second.get("id") if isinstance(second, dict) else None
    if first_id and second_id and first_id != second_id:
        report.add(P1, "同一个请求发两次会造出两条数据",
                   f"第一次返回 id={first_id}，第二次返回 id={second_id}",
                   "加幂等键或者唯一约束，防止用户连点造成重复数据",
                   f"{route.method} {route.path}")


def render(report: Report) -> str:
    lines = ["", "=" * 60, "  AI 自驱探索报告", "=" * 60]
    order = {P0: 0, P1: 1, P2: 2, INFO: 3}
    for finding in sorted(report.findings, key=lambda f: order.get(f.level, 4)):
        lines.append("")
        lines.append(f"[{finding.level}] {finding.title}")
        if finding.where:
            lines.append(f"      位置: {finding.where}")
        for row in finding.detail.splitlines()[:4]:
            lines.append(f"      {row}")
        if finding.fix:
            lines.append(f"      怎么办: {finding.fix}")
    counts = {lvl: len(report.of(lvl)) for lvl in (P0, P1, P2)}
    lines += ["", "-" * 60,
              f"  一共试了 {report.probes} 次请求",
              f"  P0 {counts[P0]} 个 · P1 {counts[P1]} 个 · P2 {counts[P2]} 个",
              "  结论: " + ("有必须立刻处理的问题" if counts[P0] else
                           "没有紧急问题，有本轮要修的" if counts[P1] else
                           "这一轮没探出问题（不代表没问题，只代表这些常见坑没踩到）"),
              "-" * 60, ""]
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="http://localhost:3000", help="服务地址")
    parser.add_argument("--api-doc", default="docs/api.md", help="接口清单，默认 docs/api.md")
    parser.add_argument("--user", default="", help="登录账号")
    parser.add_argument("--pass", dest="password", default="", help="登录密码")
    parser.add_argument("--login-path", default="/api/auth/login", help="登录接口地址")
    parser.add_argument("--no-auth-check", action="store_true", help="不检查漏鉴权")
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    args = parser.parse_args()
    _use_utf8()

    report = Report()
    doc = Path(args.api_doc)
    if not doc.is_file():
        doc = Path.cwd() / "docs" / "api.md"
    if not doc.is_file():
        print(f"找不到接口清单 {args.api_doc}")
        print("先在 docs/api.md 里写清楚有哪些接口（方法、路径、作用、是否需要登录），再来跑。")
        return 2
    routes = parse_api_doc(doc)
    if not routes:
        print(f"{doc} 里没解析出接口。表格至少要有「方法 | 路径 | 作用 | 需要登录」四列。")
        return 2

    def say(message: str) -> None:
        # --json 时 stdout 只能是 JSON，说明性文字走 stderr
        print(message, file=sys.stderr if args.json else sys.stdout)

    token = None
    if args.user and args.password:
        token = login(args.base, args.user, args.password, args.login_path)
        if not token:
            say(f"用 {args.user} 登录失败，鉴权相关的检查会跳过（其它检查照常）")
        else:
            say(f"已登录 {args.user}，开始探索 {len(routes)} 个接口")
    else:
        say(f"没给账号密码，只做不需要登录的检查。共 {len(routes)} 个接口")

    for route in routes:
        if route.path.endswith(":id/status") or ":id" in route.path:
            continue
        explore_route(args.base, route, token, report)
        if route.method == "POST" and not args.no_auth_check:
            check_idempotency(args.base, route, token, report)

    if args.json:
        print(json.dumps({"p0": len(report.of(P0)), "p1": len(report.of(P1)),
                          "probes": report.probes,
                          "findings": [asdict(f) for f in report.findings]},
                         ensure_ascii=False, indent=2))
    else:
        print(render(report))
    return 1 if report.of(P0) or report.of(P1) else 0


if __name__ == "__main__":
    raise SystemExit(main())
