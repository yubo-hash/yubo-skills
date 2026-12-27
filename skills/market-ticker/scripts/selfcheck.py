"""离线自检：检查依赖、安装状态和当前配置。

不联网（只连本机 127.0.0.1 的后台服务），也不改任何东西。

运行：
    python scripts/selfcheck.py
"""
from __future__ import annotations

import json
import os
import sys
import urllib.request
from pathlib import Path


def home() -> Path:
    override = os.environ.get("MARKET_TICKER_HOME")
    return Path(override) if override else Path.home() / ".market-ticker"


def ok(msg: str) -> None:
    print(f"  [OK] {msg}")


def bad(msg: str) -> None:
    print(f"  [缺] {msg}")


def info(msg: str) -> None:
    print(f"       {msg}")


def alive(pid: int) -> bool:
    if os.name == "nt":
        import ctypes

        handle = ctypes.windll.kernel32.OpenProcess(0x1000, False, int(pid))
        if not handle:
            return False
        ctypes.windll.kernel32.CloseHandle(handle)
        return True
    try:
        os.kill(int(pid), 0)
    except OSError:
        return False
    return True


def check_python() -> None:
    version = sys.version_info
    text = f"Python {version.major}.{version.minor}.{version.micro}"
    if version[:2] >= (3, 8):
        ok(text)
    else:
        bad(text + "（需要 3.8 及以上）")


def check_pillow() -> None:
    try:
        import PIL
    except Exception:
        bad("缺 Pillow，执行：python -m pip install pillow")
        return
    ok(f"Pillow {PIL.__version__}")


def check_app(root: Path) -> None:
    marker = root / "app" / "market_ticker" / "__main__.py"
    if marker.is_file():
        ok(f"程序已安装：{root / 'app'}")
    else:
        bad("程序还没装好，跑一次 scripts/install.ps1（macOS/Linux 用 install.sh）")


def check_daemon(root: Path) -> None:
    runtime = root / "daemon.json"
    try:
        state = json.loads(runtime.read_text(encoding="utf-8"))
        if not state.get("alive"):
            raise ValueError("服务未启动")
        port = int(state["port"])
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(f"http://127.0.0.1:{port}/api/health", timeout=3) as resp:
            data = json.load(resp)
        if not (data.get("ok") and data.get("name") == "market-ticker" and data.get("pid") == state["pid"]):
            raise ValueError("不是当前安装启动的服务")
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        bad("当前安装的后台服务未响应。请在安装目录的 app 下运行 python -m market_ticker daemon")
        return
    ok(f"后台服务在跑（pid {data.get('pid')}，端口 {port}）")


def check_overlay(root: Path) -> None:
    path = root / "overlay.json"
    if not path.is_file():
        bad("挂件进程没跑，执行：python -m market_ticker overlay")
        return
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        bad("挂件状态文件读不了，重启挂件进程即可")
        return
    pid = data.get("pid")
    if pid and alive(pid):
        ok(f"桌面挂件在跑（pid {pid}）")
    else:
        bad("挂件进程已经退出，执行：python -m market_ticker overlay")


def show_config(root: Path) -> None:
    path = root / "settings.json"
    if not path.is_file():
        info("还没有 settings.json")
        return
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        info("settings.json 读不了")
        return
    watch = data.get("watchlist") or []
    info(f"自选 {len(watch)} 项：{'、'.join(watch) if watch else '（空）'}")
    anchor = (data.get("position") or {}).get("anchor", "bottom-right")
    info(f"显示方式：{data.get('overlay_mode', 'desktop')}，位置：{anchor}")
    info(f"挂件可见：{data.get('overlay_visible', True)}")


def main() -> int:
    root = home()
    print("桌面行情挂件 · 自检")
    print(f"配置目录：{root}")
    print()
    print("依赖")
    check_python()
    check_pillow()
    print()
    print("安装状态")
    check_app(root)
    check_daemon(root)
    check_overlay(root)
    print()
    print("当前配置")
    show_config(root)
    print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
