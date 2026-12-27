"""配置存储：自选列表、刷新频率、界面偏好都放在用户目录下的 JSON 里。"""
from __future__ import annotations

import json
import os
import secrets
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

APP_NAME = "market-ticker"

DEFAULTS: Dict[str, Any] = {
    "watchlist": [
        "crypto.eth.usdt",
        "crypto.btc.usdt",
        "index.sh000001",
        "gold.hf.xau",
        "fund.etf.510300",
    ],
    "refresh_seconds": 30,
    "market_type": "perp",          # perp=U 本位合约, spot=现货
    "theme": "dark",                # dark / light
    "opacity": 0.94,
    "up_color": "red",              # red=红涨绿跌, green=绿涨红跌
    "position": {"anchor": "bottom-right", "dx": -28, "dy": -28},
    "overlay_mode": "desktop",      # desktop=贴桌面(不置顶，不挡窗口) / topmost=置顶
    "overlay_visible": True,
    "click_through": False,         # 置顶时是否点击穿透
    "show_mascot": True,
    "show_change": True,
    "timeout_seconds": 6,
    "proxy_mode": "auto",     # auto=自动挑线路 / system=只走系统代理 / direct=只直连 / custom=用 proxy 字段
    "port": 8756,
    "auto_start": False,
    "provider_order": {},
}


def home_dir() -> Path:
    override = os.environ.get("MARKET_TICKER_HOME")
    path = Path(override) if override else Path.home() / ".market-ticker"
    path.mkdir(parents=True, exist_ok=True)
    return path


def settings_path() -> Path:
    return home_dir() / "settings.json"


def token_path() -> Path:
    return home_dir() / "token"


def log_path() -> Path:
    return home_dir() / "daemon.log"


class Settings:
    """带线程锁的设置读写。"""

    def __init__(self, path: Optional[Path] = None):
        self.path = Path(path) if path else settings_path()
        self._lock = threading.RLock()
        self._data: Dict[str, Any] = {}
        self._mtime: Optional[float] = None
        self.load()

    def load(self) -> Dict[str, Any]:
        with self._lock:
            self._data = self._read_file()
            self._mtime = self._file_mtime()
            return dict(self._data)

    def _read_file(self) -> Dict[str, Any]:
        data = dict(DEFAULTS)
        if self.path.exists():
            try:
                stored = json.loads(self.path.read_text(encoding="utf-8"))
                if isinstance(stored, dict):
                    data.update(stored)
            except (json.JSONDecodeError, OSError):
                pass
        return data

    def _file_mtime(self) -> Optional[float]:
        try:
            return self.path.stat().st_mtime
        except OSError:
            return None

    def _maybe_reload(self) -> None:
        """别的进程改了 settings.json 就同步过来（挂件、Agent、守护进程会各改各的）。"""
        mtime = self._file_mtime()
        if mtime is None or mtime == self._mtime:
            return
        with self._lock:
            if mtime != self._mtime:
                self._data = self._read_file()
                self._mtime = mtime

    def save(self) -> None:
        with self._lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".json.tmp")
            tmp.write_text(
                json.dumps(self._data, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            tmp.replace(self.path)
            self._mtime = self._file_mtime()

    def get(self, key: str, default: Any = None) -> Any:
        self._maybe_reload()
        with self._lock:
            return self._data.get(key, DEFAULTS.get(key, default))

    def set(self, key: str, value: Any) -> None:
        self._maybe_reload()
        with self._lock:
            self._data[key] = value
        self.save()

    def update(self, values: Dict[str, Any]) -> Dict[str, Any]:
        self._maybe_reload()
        with self._lock:
            self._data.update(values)
        self.save()
        return self.all()

    def all(self) -> Dict[str, Any]:
        self._maybe_reload()
        with self._lock:
            return dict(self._data)

    # -- 自选列表 ---------------------------------------------------------
    def watchlist(self) -> List[str]:
        self._maybe_reload()
        value = self.get("watchlist") or []
        return [str(x) for x in value]

    def set_watchlist(self, ids: List[str]) -> List[str]:
        seen: List[str] = []
        for item in ids:
            if item not in seen:
                seen.append(item)
        self.set("watchlist", seen)
        return seen

    def add_to_watchlist(self, symbol_id: str) -> List[str]:
        current = self.watchlist()
        if symbol_id not in current:
            current.append(symbol_id)
            self.set_watchlist(current)
        return current

    def remove_from_watchlist(self, symbol_id: str) -> List[str]:
        current = [x for x in self.watchlist() if x != symbol_id]
        self.set_watchlist(current)
        return current


def overlay_state_path() -> Path:
    """挂件进程把自己的 pid 写在这里，自检脚本据此判断它有没有在跑。"""
    return home_dir() / "overlay.json"


def overlay_running() -> bool:
    """检查挂件进程，避免把配置里的可见开关当成运行状态。"""
    try:
        pid = int(json.loads(overlay_state_path().read_text(encoding="utf-8"))["pid"])
        if pid <= 0:
            return False
        if os.name == "nt":
            import ctypes
            from ctypes import wintypes

            kernel = ctypes.WinDLL("kernel32")
            kernel.OpenProcess.restype = wintypes.HANDLE
            handle = kernel.OpenProcess(0x00100000, False, pid)  # SYNCHRONIZE
            if not handle:
                return False
            try:
                return kernel.WaitForSingleObject(wintypes.HANDLE(handle), 0) == 258  # WAIT_TIMEOUT
            finally:
                kernel.CloseHandle(wintypes.HANDLE(handle))
        os.kill(pid, 0)
        return True
    except (OSError, KeyError, TypeError, ValueError, OverflowError):
        return False


def write_overlay_state(pid: int) -> None:
    payload = {"pid": int(pid), "started_at": time.time()}
    try:
        overlay_state_path().write_text(json.dumps(payload), encoding="utf-8")
    except OSError:
        pass


def clear_overlay_state() -> None:
    try:
        overlay_state_path().unlink()
    except OSError:
        pass


def local_token() -> str:
    """本地通信用的随机令牌，防止同机其他进程调用。"""
    path = token_path()
    if path.exists():
        value = path.read_text(encoding="utf-8").strip()
        if value:
            return value
    value = secrets.token_urlsafe(24)
    path.write_text(value, encoding="utf-8")
    try:
        path.chmod(0o600)
    except OSError:
        pass
    return value
