"""本地守护进程：行情引擎 + 一个只监听 127.0.0.1 的 HTTP 接口。

所有 Agent（Codex / MiniMax Code / z code / workbuddy / 豆包）都通过
MCP 协议调用它；桌面悬浮窗也通过 HTTP 取数。
一个进程一份数据，不会出现几个 Agent 各拉一遍接口的情况。
"""
from __future__ import annotations

import json
import os
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict, Optional
from urllib.parse import parse_qs, urlparse

from . import __version__, catalog
from .engine import Engine
from .settings import Settings, local_token, log_path
from .util import build_opener

TOKEN_HEADER = "X-MT-Token"


class Daemon:
    def __init__(self, settings: Optional[Settings] = None):
        self.settings = settings or Settings()
        self.engine = Engine(self.settings)
        self.token = local_token()
        self.started_at = time.time()
        self.httpd: Optional[ThreadingHTTPServer] = None
        self.port = int(self.settings.get("port", 8756))
        self._stop = threading.Event()

    # -- 后台探测 -------------------------------------------------------
    def _probe_loop(self) -> None:
        """定期重新探测数据源，保证「支不支持」的判断始终是最新的。"""
        while not self._stop.is_set():
            try:
                self.engine.probe(force=True)
            except Exception:  # noqa: BLE001
                pass
            self._stop.wait(300)

    def start_background(self) -> None:
        thread = threading.Thread(target=self._probe_loop, name="mt-probe", daemon=True)
        thread.start()

    # -- 路由 ------------------------------------------------------------
    def handle(self, method: str, path: str, query: Dict[str, list], body: Dict[str, Any]):
        if path == "/api/health":
            return {
                "ok": True,
                "name": "market-ticker",
                "version": __version__,
                "pid": os.getpid(),
                "port": self.port,
                "uptime": round(time.time() - self.started_at, 1),
                "watchlist": self.settings.watchlist(),
            }

        if path == "/api/quotes":
            ids = query.get("ids", [""])[0]
            id_list = [x for x in ids.split(",") if x] or None
            force = query.get("force", ["0"])[0] in ("1", "true", "yes")
            quotes = self.engine.get_quotes(id_list, force=force)
            return {
                "quotes": [q.to_dict() for q in quotes],
                "network": self.engine.network_report(),
                "updated_at": time.time(),
            }

        if path == "/api/watchlist" and method == "GET":
            ids = self.settings.watchlist()
            return {
                "watchlist": ids,
                "symbols": [catalog.BY_ID[i] for i in ids if i in catalog.BY_ID],
            }

        if path == "/api/watchlist" and method == "POST":
            action = body.get("action", "add")
            ids = body.get("ids") or ([body["id"]] if body.get("id") else [])
            ids = [str(x) for x in ids]
            if action == "add":
                for one in ids:
                    self.settings.add_to_watchlist(one)
            elif action == "remove":
                for one in ids:
                    self.settings.remove_from_watchlist(one)
            else:
                self.settings.set_watchlist(ids)
            return {"watchlist": self.settings.watchlist()}

        if path == "/api/settings" and method == "GET":
            return self.settings.all()

        if path == "/api/settings" and method == "POST":
            updates = body.get("settings") or {}
            if not isinstance(updates, dict):
                return {"error": "settings 需要是对象"}
            allowed = {
                "watchlist",
                "refresh_seconds",
                "market_type",
                "theme",
                "opacity",
                "up_color",
                "position",
                "overlay_mode",
                "click_through",
                "show_mascot",
                "show_change",
                "timeout_seconds",
                "proxy",
                "proxy_mode",
                "provider_order",
                "overlay_visible",
            }
            clean = {k: v for k, v in updates.items() if k in allowed}
            return self.settings.update(clean)

        if path == "/api/network" and method == "GET":
            return self.engine.network_report()

        if path == "/api/probe" and method == "POST":
            return self.engine.probe(force=True)

        if path == "/api/catalog" and method == "GET":
            q = query.get("q", [""])[0]
            cls = query.get("cls", [None])[0]
            limit = int(query.get("limit", ["30"])[0])
            return {"items": catalog.search(q, cls, limit)}

        if path == "/api/state" and method == "GET":
            return {
                "overlay_visible": bool(self.settings.get("overlay_visible", True)),
                "pid": os.getpid(),
                "port": self.port,
                "version": __version__,
            }

        if path == "/api/overlay" and method == "POST":
            if body.get("settings_window"):
                return {"settings_window": self._open_settings_window()}
            visible = bool(body.get("visible", True))
            self.settings.set("overlay_visible", visible)
            return {"overlay_visible": visible}

        return {"error": f"未知接口 {method} {path}"}

    def _open_settings_window(self) -> Dict[str, Any]:
        """拉起一个独立的设置窗口进程（挂件开了点击穿透时也能开）。"""
        import subprocess
        import sys

        app_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        env = dict(os.environ)
        env.setdefault("MARKET_TICKER_HOME", str(log_path().parent))
        env.setdefault("PYTHONIOENCODING", "utf-8")
        env["PYTHONPATH"] = app_dir + os.pathsep + env.get("PYTHONPATH", "")
        kwargs: Dict[str, Any] = {}
        if os.name == "nt":
            kwargs["creationflags"] = (
                getattr(subprocess, "DETACHED_PROCESS", 0)
                | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
            )
        else:
            kwargs["start_new_session"] = True
        try:
            subprocess.Popen(
                [sys.executable, "-m", "market_ticker", "settings"],
                cwd=app_dir, env=env,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                **kwargs,
            )
        except Exception as exc:  # noqa: BLE001
            return {"opened": False, "error": str(exc)}
        return {"opened": True}

    # -- 启动 ------------------------------------------------------------
    def serve(self, port: Optional[int] = None) -> int:
        port = int(port or self.port)
        httpd = None
        for candidate in range(port, port + 20):
            try:
                httpd = ThreadingHTTPServer(("127.0.0.1", candidate), _make_handler(self))
                self.port = candidate
                break
            except OSError:
                continue
        if httpd is None:
            raise RuntimeError(f"端口 {port}-{port + 19} 都被占用，无法启动")
        self.httpd = httpd
        httpd.daemon_threads = True
        self._write_runtime_file()
        self.start_background()
        try:
            httpd.serve_forever(poll_interval=0.5)
        finally:
            self._stop.set()
            self._write_runtime_file(alive=False)
        return self.port

    def _write_runtime_file(self, alive: bool = True) -> None:
        path = log_path().parent / "daemon.json"
        data = {
            "pid": os.getpid(),
            "port": self.port,
            "alive": alive,
            "started_at": self.started_at,
            "version": __version__,
        }
        try:
            path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        except OSError:
            pass


