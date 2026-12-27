"""命令行入口。

  python -m market_ticker daemon [--port 8756]   启动本地守护进程
  python -m market_ticker mcp                    以 MCP stdio 服务运行（给各 Agent 用）
  python -m market_ticker overlay                启动桌面悬浮挂件
  python -m market_ticker doctor                 自检：各数据源网络可用性
  python -m market_ticker quotes [标的...]       终端里看行情
  python -m market_ticker catalog 关键词          搜索可用标的
"""
from __future__ import annotations

import argparse
import json
import sys
from typing import Any
from typing import List, Optional

from . import __version__, catalog, render


def _print(text: str) -> None:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass
    print(text)


def cmd_daemon(args) -> int:
    from .daemon import main as daemon_main

    argv: List[str] = []
    if args.port:
        argv += ["--port", str(args.port)]
    return daemon_main(argv)


def cmd_mcp(args) -> int:
    from .mcp_server import main as mcp_main

    return mcp_main()


def cmd_overlay(args) -> int:
    action = (getattr(args, "action", None) or "").lower()
    if action in ("show", "hide"):
        # 只是改开关，不新起进程；正在跑的挂件一秒内就会自己跟上
        from .settings import Settings, overlay_running

        settings = Settings()
        visible = action == "show"
        settings.set("overlay_visible", visible)
        try:
            from .overlay import LocalClient

            LocalClient().request("/api/overlay", "POST", {"visible": visible})
        except Exception:  # noqa: BLE001
            pass
        if overlay_running():
            _print(f"桌面挂件已{'显示' if visible else '隐藏'}。")
        else:
            _print("显示开关已更新。挂件进程未运行，请执行 python -m market_ticker overlay。")
        return 0

    from .overlay import main as overlay_main

    return overlay_main()


def cmd_doctor(args) -> int:
    from .engine import Engine
    from .settings import Settings

    settings = Settings()
    engine = Engine(settings)
    _print(f"market-ticker {__version__}")
    _print(f"配置目录：{settings.path}")
    mode = settings.get("proxy_mode", "auto")
    mode_text = {
        "auto": "自动（每个数据源自己挑能走通的线路）",
        "system": "只走系统代理",
        "direct": "只直连",
        "custom": f"指定代理 {settings.get('proxy')}",
    }.get(mode, mode)
    _print(f"当前线路策略：{mode_text}")
    _print("")
    _print("正在探测数据源……")
    report = engine.probe(force=True)
    _print(render.class_support_summary(report))
    _print("")
    _print("各数据源明细：")
    for key, info in (report.get("providers") or {}).items():
        mark = "✅" if info["status"] == "ok" else "⛔" if info["status"] == "blocked" else "⚠"
        route = {"__system__": "系统代理", "__direct__": "直连"}.get(
            info.get("route", ""), info.get("route", "")
        )
        _print(
            f"  {mark} {info['name']}（{key}）：{info.get('label')} {info.get('message') or ''}"
            + (f"｜线路：{route}" if route and route != "未确定" else "")
        )
    _print("")
    _print("自选列表：")
    for symbol_id in settings.watchlist():
        item = catalog.BY_ID.get(symbol_id)
        _print(f"  - {symbol_id}" + (f"（{item['label']}）" if item else "（目录里没有，可能已失效）"))
    return 0


def cmd_quotes(args) -> int:
    from .engine import Engine
    from .settings import Settings

    settings = Settings()
    engine = Engine(settings)
    ids = []
    for raw in args.symbols or []:
        item = catalog.resolve(raw)
        ids.append(item["id"] if item else raw)
    quotes = engine.get_quotes(ids or None, force=True)
    _print(render.quotes_table([q.to_dict() for q in quotes], "行情"))
    return 0


def cmd_settings(args) -> int:
    """单独打开设置窗口（挂件开了点击穿透、没法右键时用这个）。"""
    import tkinter as tk

    from .overlay import LocalClient, open_settings_window
    from .settings import Settings

    settings = Settings()
    client = LocalClient()
    root = tk.Tk()
    root.withdraw()
    try:
        root.wait_window(open_settings_window(root, settings, client))
    finally:
        root.destroy()
    return 0


def cmd_config(args) -> int:
    """看/改设置：python -m market_ticker config [key] [value]"""
    from .settings import Settings

    settings = Settings()
    if not args.key:
        for key, value in settings.all().items():
            _print(f"{key} = {value}")
        return 0
    if args.value is None:
        _print(f"{args.key} = {settings.get(args.key)}")
        return 0

    raw = args.value
    current = settings.get(args.key)
    if args.key == "watchlist":
        entries = json.loads(raw) if raw.lstrip().startswith("[") else raw.split(",")
        symbols = [catalog.resolve(value) for value in entries if value.strip()]
        if any(item is None for item in symbols):
            _print("自选中有无法确定的标的，请先用 catalog 查询代码。")
            return 1
        value = list(dict.fromkeys(item["id"] for item in symbols))
    elif isinstance(current, bool):
        value: Any = str(raw).lower() in ("1", "true", "yes", "on")
    elif isinstance(current, int):
        value = int(raw)
    elif isinstance(current, float):
        value = float(raw)
    elif isinstance(current, (dict, list)):
        value = json.loads(raw)
    else:
        value = raw
    settings.set(args.key, value)
    _print(f"{args.key} = {settings.get(args.key)}")
    return 0


def cmd_catalog(args) -> int:
    items = catalog.search(args.query or "", args.cls, args.limit)
    if not items:
        _print("没有找到匹配的标的。")
        return 0
    for item in items:
        _print(
            f"{item['label']:<16} {item['id']:<24} {catalog.CLASS_LABELS[item['cls']]}"
        )
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="market_ticker", description="桌面行情挂件")
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="command")

    p_daemon = sub.add_parser("daemon", help="启动本地守护进程")
    p_daemon.add_argument("--port", type=int, default=None)
    p_daemon.set_defaults(func=cmd_daemon)

    p_mcp = sub.add_parser("mcp", help="以 MCP stdio 服务运行")
    p_mcp.set_defaults(func=cmd_mcp)

    p_overlay = sub.add_parser("overlay", help="启动桌面悬浮挂件")
    p_overlay.add_argument(
        "action", nargs="?", choices=["show", "hide"], default=None,
        help="只显示/隐藏已经跑着的挂件，不新起进程",
    )
    p_overlay.set_defaults(func=cmd_overlay)

    p_doctor = sub.add_parser("doctor", help="自检各数据源网络可用性")
    p_doctor.set_defaults(func=cmd_doctor)

    p_quotes = sub.add_parser("quotes", help="终端里看行情")
    p_quotes.add_argument("symbols", nargs="*")
    p_quotes.set_defaults(func=cmd_quotes)

    p_settings = sub.add_parser("settings", help="打开设置窗口")
    p_settings.set_defaults(func=cmd_settings)

    p_config = sub.add_parser("config", help="查看或修改设置")
    p_config.add_argument("key", nargs="?", default=None)
    p_config.add_argument("value", nargs="?", default=None)
    p_config.set_defaults(func=cmd_config)

    p_catalog = sub.add_parser("catalog", help="搜索可用标的")
    p_catalog.add_argument("query", nargs="?", default="")
    p_catalog.add_argument("--cls", default=None, choices=list(catalog.CLASS_ORDER))
    p_catalog.add_argument("--limit", type=int, default=40)
    p_catalog.set_defaults(func=cmd_catalog)

    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "func", None):
        parser.print_help()
        return 0
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
