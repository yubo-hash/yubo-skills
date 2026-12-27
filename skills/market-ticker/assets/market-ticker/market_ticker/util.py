"""底层网络工具：统一的 HTTP 抓取与网络故障分类。

设计原则：所有数据源失败时必须能区分「网络不支持」和「数据本身有问题」，
这样上层才能对用户说清楚「这台机器当前网络拿不到加密货币行情」。
"""
from __future__ import annotations

import http.client
import json
import re
import socket
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Dict, List, Optional

DEFAULT_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)


class NetKind:
    """网络/数据故障分类。"""

    OK = "ok"
    UNREACHABLE = "unreachable"      # 网络层面到不了
    BLOCKED = "blocked"              # 能连上但被拒绝（地区限制/证书劫持）
    RATE_LIMITED = "rate_limited"    # 被限流
    NOT_FOUND = "not_found"          # 标的或路径不存在
    BAD_DATA = "bad_data"            # 拿到了但解析不出来


#: 这些错误是确定性的（连接被拒、DNS 不通），重试同一个线路没意义
DEFINITIVE_MESSAGES = ("连接被拒绝", "域名解析失败", "接口返回 HTTP 403", "接口返回 HTTP 429")

#: 这些故障都归类为「当前网络不支持该类资产」
NETWORK_KINDS = frozenset(
    {NetKind.UNREACHABLE, NetKind.BLOCKED, NetKind.RATE_LIMITED}
)

#: 给用户看的中文说明
KIND_LABEL = {
    NetKind.OK: "可用",
    NetKind.UNREACHABLE: "网络不可达",
    NetKind.BLOCKED: "被拒绝访问",
    NetKind.RATE_LIMITED: "被限流",
    NetKind.NOT_FOUND: "标的不存在",
    NetKind.BAD_DATA: "数据解析失败",
}


class FetchError(Exception):
    """带分类的抓取错误。"""

    def __init__(self, kind: str, message: str, detail: str = ""):
        super().__init__(message)
        self.kind = kind
        self.message = message
        self.detail = detail

    @property
    def is_network(self) -> bool:
        return self.kind in NETWORK_KINDS

    def to_dict(self) -> Dict[str, Any]:
        return {"kind": self.kind, "message": self.message, "detail": self.detail}


def classify_exception(exc: BaseException) -> FetchError:
    """把底层异常翻译成带中文说明的 FetchError。"""
    if isinstance(exc, FetchError):
        return exc
    if isinstance(exc, urllib.error.HTTPError):
        code = exc.code
        if code in (401, 403):
            return FetchError(
                NetKind.BLOCKED,
                f"接口返回 HTTP {code}，当前网络或地区被拒绝访问",
            )
        if code == 429:
            return FetchError(NetKind.RATE_LIMITED, "接口返回 HTTP 429，被限流")
        if code == 404:
            return FetchError(NetKind.NOT_FOUND, "接口返回 HTTP 404，标的或接口不存在")
        return FetchError(NetKind.BAD_DATA, f"接口返回 HTTP {code}")
    if isinstance(exc, urllib.error.URLError):
        reason = exc.reason
        if isinstance(reason, ssl.SSLCertVerificationError):
            return FetchError(NetKind.BLOCKED, "TLS 证书校验失败，通常是流量被劫持或需要代理")
        if isinstance(reason, ssl.SSLError):
            return FetchError(NetKind.BLOCKED, "TLS 握手被中断，通常需要代理")
        if isinstance(reason, socket.gaierror):
            return FetchError(NetKind.UNREACHABLE, "域名解析失败（DNS 无法解析）")
        if isinstance(reason, (socket.timeout, TimeoutError)):
            return FetchError(NetKind.UNREACHABLE, "连接超时")
        if isinstance(reason, ConnectionRefusedError):
            return FetchError(NetKind.UNREACHABLE, "连接被拒绝")
        if isinstance(reason, ConnectionResetError):
            return FetchError(NetKind.UNREACHABLE, "连接被重置")
        if isinstance(reason, OSError) and getattr(reason, "errno", None) in (
            10051,
            10060,
            11001,
            11004,
            10013,
        ):
            return FetchError(NetKind.UNREACHABLE, "网络不可达")
        return FetchError(NetKind.UNREACHABLE, f"网络不可达：{reason}")
    if isinstance(exc, (socket.timeout, TimeoutError)):
        return FetchError(NetKind.UNREACHABLE, "连接超时")
    if isinstance(exc, http.client.RemoteDisconnected):
        return FetchError(NetKind.UNREACHABLE, "对方直接断开连接")
    if isinstance(exc, UnicodeDecodeError):
        return FetchError(NetKind.BAD_DATA, "返回内容编码无法解析")
    if isinstance(exc, (ValueError, KeyError, IndexError, TypeError)):
        return FetchError(NetKind.BAD_DATA, f"数据解析失败：{exc}")
    return FetchError(NetKind.BAD_DATA, f"请求失败：{exc}")