def _make_handler(daemon: Daemon):
    class Handler(BaseHTTPRequestHandler):
        server_version = f"market-ticker/{__version__}"

        def log_message(self, fmt, *args):  # 静音默认日志
            pass

        def _authorized(self) -> bool:
            if self.path.startswith("/api/health"):
                return True
            return self.headers.get(TOKEN_HEADER, "") == daemon.token

        def _send(self, payload: Dict[str, Any], code: int = 200) -> None:
            raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(raw)

        def _read_body(self) -> Dict[str, Any]:
            length = int(self.headers.get("Content-Length") or 0)
            if not length:
                return {}
            try:
                return json.loads(self.rfile.read(length).decode("utf-8"))
            except (json.JSONDecodeError, UnicodeDecodeError):
                return {}

        def do_GET(self):  # noqa: N802
            self._dispatch("GET")

        def do_POST(self):  # noqa: N802
            self._dispatch("POST")

        def _dispatch(self, method: str) -> None:
            parsed = urlparse(self.path)
            if not self._authorized():
                self._send({"error": "未授权：缺少或错误的本地令牌"}, 403)
                return
            try:
                body = self._read_body() if method == "POST" else {}
                result = daemon.handle(method, parsed.path, parse_qs(parsed.query), body)
                code = 200 if "error" not in result else 404
                self._send(result, code)
            except Exception as exc:  # noqa: BLE001
                self._send({"error": f"{type(exc).__name__}: {exc}"}, 500)

    return Handler


def is_running(port: Optional[int] = None) -> bool:
    """检查本地守护进程是否已经在跑。"""
    path = log_path().parent / "daemon.json"
    if not path.exists():
        return False
    try:
        info = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return False
    if not info.get("alive"):
        return False
    # Windows 上不能用 os.kill(pid, 0) 做存活探测。核对本机服务自己的健康响应。
    try:
        target = int(port or info.get("port") or 8756)
        with build_opener("").open(f"http://127.0.0.1:{target}/api/health", timeout=1.5) as resp:
            health = json.load(resp)
        return (health.get("name") == "market-ticker" and health.get("ok") is True
                and health.get("pid") == info.get("pid"))
    except (OSError, ValueError, TypeError, AttributeError):
        return False


def start_detached(port: Optional[int] = None) -> bool:
    """后台拉起守护进程（供 MCP 服务自动调用）。"""
    if is_running(port):
        return True
    args = [sys.executable, "-m", "market_ticker", "daemon"]
    if port:
        args += ["--port", str(port)]
    kwargs: Dict[str, Any] = {}
    if os.name == "nt":
        kwargs["creationflags"] = (
            getattr(__import__("subprocess"), "DETACHED_PROCESS", 0)
            | getattr(__import__("subprocess"), "CREATE_NEW_PROCESS_GROUP", 0)
        )
    else:
        kwargs["start_new_session"] = True
    try:
        with open(log_path(), "a", encoding="utf-8") as log:
            subprocess_start(args, log, **kwargs)
    except Exception:
        return False
    for _ in range(40):
        if is_running(port):
            return True
        time.sleep(0.25)
    return False


def subprocess_start(args, log, **kwargs):
    import subprocess

    return subprocess.Popen(
        args,
        stdout=log,
        stderr=log,
        stdin=subprocess.DEVNULL,
        cwd=os.getcwd(),
        **kwargs,
    )


def main(argv: Optional[list] = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    port = None
    if "--port" in argv:
        idx = argv.index("--port")
        try:
            port = int(argv[idx + 1])
        except (IndexError, ValueError):
            port = None
    daemon = Daemon()
    print(f"market-ticker 守护进程启动，端口 {port or daemon.port}", flush=True)
    daemon.serve(port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
