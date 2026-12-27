"""MCP 服务（stdio + JSON-RPC 2.0，零第三方依赖）。

为什么自己实现而不是装官方 mcp 包：
  1. 不需要 pip install，用户机器上只要有 Python 3.8+ 就能跑；
  2. Codex / MiniMax Code / z code / workbuddy / 豆包 用的都是标准 MCP 协议，
     手写一份实现可以避免各家 SDK 版本差异。

暴露的工具：
  ticker_quotes / ticker_watchlist / ticker_add / ticker_remove
  ticker_search / ticker_network / ticker_settings / ticker_overlay
"""
from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from typing import Any, Callable, Dict, List, Optional

from . import __version__, catalog, daemon as daemon_mod, render
from .engine import Engine
from .settings import Settings, local_token, overlay_running
from .util import build_opener

PROTOCOL_DEFAULT = "2024-11-05"


def _text(content: str) -> Dict[str, Any]:
    return {"content": [{"type": "text", "text": content}], "isError": False}


def _error(content: str) -> Dict[str, Any]:
    return {"content": [{"type": "text", "text": content}], "isError": True}


class Backend:
    """优先连本地守护进程，连不上就退化成进程内引擎。"""

    def __init__(self) -> None:
        self.settings = Settings()
        self.token = local_token()
        self._base: Optional[str] = None
        self._local_engine: Optional[Engine] = None

    # -- 守护进程连接 ----------------------------------------------------
    def _runtime(self) -> Dict[str, Any]:
        path = daemon_mod.log_path().parent / "daemon.json"
        if not path.exists():
            return {}
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return {}

    def _request(
        self,
        path: str,
        method: str = "GET",
        body: Optional[Dict[str, Any]] = None,
        timeout: float = 20.0,
    ) -> Optional[Dict[str, Any]]:
        if self._base is None:
            info = self._runtime()
            if not info.get("port"):
                return None
            self._base = f"http://127.0.0.1:{info['port']}"
        url = self._base + path
        data = json.dumps(body or {}, ensure_ascii=False).encode("utf-8") if body else None
        req = urllib.request.Request(
            url,
            data=data,
            method=method,
            headers={
                "Content-Type": "application/json; charset=utf-8",
                "X-MT-Token": self.token,
            },
        )
        try:
            # 本机回环必须直连：走系统代理会被绕到代理服务器上，导致超时
            with build_opener("").open(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except Exception:
            self._base = None
            return None

    def _ensure_daemon(self) -> bool:
        if self._request("/api/health") is not None:
            return True
        if daemon_mod.start_detached():
            return self._request("/api/health") is not None
        return False

    def _engine(self) -> Engine:
        if self._local_engine is None:
            self._local_engine = Engine(self.settings)
        return self._local_engine

    # -- 业务接口 --------------------------------------------------------
    def quotes(self, ids: Optional[List[str]] = None, force: bool = False):
        query = ""
        if ids:
            query = "?ids=" + ",".join(ids) + ("&force=1" if force else "")
        elif force:
            query = "?force=1"
        data = self._request("/api/quotes" + query, timeout=25)
        if data is None and not daemon_mod.is_running():
            # 守护进程没在跑，拉起来再试一次
            if self._ensure_daemon():
                data = self._request("/api/quotes" + query, timeout=25)
        if data is None:
            # 守护进程在跑但这次请求超时/失败，退回进程内引擎再算一遍
            engine = self._engine()
            results = engine.get_quotes(ids, force=force)
            return [q.to_dict() for q in results], engine.network_report()
        return data.get("quotes", []), data.get("network", {})

    def watchlist(self) -> List[str]:
        data = self._request("/api/watchlist")
        if data and "watchlist" in data:
            return data["watchlist"]
        return self.settings.watchlist()

    def add(self, symbol_id: str) -> List[str]:
        data = self._request("/api/watchlist", "POST", {"action": "add", "id": symbol_id})
        if data and "watchlist" in data:
            return data["watchlist"]
        return self.settings.add_to_watchlist(symbol_id)

    def remove(self, symbol_id: str) -> List[str]:
        data = self._request(
            "/api/watchlist", "POST", {"action": "remove", "id": symbol_id}
        )
        if data and "watchlist" in data:
            return data["watchlist"]
        return self.settings.remove_from_watchlist(symbol_id)

    def network(self) -> Dict[str, Any]:
        data = self._request("/api/network")
        if data:
            return data
        return self._engine().network_report()

    def probe(self) -> Dict[str, Any]:
        data = self._request("/api/probe", "POST", {})
        if data:
            return data
        return self._engine().probe(force=True)

    def get_settings(self) -> Dict[str, Any]:
        data = self._request("/api/settings")
        if data:
            return data
        return self.settings.all()

    def update_settings(self, updates: Dict[str, Any]) -> Dict[str, Any]:
        data = self._request("/api/settings", "POST", {"settings": updates})
        if data and "error" not in data:
            return data
        return self.settings.update(updates)

    def overlay(self, action: str) -> Dict[str, Any]:
        current = self._request("/api/state") or self.settings.all()
        visible = bool(current.get("overlay_visible", True))
        if action == "status":
            return {"overlay_visible": visible, "running": overlay_running()}
        if action == "toggle":
            visible = not visible
        elif action == "show":
            visible = True
        elif action == "hide":
            visible = False
        elif action == "settings":
            data = self._request("/api/overlay", "POST", {"settings_window": True})
            return {"detail": (data or {}).get("settings_window") or
                    {"error": "后台服务未响应，请先启动服务。"}}
        data = self._request("/api/overlay", "POST", {"visible": visible})
        if data is None:
            self.settings.set("overlay_visible", visible)
        return {"overlay_visible": visible, "running": overlay_running()}


# ---------------------------------------------------------------------------
# 工具实现
# ---------------------------------------------------------------------------
def _resolve_symbol(backend: Backend, raw: str) -> Optional[Dict[str, Any]]:
    raw = (raw or "").strip()
    if not raw:
        return None
    item = catalog.resolve(raw)
    if item:
        return item
    matches = catalog.search(raw, limit=5)
    return matches[0] if len(matches) == 1 else None


def tool_ticker_quotes(backend: Backend, args: Dict[str, Any]) -> Dict[str, Any]:
    ids = args.get("ids")
    if isinstance(ids, str):
        ids = [x.strip() for x in ids.split(",") if x.strip()]
    if ids:
        resolved = []
        for raw in ids:
            item = _resolve_symbol(backend, raw)
            if not item:
                return _error(f"无法确定标的「{raw}」，请用 ticker_search 查询后指定完整代码。")
            resolved.append(item["id"])
        ids = list(dict.fromkeys(resolved))
    force = bool(args.get("refresh"))
    quotes, network = backend.quotes(ids, force=force)
    if not quotes:
        return _text("当前没有可展示的行情。请先调用 ticker_add 添加自选标的。")
    body = render.quotes_table(quotes, "当前行情")
    unsupported = [q for q in quotes if q.get("status") == "unsupported"]
    if unsupported:
        body += "\n\n注意：以下标的当前网络不支持：\n" + "\n".join(
            f"  - {q.get('label')}（{q.get('message')}）" for q in unsupported
        )
    return _text(body)


def tool_ticker_watchlist(backend: Backend, args: Dict[str, Any]) -> Dict[str, Any]:
    ids = backend.watchlist()
    if not ids:
        return _text("自选列表是空的。用 ticker_add 添加标的，例如 ticker_add(\"ETH/USDT\")。")
    quotes, _ = backend.quotes(ids)
    return _text(render.quotes_table(quotes, "自选行情"))


def tool_ticker_add(backend: Backend, args: Dict[str, Any]) -> Dict[str, Any]:
    raw = args.get("symbol") or args.get("id") or ""
    item = _resolve_symbol(backend, raw)
    if not item:
        found = catalog.search(raw, limit=6)
        hint = (
            "、".join(f"{f['label']}({f['id']})" for f in found)
            if found
            else "没有找到"
        )
        return _error(f"没能确定要添加哪个标的「{raw}」。候选：{hint}")
    backend.add(item["id"])
    quotes, _ = backend.quotes([item["id"]])
    body = f"已添加：{item['label']}（{item['id']}）\n"
    if quotes:
        body += render.quotes_table(quotes, "最新行情")
    return _text(body)


def tool_ticker_remove(backend: Backend, args: Dict[str, Any]) -> Dict[str, Any]:
    raw = args.get("symbol") or args.get("id") or ""
    item = _resolve_symbol(backend, raw)
    target = item["id"] if item else raw
    if target not in backend.watchlist():
        return _error(f"自选里找不到「{raw}」，请先用 ticker_watchlist 核对。")
    ids = backend.remove(target)
    return _text(f"已移除 {raw}。当前自选 {len(ids)} 个标的。")


def tool_ticker_search(backend: Backend, args: Dict[str, Any]) -> Dict[str, Any]:
    query = args.get("query") or ""
    cls = args.get("class") or args.get("cls")
    items = catalog.search(query, cls, int(args.get("limit") or 20))
    if not items:
        return _text(f"没有找到与「{query}」匹配的标的。")
    lines = [f"找到 {len(items)} 个标的："]
    for item in items:
        lines.append(
            f"  - {item['label']}（{item['id']}）｜{catalog.CLASS_LABELS[item['cls']]}"
        )
    return _text("\n".join(lines))


def tool_ticker_network(backend: Backend, args: Dict[str, Any]) -> Dict[str, Any]:
    report = backend.probe() if args.get("probe") else backend.network()
    body = render.class_support_summary(report)
    body += "\n\n各数据源状态：\n"
    for key, info in (report.get("providers") or {}).items():
        mark = "✅" if info["status"] == "ok" else "⛔" if info["status"] == "blocked" else "⚠"
        body += f"  {mark} {info['name']}（{key}）：{info.get('label', info['status'])}"
        if info.get("message"):
            body += f" — {info['message']}"
        body += "\n"
    return _text(body)


def tool_ticker_settings(backend: Backend, args: Dict[str, Any]) -> Dict[str, Any]:
    def display(key: str, value: Any) -> str:
        # 自定义地址可能包含认证信息，读写设置时都不回显。
        if key == "proxy":
            return "已配置" if value else "未配置"
        return str(value)

    updates: Dict[str, Any] = {}
    mapping = {
        "refresh_seconds": int,
        "market_type": str,
        "theme": str,
        "opacity": float,
        "up_color": str,
        "proxy": str,
        "proxy_mode": str,
        "show_mascot": bool,
        "show_change": bool,
        "overlay_mode": str,
        "click_through": bool,
        "timeout_seconds": int,
    }
    for key, caster in mapping.items():
        if key in args and args[key] is not None:
            value = args[key]
            if caster is bool and isinstance(value, str):
                value = value.lower() in ("1", "true", "yes", "on")
            try:
                updates[key] = caster(value)
            except (TypeError, ValueError):
                return _error(f"设置项 {key} 的值不合法：{args[key]}")
    if not updates:
        current = backend.get_settings()
        keys = [
            "watchlist",
            "refresh_seconds",
            "market_type",
            "theme",
            "opacity",
            "up_color",
            "show_mascot",
            "show_change",
            "overlay_visible",
            "overlay_mode",
            "click_through",
            "proxy_mode",
            "proxy",
        ]
        lines = ["当前设置："]
        for key in keys:
            lines.append(f"  {key} = {display(key, current.get(key))}")
        return _text("\n".join(lines))
    updated = backend.update_settings(updates)
    changed = ", ".join(f"{k}={display(k, v)}" for k, v in updates.items())
    return _text(f"已更新设置：{changed}\n（当前自选 {len(updated.get('watchlist', []))} 个标的）")


def tool_ticker_overlay(backend: Backend, args: Dict[str, Any]) -> Dict[str, Any]:
    action = (args.get("action") or "status").lower()
    result = backend.overlay(action)
    if action == "settings":
        detail = result.get("detail") or {}
        if detail.get("opened"):
            return _text("已经打开行情挂件的设置窗口，可以选自选标的、改位置和显示方式。")
        return _error(f"没能打开设置窗口：{detail.get('error') or '未知原因'}")
    visible = result.get("overlay_visible")
    if not result.get("running"):
        switch = "开" if visible else "关"
        return _text(f"挂件进程没有运行，显示开关为{switch}。请进入安装目录的 app 文件夹，"
                     "运行 python -m market_ticker overlay。")
    state = "已显示" if visible else "已隐藏"
    hint = {
        "show": "桌面挂件已显示。",
        "hide": "桌面挂件已隐藏。",
        "toggle": f"桌面挂件{state}。",
        "status": f"桌面挂件当前{state}。",
    }.get(action, f"桌面挂件{state}。")
    return _text(hint)


TOOLS: List[Dict[str, Any]] = [
    {
        "name": "ticker_quotes",
        "description": "获取行情：默认返回当前自选列表的价格与涨跌幅，可指定 ids。需要支持 ETH/USDT、BTC、A 股、黄金、基金。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "ids": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "可选，标的 id 或代码，例如 [\"crypto.eth.usdt\", \"index.sh000001\"]",
                },
                "refresh": {
                    "type": "boolean",
                    "description": "强制刷新，绕过缓存",
                },
            },
        },
        "handler": tool_ticker_quotes,
    },
    {
        "name": "ticker_watchlist",
        "description": "查看当前自选列表及其最新行情。",
        "inputSchema": {"type": "object", "properties": {}},
        "handler": tool_ticker_watchlist,
    },
    {
        "name": "ticker_add",
        "description": "添加自选标的。支持口语化输入，例如 ETH、ETH/USDT、以太坊、600519、茅台、上证指数、黄金、沪深300。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "symbol": {"type": "string", "description": "标的名称或代码"},
            },
            "required": ["symbol"],
        },
        "handler": tool_ticker_add,
    },
    {
        "name": "ticker_remove",
        "description": "移除自选标的。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "symbol": {"type": "string", "description": "标的名称或代码"},
            },
            "required": ["symbol"],
        },
        "handler": tool_ticker_remove,
    },
    {
        "name": "ticker_search",
        "description": "搜索可添加的标的（加密货币 / A 股 / 黄金 / 基金）。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "关键词"},
                "class": {
                    "type": "string",
                    "enum": list(catalog.CLASS_ORDER),
                    "description": "可选，按类别过滤",
                },
                "limit": {"type": "integer"},
            },
            "required": ["query"],
        },
        "handler": tool_ticker_search,
    },
    {
        "name": "ticker_network",
        "description": "检查各数据源的网络可用性，明确回答「当前网络支不支持看加密货币/A 股/黄金/基金」。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "probe": {
                    "type": "boolean",
                    "description": "true 时立刻重新探测（会发几个网络请求）",
                }
            },
        },
        "handler": tool_ticker_network,
    },
    {
        "name": "ticker_settings",
        "description": "读取或修改设置：刷新间隔、合约/现货、主题、透明度、涨跌配色、代理。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "refresh_seconds": {"type": "integer", "description": "刷新间隔秒数，5-3600"},
                "market_type": {
                    "type": "string",
                    "enum": ["perp", "spot"],
                    "description": "加密货币用 U 本位合约还是现货",
                },
                "theme": {"type": "string", "enum": ["dark", "light"]},
                "opacity": {"type": "number", "description": "挂件透明度 0.3-1"},
                "up_color": {
                    "type": "string",
                    "enum": ["red", "green"],
                    "description": "red=红涨绿跌，green=绿涨红跌",
                },
                "proxy": {"type": "string", "description": "代理地址，如 http://127.0.0.1:7890"},
                "proxy_mode": {
                    "type": "string",
                    "enum": ["auto", "system", "direct", "custom"],
                    "description": "auto=自动挑线路（默认）；system=只走系统代理；direct=只直连；custom=用 proxy 字段",
                },
                "show_mascot": {"type": "boolean"},
                "show_change": {"type": "boolean"},
                "overlay_mode": {
                    "type": "string",
                    "enum": ["desktop", "topmost"],
                    "description": "desktop=贴桌面不挡窗口（默认）；topmost=置顶",
                },
                "click_through": {"type": "boolean", "description": "置顶时点击穿透"},
                "timeout_seconds": {"type": "integer"},
            },
        },
        "handler": tool_ticker_settings,
    },
    {
        "name": "ticker_overlay",
        "description": "控制桌面悬浮挂件：显示 / 隐藏 / 切换 / 查询状态 / 打开设置窗口。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "action": {
                    "type": "string",
                    "enum": ["show", "hide", "toggle", "status", "settings"],
                }
            },
        },
        "handler": tool_ticker_overlay,
    },
]