_OPENERS: Dict[str, urllib.request.OpenerDirector] = {}


def build_opener(proxy: Optional[str] = None) -> urllib.request.OpenerDirector:
    """构造 opener。

    proxy 为 None：使用系统默认（Windows 读注册表里的系统代理，另外读环境变量）；
    proxy 为 ""：强制直连，完全忽略系统代理；
    proxy 为具体地址：走指定代理。
    """
    key = "__system__" if proxy is None else (proxy or "__direct__")
    opener = _OPENERS.get(key)
    if opener is None:
        if proxy is None:
            opener = urllib.request.build_opener()
        elif proxy:
            handler = urllib.request.ProxyHandler({"http": proxy, "https": proxy})
            opener = urllib.request.build_opener(handler)
        else:
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        _OPENERS[key] = opener
    return opener


def effective_proxy(settings: Optional[Dict[str, Any]] = None) -> Optional[str]:
    """根据设置算出实际使用的代理。

    proxy_mode:
      system  —— 跟随系统代理（默认；Windows 下读注册表）
      direct  —— 强制直连
      custom  —— 使用 settings["proxy"] 指定的地址
    """
    settings = settings or {}
    mode = str(settings.get("proxy_mode", "system")).lower()
    if mode == "direct":
        return ""
    if mode == "custom":
        return (settings.get("proxy") or "").strip()
    return None


def system_proxy() -> Optional[str]:
    """读取 Windows 系统代理（只读，不修改任何设置）。"""
    try:
        import winreg  # type: ignore

        key = winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Internet Settings",
        )
        enable, _ = winreg.QueryValueEx(key, "ProxyEnable")
        server, _ = winreg.QueryValueEx(key, "ProxyServer")
        if enable and server:
            if isinstance(server, list):
                server = server[0]
            return server if str(server).startswith("http") else f"http://{server}"
    except Exception:  # noqa: BLE001 - 非 Windows 或读取失败都当作没有代理
        pass
    return None


def fetch_text(
    url: str,
    headers: Optional[Dict[str, str]] = None,
    timeout: float = 8.0,
    encoding: Optional[str] = None,
    proxy: Optional[str] = None,
) -> str:
    """抓取文本，自动处理编码。失败时抛 FetchError。"""
    req_headers = {"User-Agent": DEFAULT_UA, "Accept": "*/*"}
    req_headers.update(headers or {})
    req = urllib.request.Request(url, headers=req_headers)
    try:
        with build_opener(proxy).open(req, timeout=timeout) as resp:
            raw = resp.read()
            content_type = resp.headers.get("Content-Type", "")
    except Exception as exc:  # noqa: BLE001 - 统一归类
        raise classify_exception(exc) from exc

    if encoding:
        return raw.decode(encoding, "replace")
    match = re.search(r"charset=([\w\-]+)", content_type, re.I)
    enc = match.group(1) if match else "utf-8"
    try:
        return raw.decode(enc, "replace")
    except LookupError:
        return raw.decode("utf-8", "replace")


