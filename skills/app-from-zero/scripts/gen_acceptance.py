#!/usr/bin/env python3
"""生成给人看的验收清单。

给完全不懂编程的人用：不需要会读代码，照着一项一项点，勾选或写下卡在哪。

用法:
    python gen_acceptance.py --dir ./myapp
    python gen_acceptance.py --dir ./myapp --out ./myapp/ACCEPTANCE.md

产物是一份 ACCEPTANCE.md，包含三部分：
    一、固定要试的场景（登录、空数据、越权、重复提交……）
    二、按项目实际接口和页面生成的用例
    三、卡住时怎么反馈
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

SKIP_DIRS = {"node_modules", ".git", "dist", "build", ".venv", "__pycache__", "coverage"}
GENERIC_CASES = [
    ("第一次打开", "第一次打开这个软件，没有登录过，没有任何数据。", "页面能正常打开，不是一片空白，也没有报错弹窗。"),
    ("空着的时候", "库里一条数据都没有的时候打开每个页面。", "不会崩，页面给一句「还没有数据」之类的话，而不是白屏或报错。"),
    ("登录", "用正确账号密码登录，再用错误密码试一次。", "正确能进；错误密码有明确提示，不会静悄悄地没反应。"),
    ("登录过期", "请助手在本地准备已过期的测试登录状态，再打开页面。无法准备就跳过。", "自动回到登录页，而不是一直转圈或报错。"),
    ("只填一半就提交", "填一半表单就点保存（比如标题只写一个字）。", "有明确提示说哪里不对，数据没有被存进去。"),
    ("超长输入", "在一个输入框里粘贴几千个字。", "要么限制长度并提示，要么能正常保存，不崩。"),
    ("奇怪字符", "在输入框里输入中文、引号和表情。", "原样存下来或被拦下，不会导致页面报错，也不会被执行。"),
    ("重复提交", "在保存按钮上快速连点十几次。", "只生成一条数据，不是十条。"),
    ("切换账号", "若有两个本地演示账号，退出后再换一个登录。", "界面显示新账号，退出前的个人资料不会残留。"),
    ("没登录直接进", "退出登录后，直接在网址栏输入某个页面的地址。", "被弹回登录页，看不到内容。"),
    ("刷新和后退", "在每个页面刷新一次、按浏览器后退一次。", "页面正常，不报错，不出现空白。"),
    ("手机上看", "把窗口拉窄到手机那么宽（或者用手机打开）。", "字不重叠、按钮不跑出屏幕、能点。"),
    ("出错了怎么办", "请助手模拟一次保存失败，再点保存。", "提示是人话，告诉你下一步怎么办，不是「出错了」三个字。"),
    ("数据还在吗", "重启服务（或者关掉再打开），看刚才填的数据还在不在。", "数据还在。"),
]

QUICK_CASES = [
    ("能不能打开", "第一次打开这个软件。", "能看到界面，不是一片空白，也不弹错。"),
    ("能不能登录", "用给的账号密码登录。", "能进去，进去以后能看到内容。"),
    ("能不能记一条", "新增一条内容，保存。", "保存成功，列表里能看到刚才那条。"),
    ("刷新还能看到吗", "点刷新，找刚刚新增的那一条。", "能找到，内容没变。"),
    ("能不能退出", "点退出，再按一次浏览器的后退键。", "仍需登录才能继续。"),
]

CONTROLLER_RE = re.compile(r"@Controller\(\s*['\"]([^'\"]*)['\"]")
ROUTE_RE = re.compile(r"@(Get|Post|Put|Patch|Delete)\(\s*(?:['\"]([^'\"]*)['\"])?")
EXPRESS_RE = re.compile(r"\b(?:router|app)\.(get|post|put|patch|delete)\(\s*['\"]([^'\"]+)['\"]")
METHOD_CN = {"GET": "看", "POST": "加", "PUT": "改", "PATCH": "改", "DELETE": "删"}


def _use_utf8() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            if not stream.isatty():
                stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass


def iter_sources(root: Path, suffix: str):
    for path in root.rglob("*" + suffix):
        if not path.is_file():
            continue
        if SKIP_DIRS & set(path.parts):
            continue
        yield path


def find_routes(root: Path) -> list[tuple[str, str, str]]:
    """返回 (方法, 路径, 来源文件)。"""
    routes: list[tuple[str, str, str]] = []
    seen: set[tuple[str, str]] = set()
    for path in iter_sources(root, ".ts"):
        if path.name.endswith(".d.ts"):
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if "@Controller(" not in text:
            continue
        prefix_match = CONTROLLER_RE.search(text)
        prefix = prefix_match.group(1) if prefix_match else ""
        for match in ROUTE_RE.finditer(text):
            method = match.group(1).upper()
            tail = match.group(2) or ""
            full = (prefix + "/" + tail).replace("//", "/").rstrip("/") or "/"
            if not full.startswith("/"):
                full = "/" + full
            if (method, full) in seen:
                continue
            seen.add((method, full))
            routes.append((method, full, path.relative_to(root).as_posix()))
    for path in iter_sources(root, ".js"):
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for match in EXPRESS_RE.finditer(text):
            method = match.group(1).upper()
            full = match.group(2)
            if (method, full) in seen:
                continue
            seen.add((method, full))
            routes.append((method, full, path.relative_to(root).as_posix()))
    return routes


def find_pages(root: Path) -> list[str]:
    pages: list[str] = []
    for base in ("frontend/src/views", "src/views", "web/src/views", "frontend/src/pages"):
        folder = root / base
        if not folder.is_dir():
            continue
        for path in sorted(folder.glob("*.vue")):
            pages.append(path.stem)
        for path in sorted(folder.glob("*.tsx")):
            pages.append(path.stem)
    if not pages:
        for path in iter_sources(root, ".vue"):
            pages.append(path.stem)
    return pages


def find_api_doc(root: Path) -> list[tuple[str, str, str]]:
    """从 docs/api.md 的表格里读接口清单。"""
    path = root / "docs" / "api.md"
    if not path.is_file():
        return []
    rows: list[tuple[str, str, str]] = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) < 3:
            continue
        if cells[0].lower() in {"方法", "method"} or set(cells[0]) <= {"-", ":"}:
            continue
        if set(cells[1]) <= {"-", ":"}:
            continue
        rows.append((cells[0].upper(), cells[1], cells[2]))
    return rows


def render(root: Path) -> str:
    lines: list[str] = []
    add = lines.append

    add("# 验收清单")
    add("")
    add("> 这份清单是给**不懂编程的人**用的。照着一项一项试，"
        "能用的打勾，不能用的写下卡在哪。")
    add("")
    add("不需要会读代码，也不需要懂技术。看到界面不对、点不动、报错，"
        "直接写下来就行。")
    add("")
    add("只用虚构数据。遇到看不懂的步骤可直接跳过。反馈前遮住姓名、手机号和密码。")
    add("")
    add("---")
    add("")
    add("## 先跑这 5 项（5 分钟版）")
    add("")
    add("时间不够、或者不知道从哪开始，就只跑这 5 项。按顺序试就行。")
    add("")
    add("| # | 试什么 | 期望 | 通过 | 卡在哪 |")
    add("| --- | --- | --- | --- | --- |")
    for index, (name, how, expect) in enumerate(QUICK_CASES, start=1):
        add(f"| {index} | **{name}**：{how} | {expect} | ☐ | |")
    add("")
    add("这 5 项都过了，再往下跑完整的清单。")
    add("")
    add("---")
    add("")

    add("## 一、固定要试的场景")
    add("")
    add("只试适用的项目，没做的写「未测」。")
    add("")
    add("| # | 怎么试 | 期望看到什么 | 通过 | 卡在哪 |")
    add("| --- | --- | --- | --- | --- |")
    for index, (name, how, expect) in enumerate(GENERIC_CASES, start=1):
        add(f"| {index} | **{name}**：{how} | {expect} | ☐ | |")
    add("")
    pages = find_pages(root)
    if pages:
        add("## 二、每个页面都要点一遍")
        add("")
        add("| 页面 | 打开了吗 | 有没有报错 | 记一句 |")
        add("| --- | --- | --- | --- |")
        for page in pages:
            label = {"LoginView": "登录", "TicketsView": "报修单"}.get(page, page)
            add(f"| {label} | ☐ | ☐ | |")
        add("")

    doc_rows = find_api_doc(root)
    routes = find_routes(root)
    merged: list[tuple[str, str, str]] = []
    seen: set[tuple[str, str]] = set()
    for method, url, note in doc_rows:
        if (method, url) in seen:
            continue
        seen.add((method, url))
        merged.append((method, url, note))
    for method, url, where in routes:
        if (method, url) in seen:
            continue
        seen.add((method, url))
        merged.append((method, url, where))
    if merged:
        add("## 三、交给助手核对的功能清单（试用者可跳过）")
        add("")
        add("| 动作 | 地址 | 期望 | 通过 | 卡在哪 |")
        add("| --- | --- | --- | --- | --- |")
        for method, url, note in merged:
            action = METHOD_CN.get(method, method)
            expect = note if note and not note.startswith(("src/", "backend/", "frontend/")) else "能正常反应"
            add(f"| {action} | {method} {url} | {expect} | ☐ | |")
        add("")

    add("## 四、卡住的时候怎么写")
    add("")
    add("不用描述技术细节，只要写清楚三件事：")
    add("")
    add("1. **你当时在做什么**（例如「点新增，填了标题，点了保存」）")
    add("2. **你期待看到什么**（例如「希望列表里多一条」）")
    add("3. **实际看到了什么**（例如「页面变白了」「提示出错了」）")
    add("")
    add("如果是空白页或报错，再补一句：**页面上显示的原文是什么**（截图最好）。")
    add("")
    add("写不出来的，就勾上卡住那一栏，简单说一句「不知道哪里不对」。"
        "这比硬凑好——**描述不清不是你的问题，是我们要解决的问题。**")
    add("")
    add("---")
    add("")
    add(f"项目目录：`{root.name}`　·　验收人：＿＿＿＿＿　·　日期：＿＿＿＿＿")
    add("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dir", default=".", help="项目目录")
    parser.add_argument("--out", default="", help="输出文件，默认写到项目目录的 ACCEPTANCE.md")
    args = parser.parse_args()
    _use_utf8()

    root = Path(args.dir).resolve()
    if not root.is_dir():
        print("找不到项目目录，请核对 --dir。", file=sys.stderr)
        return 1
    out = Path(args.out) if args.out else root / "ACCEPTANCE.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    try:
        with out.open("x", encoding="utf-8", newline="\n") as handle:
            handle.write(render(root))
    except FileExistsError:
        print("已保留现有验收记录。如需另一份，请用 --out 指定新文件名。", file=sys.stderr)
        return 1
    print(f"已生成验收清单：{out}")
    print("把它交给不懂编程的人，照着一项一项试。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