class MCPServer:
    def __init__(self) -> None:
        self.backend = Backend()
        self._tools = {t["name"]: t for t in TOOLS}

    def handle(self, message: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        method = message.get("method")
        msg_id = message.get("id")
        params = message.get("params") or {}

        if method == "initialize":
            version = params.get("protocolVersion") or PROTOCOL_DEFAULT
            return {
                "jsonrpc": "2.0",
                "id": msg_id,
                "result": {
                    "protocolVersion": version,
                    "capabilities": {"tools": {"listChanged": False}},
                    "serverInfo": {"name": "market-ticker", "version": __version__},
                    "instructions": (
                        "桌面行情挂件服务。可以查询 ETH/USDT、BTC、A 股、黄金、基金行情，"
                        "管理自选列表，并在网络不支持某类资产时给出明确说明。"
                    ),
                },
            }
        if method in ("notifications/initialized", "initialized"):
            return None
        if method == "ping":
            return {"jsonrpc": "2.0", "id": msg_id, "result": {}}
        if method == "tools/list":
            return {
                "jsonrpc": "2.0",
                "id": msg_id,
                "result": {
                    "tools": [
                        {
                            "name": t["name"],
                            "description": t["description"],
                            "inputSchema": t["inputSchema"],
                        }
                        for t in TOOLS
                    ]
                },
            }
        if method == "resources/list":
            return {"jsonrpc": "2.0", "id": msg_id, "result": {"resources": []}}
        if method == "prompts/list":
            return {"jsonrpc": "2.0", "id": msg_id, "result": {"prompts": []}}
        if method == "tools/call":
            name = params.get("name")
            tool = self._tools.get(name)
            if not tool:
                return {
                    "jsonrpc": "2.0",
                    "id": msg_id,
                    "error": {"code": -32602, "message": f"未知工具 {name}"},
                }
            args = params.get("arguments") or {}
            try:
                result = tool["handler"](self.backend, args)
            except Exception as exc:  # noqa: BLE001
                result = _error(f"工具 {name} 执行失败：{type(exc).__name__}: {exc}")
            return {"jsonrpc": "2.0", "id": msg_id, "result": result}
        if msg_id is None:
            return None
        return {
            "jsonrpc": "2.0",
            "id": msg_id,
            "error": {"code": -32601, "message": f"不支持的方法 {method}"},
        }

    def run(self) -> None:
        stdin = sys.stdin
        stdout = sys.stdout
        for line in stdin:
            line = line.strip()
            if not line:
                continue
            try:
                message = json.loads(line)
            except json.JSONDecodeError:
                continue
            if not isinstance(message, dict):
                continue
            response = self.handle(message)
            if response is None:
                continue
            stdout.write(json.dumps(response, ensure_ascii=False) + "\n")
            stdout.flush()


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stdin.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001 - 老版本 Python 没有 reconfigure
        pass
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")
    MCPServer().run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
