"""两种安装入口共用的程序复制、MCP 配置和进程启动逻辑。"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from zipfile import ZipFile

SKILL = Path(__file__).resolve().parents[1]
ASSETS = SKILL / "assets"
HOME = Path(os.environ.get("MARKET_TICKER_HOME") or Path.home() / ".market-ticker").resolve()
APP = HOME / "app"
ADAPTERS = HOME / "adapters"
AGENTS = ("minimax-code", "z-code", "doubao", "workbuddy", "codex-cli")


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def install_app():
    """源码和压缩包使用同一个目标层级。读完包再写入，不预先清空现有安装。"""
    archive = ASSETS / "market-ticker.zip"
    source = ASSETS / "market-ticker" / "market_ticker"
    if archive.is_file():
        with ZipFile(archive) as package:
            files = {Path(name).name: package.read(name) for name in package.namelist()
                     if Path(name).parent == Path("market_ticker") and name.endswith(".py")}
    else:
        files = {path.name: path.read_bytes() for path in source.glob("*.py")}
    if not {"__main__.py", "__init__.py", "daemon.py", "mcp_server.py", "overlay.py"} <= files.keys():
        raise SystemExit("缺少程序文件，请重新下载并完整解压 market-ticker.zip。")
    dest = APP / "market_ticker"
    dest.mkdir(parents=True, exist_ok=True)
    for name, data in files.items():
        (dest / name).write_bytes(data)
    print(f"[OK] 程序已安装到 {APP}")


def install_adapters():
    config = json.loads((ASSETS / "mcp.json").read_text(encoding="utf-8"))
    server = config["mcpServers"]["market-ticker"]
    server.update(command=sys.executable, cwd=str(APP))
    server["env"].update(PYTHONPATH=str(APP), MARKET_TICKER_HOME=str(HOME))
    adapter = {"mcpServers": {"market-ticker": {
        key: server[key] for key in ("command", "args", "cwd", "env")
    }}}
    adapter["mcpServers"]["market-ticker"]["type"] = "stdio"
    write_json(ADAPTERS / "mcp.json", adapter)
    for name in AGENTS:
        write_json(ADAPTERS / name / "mcp.json", adapter)
    print(f"[OK] MCP 配置片段 {ADAPTERS / 'mcp.json'}")
    return config


def install_codex(config):
    """保留旧安装的本地市场路径，交由 Codex 自己管理配置、版本和缓存。"""
    codex_home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex").resolve()
    market = codex_home / "plugins" / "local-marketplace"
    manifest = Path(".agents/plugins/marketplace.json")
    template = json.loads((ASSETS / "marketplace.json").read_text(encoding="utf-8"))
    if (market / manifest).exists():
        current = json.loads((market / manifest).read_text(encoding="utf-8-sig"))
        if current.get("name") != template["name"]:
            # 通用目录已经被其他市场占用。
            market = HOME / "market-ticker-local"
    if (market / manifest).exists():
        current = json.loads((market / manifest).read_text(encoding="utf-8-sig"))
        if current.get("name") != template["name"]:
            raise SystemExit(f"已有其他插件市场，未覆盖 {market}")
        entries = [p for p in current["plugins"] if p.get("name") != "market-ticker"]
        current["plugins"] = entries + template["plugins"]
        template = current
    plugin = market / "plugins" / "market-ticker"
    for folder in (".codex-plugin", "assets", "skills/market-ticker"):
        (plugin / folder).mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ASSETS / "plugin.json", plugin / ".codex-plugin/plugin.json")
    for icon in ("icon.svg", "icon-dark.svg"):
        shutil.copyfile(ASSETS / icon, plugin / "assets" / icon)
    skill = plugin / "skills/market-ticker"
    shutil.copyfile(SKILL / "SKILL.md", skill / "SKILL.md")
    shutil.copytree(SKILL / "references", skill / "references", dirs_exist_ok=True)
    (skill / "scripts").mkdir(exist_ok=True)
    shutil.copyfile(SKILL / "scripts/selfcheck.py", skill / "scripts/selfcheck.py")
    write_json(plugin / ".mcp.json", config)
    write_json(market / manifest, template)
    cli = shutil.which("codex")
    if cli:
        for args in (["marketplace", "add", str(market)], ["add", "market-ticker@market-ticker-local"]):
            if subprocess.run([cli, "plugin", *args]).returncode:
                break
        else:
            print("[OK] 已注册插件。重启 Codex 后输入 @行情挂件。")
            return
    print("[提示] 未自动注册 Codex 插件。可以使用 MCP 配置，或在支持 plugin 的 Codex CLI 中执行")
    print(f'codex plugin marketplace add "{market}"')
    print("codex plugin add market-ticker@market-ticker-local")


def launch():
    sys.path.insert(0, str(APP))
    os.environ.update(MARKET_TICKER_HOME=str(HOME), PYTHONPATH=str(APP))
    from market_ticker import daemon
    from market_ticker.settings import Settings, overlay_running

    if not daemon.start_detached():
        raise SystemExit(f"后台服务启动失败，请检查 {HOME / 'daemon.log'}")
    print("[OK] 后台服务正在运行")
    if not overlay_running():
        kwargs = ({"creationflags": subprocess.CREATE_NO_WINDOW} if os.name == "nt"
                  else {"start_new_session": True})
        with (HOME / "overlay.log").open("a", encoding="utf-8") as log:
            process = subprocess.Popen([sys.executable, "-m", "market_ticker", "overlay"],
                                       cwd=APP, stdin=subprocess.DEVNULL, stdout=log, stderr=log,
                                       **kwargs)
        for _ in range(50):
            if process.poll() is not None or overlay_running():
                break
            time.sleep(0.1)
        if process.poll() is not None or not overlay_running():
            raise SystemExit(f"挂件未正常启动，请检查 {HOME / 'overlay.log'}")
    print("[OK] 挂件正在运行" if Settings().get("overlay_visible") else
          "[OK] 挂件正在运行，目前已隐藏。可让助手显示行情挂件。")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--no-launch", action="store_true")
    parser.add_argument("--codex", action="store_true")
    args = parser.parse_args()
    if sys.version_info < (3, 8):
        raise SystemExit("请安装 Python 3.8 或更高版本。")
    print(f"[OK] Python {sys.executable}")
    if args.check or not args.no_launch:
        try:
            import tkinter
            from PIL import ImageDraw, ImageTk
        except ImportError as exc:
            raise SystemExit(f"挂件需要 Tk 和 Pillow，请检查当前 Python 的依赖。{exc}")
        if not hasattr(ImageDraw.ImageDraw, "textlength"):
            raise SystemExit("请更新 Pillow。")
        print("[OK] Tk 和 Pillow 可导入")
    if args.check:
        print("[OK] 已安装" if (APP / "market_ticker/__main__.py").is_file() else "尚未安装")
        return
    install_app()
    config = install_adapters()
    if args.codex:
        install_codex(config)
    if not args.no_launch:
        launch()


if __name__ == "__main__":
    main()