def fetch_json(
    url: str,
    headers: Optional[Dict[str, str]] = None,
    timeout: float = 8.0,
    proxy: Optional[str] = None,
) -> Any:
    """抓取并解析 JSON。"""
    text = fetch_text(url, headers=headers, timeout=timeout, proxy=proxy)
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        raise FetchError(NetKind.BAD_DATA, f"返回内容不是合法 JSON：{exc}") from exc


def to_float(value: Any) -> Optional[float]:
    """宽松的数字解析：千分位、空串、None 都安全。"""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip().replace(",", "").replace("%", "")
    if not text or text in {"-", "--", "null", "None"}:
        return None
    try:
        return float(text)
    except ValueError:
        return None


_ROUTE_CACHE: Dict[str, str] = {}   # host -> 实际走通的线路


def _proxy_token(proxy: Optional[str]) -> str:
    if proxy is None:
        return "__system__"
    return "__direct__" if proxy == "" else "__custom__"


def proxy_candidates(
    url: str, settings: Optional[Dict[str, Any]] = None, prefer: str = ""
) -> List[Optional[str]]:
    """列出这个 URL 依次可以尝试的线路。

    auto 模式下先试上次走通的那条，再按 prefer 顺序尝试系统代理 / 直连。
    之所以要两条都试，是因为实测存在「系统代理能拿币但拿不了东财，
    直连能拿东财但拿不了币」的情况。
    """
    settings = settings or {}
    mode = str(settings.get("proxy_mode", "auto")).lower()
    if mode == "direct":
        return [""]
    if mode == "system":
        return [None]
    if mode == "custom":
        return [settings.get("proxy") or ""]

    host = urllib.parse.urlparse(url).hostname or ""
    ordered: List[Optional[str]] = []
    cached = _ROUTE_CACHE.get(host)
    # 自动模式只复用系统代理或直连，不能继续使用已取消的自定义代理。
    if cached in ("__system__", "__direct__"):
        ordered.append(None if cached == "__system__" else "")
    pair: List[Optional[str]] = ["", None] if prefer == "direct" else [None, ""]
    for item in pair:
        if item not in ordered:
            ordered.append(item)
    return ordered


def remember_route(url: str, proxy: Optional[str]) -> None:
    host = urllib.parse.urlparse(url).hostname or ""
    _ROUTE_CACHE[host] = _proxy_token(proxy)


def route_of(url: str) -> str:
    host = urllib.parse.urlparse(url).hostname or ""
    return _ROUTE_CACHE.get(host, "未确定")


def fetch_text_auto(
    url: str,
    headers: Optional[Dict[str, str]] = None,
    timeout: float = 8.0,
    encoding: Optional[str] = None,
    settings: Optional[Dict[str, Any]] = None,
    prefer: str = "",
    attempts: int = 2,
) -> str:
    """按候选线路依次抓取，全都失败才报错。

    每条线路默认重试一次：实测国内 CDN 的线路会时好时坏，
    重试一次通常就能拿到数据，比直接报「不支持」更准确。
    """
    errors: List[str] = []
    last: Optional[FetchError] = None
    for proxy in proxy_candidates(url, settings, prefer):
        for attempt in range(max(1, attempts)):
            try:
                text = fetch_text(url, headers, timeout, encoding, proxy)
                remember_route(url, proxy)
                return text
            except FetchError as exc:
                last = exc
                errors.append(f"{_proxy_token(proxy)}: {exc.message}")
                if not exc.is_network:
                    raise
                if any(hit in exc.message for hit in DEFINITIVE_MESSAGES):
                    break  # 这条线路是确定不通的，直接换下一条
                if attempt + 1 < max(1, attempts):
                    time.sleep(0.25)
    if last is not None:
        last.detail = "；".join(errors)
    raise last or FetchError(NetKind.UNREACHABLE, "所有线路都失败了")


def fetch_json_auto(
    url: str,
    headers: Optional[Dict[str, str]] = None,
    timeout: float = 8.0,
    settings: Optional[Dict[str, Any]] = None,
    prefer: str = "",
) -> Any:
    text = fetch_text_auto(url, headers, timeout, None, settings, prefer)
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        raise FetchError(NetKind.BAD_DATA, f"返回内容不是合法 JSON：{exc}") from exc
