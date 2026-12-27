"""Windows 原生分层窗口挂件。

为什么不用 Tk 画挂件：Tk 的 `-alpha` 会把窗口变成 WS_EX_LAYERED，而 Tk 没有实现
WM_PRINTCLIENT。窗口一旦改变尺寸，Windows 重新合成分层表面时取不到内容，挂件就会
变成一块纯黑（或者整块透明），而且没有任何办法靠重绘救回来。

这里改用原生 Win32 分层窗口：
  * UpdateLayeredWindow 负责显示，Pillow 画好的 RGBA 图直接交给系统合成，
    真透明、圆角、投影全都免费；
  * WS_EX_TRANSPARENT + WM_NCHITTEST 负责点击穿透；
  * WS_EX_NOACTIVATE 保证不抢焦点、不打断正在输入的人。
"""
from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import os
import queue
import threading
import time
from typing import Any, Dict, List, Optional, Tuple

from .card import CardRenderer
from .settings import Settings, clear_overlay_state, write_overlay_state

user32 = ctypes.WinDLL("user32", use_last_error=True)
gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

LRESULT = ctypes.c_ssize_t
WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM)


class WNDCLASS(ctypes.Structure):
    _fields_ = [
        ("style", wt.UINT),
        ("lpfnWndProc", WNDPROC),
        ("cbClsExtra", ctypes.c_int),
        ("cbWndExtra", ctypes.c_int),
        ("hInstance", wt.HINSTANCE),
        ("hIcon", wt.HICON),
        ("hCursor", wt.HANDLE),
        ("hbrBackground", wt.HBRUSH),
        ("lpszMenuName", wt.LPCWSTR),
        ("lpszClassName", wt.LPCWSTR),
    ]


class MSG(ctypes.Structure):
    _fields_ = [
        ("hwnd", wt.HWND),
        ("message", wt.UINT),
        ("wParam", wt.WPARAM),
        ("lParam", wt.LPARAM),
        ("time", wt.DWORD),
        ("pt", wt.POINT),
    ]


class POINT(ctypes.Structure):
    _fields_ = [("x", wt.LONG), ("y", wt.LONG)]


class SIZE(ctypes.Structure):
    _fields_ = [("cx", wt.LONG), ("cy", wt.LONG)]


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [
        ("biSize", wt.DWORD), ("biWidth", wt.LONG), ("biHeight", wt.LONG),
        ("biPlanes", wt.WORD), ("biBitCount", wt.WORD), ("biCompression", wt.DWORD),
        ("biSizeImage", wt.DWORD), ("biXPelsPerMeter", wt.LONG), ("biYPelsPerMeter", wt.LONG),
        ("biClrUsed", wt.DWORD), ("biClrImportant", wt.DWORD),
    ]


class BITMAPINFO(ctypes.Structure):
    _fields_ = [("bmiHeader", BITMAPINFOHEADER), ("bmiColors", wt.DWORD * 3)]


class BLENDFUNCTION(ctypes.Structure):
    _fields_ = [
        ("BlendOp", wt.BYTE), ("BlendFlags", wt.BYTE),
        ("SourceConstantAlpha", wt.BYTE), ("AlphaFormat", wt.BYTE),
    ]


# --- Win32 常量 ---------------------------------------------------------------
WS_POPUP = 0x80000000
WS_EX_LAYERED = 0x00080000
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_TOPMOST = 0x00000008
WS_EX_NOACTIVATE = 0x08000000
WS_EX_TRANSPARENT = 0x00000020

WS_EX_APPWINDOW = 0x00040000
SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_NOACTIVATE = 0x0010
SWP_NOZORDER = 0x0004
SWP_SHOWWINDOW = 0x0040
HWND_TOPMOST = wt.HWND(-1)
HWND_BOTTOM = wt.HWND(1)

WM_DESTROY = 0x0002
WM_CLOSE = 0x0010
WM_NCHITTEST = 0x0084
WM_TIMER = 0x0113
WM_LBUTTONDOWN = 0x0201
WM_LBUTTONUP = 0x0202
WM_LBUTTONDBLCLK = 0x0203
WM_MOUSEMOVE = 0x0200
WM_RBUTTONUP = 0x0205
WM_APP_DATA = 0x8001

HTTRANSPARENT = -1
HTCLIENT = 1
MK_LBUTTON = 0x0001

ULW_ALPHA = 0x00000002
AC_SRC_OVER = 0x00
AC_SRC_ALPHA = 0x01

GWL_EXSTYLE = -20
CS_HREDRAW = 0x0002
CS_VREDRAW = 0x0001

ID_REFRESH = 1001
ID_SETTINGS = 1002
ID_HIDE = 1003
ID_SHOW = 1004
ID_QUIT = 1005

MF_STRING = 0x0000
MF_SEPARATOR = 0x0800
TPM_RIGHTBUTTON = 0x0002
TPM_RETURNCMD = 0x0100
TPM_NONOTIFY = 0x0080


def _bind() -> None:
    user32.RegisterClassW.argtypes = [ctypes.POINTER(WNDCLASS)]
    user32.RegisterClassW.restype = wt.ATOM
    user32.CreateWindowExW.argtypes = [
        wt.DWORD, wt.LPCWSTR, wt.LPCWSTR, wt.DWORD,
        ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
        wt.HWND, wt.HMENU, wt.HINSTANCE, wt.LPVOID,
    ]
    user32.CreateWindowExW.restype = wt.HWND
    user32.DefWindowProcW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
    user32.DefWindowProcW.restype = LRESULT
    user32.DestroyWindow.argtypes = [wt.HWND]
    user32.ShowWindow.argtypes = [wt.HWND, ctypes.c_int]
    user32.SetWindowPos.argtypes = [
        wt.HWND, wt.HWND, ctypes.c_int, ctypes.c_int,
        ctypes.c_int, ctypes.c_int, wt.UINT,
    ]
    user32.SetWindowPos.restype = wt.BOOL
    user32.GetWindowLongW.argtypes = [wt.HWND, ctypes.c_int]
    user32.GetWindowLongW.restype = wt.LONG
    user32.SetWindowLongW.argtypes = [wt.HWND, ctypes.c_int, wt.LONG]
    user32.SetWindowLongW.restype = wt.LONG
    user32.UpdateLayeredWindow.argtypes = [
        wt.HWND, wt.HDC, ctypes.POINTER(POINT), ctypes.POINTER(SIZE),
        wt.HDC, ctypes.POINTER(POINT), wt.COLORREF, ctypes.POINTER(BLENDFUNCTION), wt.DWORD,
    ]
    user32.UpdateLayeredWindow.restype = wt.BOOL
    user32.GetDC.argtypes = [wt.HWND]
    user32.GetDC.restype = wt.HDC
    user32.ReleaseDC.argtypes = [wt.HWND, wt.HDC]
    user32.GetSystemMetrics.argtypes = [ctypes.c_int]
    user32.GetSystemMetrics.restype = ctypes.c_int
    user32.SystemParametersInfoW.argtypes = [
        wt.UINT, wt.UINT, ctypes.c_void_p, wt.UINT,
    ]
    user32.SystemParametersInfoW.restype = wt.BOOL
    user32.SetTimer.argtypes = [wt.HWND, wt.UINT, wt.UINT, ctypes.c_void_p]
    user32.SetTimer.restype = wt.UINT
    user32.KillTimer.argtypes = [wt.HWND, wt.UINT]
    user32.PostMessageW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
    user32.PostMessageW.restype = wt.BOOL
    user32.PeekMessageW.argtypes = [ctypes.POINTER(MSG), wt.HWND, wt.UINT, wt.UINT, wt.UINT]
    user32.PeekMessageW.restype = wt.BOOL
    user32.GetMessageW.argtypes = [ctypes.POINTER(MSG), wt.HWND, wt.UINT, wt.UINT]
    user32.GetMessageW.restype = wt.BOOL
    user32.TranslateMessage.argtypes = [ctypes.POINTER(MSG)]
    user32.DispatchMessageW.argtypes = [ctypes.POINTER(MSG)]
    user32.GetCursorPos.argtypes = [ctypes.POINTER(POINT)]
    user32.SetCapture.argtypes = [wt.HWND]
    user32.ReleaseCapture.argtypes = []
    user32.CreatePopupMenu.argtypes = []
    user32.CreatePopupMenu.restype = wt.HMENU
    user32.AppendMenuW.argtypes = [wt.HMENU, wt.UINT, ctypes.c_ulong, wt.LPCWSTR]
    user32.TrackPopupMenu.argtypes = [
        wt.HMENU, wt.UINT, ctypes.c_int, ctypes.c_int, ctypes.c_int, wt.HWND, ctypes.c_void_p,
    ]
    user32.TrackPopupMenu.restype = wt.UINT
    user32.DestroyMenu.argtypes = [wt.HMENU]
    user32.GetDpiForSystem.argtypes = []
    user32.GetDpiForSystem.restype = wt.UINT
    user32.GetDpiForWindow.argtypes = [wt.HWND]
    user32.GetDpiForWindow.restype = wt.UINT

    gdi32.CreateCompatibleDC.argtypes = [wt.HDC]
    gdi32.CreateCompatibleDC.restype = wt.HDC
    gdi32.CreateDIBSection.argtypes = [
        wt.HDC, ctypes.POINTER(BITMAPINFO), wt.UINT,
        ctypes.POINTER(ctypes.c_void_p), wt.HANDLE, wt.DWORD,
    ]
    gdi32.CreateDIBSection.restype = wt.HBITMAP
    gdi32.SelectObject.argtypes = [wt.HDC, wt.HGDIOBJ]
    gdi32.SelectObject.restype = wt.HGDIOBJ
    gdi32.DeleteObject.argtypes = [wt.HGDIOBJ]
    gdi32.DeleteDC.argtypes = [wt.HDC]
    kernel32.GetModuleHandleW.argtypes = [wt.LPCWSTR]
    kernel32.GetModuleHandleW.restype = wt.HMODULE


_bind()


def enable_dpi_awareness() -> None:
    """进程级 DPI 感知，必须在创建任何窗口之前调用。"""
    if os.name != "nt":
        return
    try:
        # DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2
        if user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4)):
            return
    except Exception:  # noqa: BLE001
        pass
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:  # noqa: BLE001
        try:
            user32.SetProcessDPIAware()
        except Exception:  # noqa: BLE001
            pass


def system_dpr() -> float:
    try:
        dpi = user32.GetDpiForSystem()
        if dpi:
            return max(1.0, dpi / 96.0)
    except Exception:  # noqa: BLE001
        pass
    return 1.0


def to_bgra_premultiplied(image) -> bytes:
    """RGBA → BGRA，且 alpha 预乘（UpdateLayeredWindow 要求）。"""
    from PIL import Image, ImageChops

    r, g, b, a = image.split()
    if a.getextrema() != (255, 255):
        r = ImageChops.multiply(r, a)
        g = ImageChops.multiply(g, a)
        b = ImageChops.multiply(b, a)
    raw = Image.merge("RGBA", (r, g, b, a)).tobytes()
    out = bytearray(raw)
    out[0::4] = raw[2::4]
    out[2::4] = raw[0::4]
    return bytes(out)


class WinOverlay:
    """原生分层窗口挂件。线程安全性：所有 Win32 调用都在 self._thread 里做。"""

    CLASS_NAME = "MarketTickerOverlayWindow"

    def __init__(self, settings: Settings, client, on_event=None):
        self.settings = settings
        self.client = client
        self.on_event = on_event  # callable(name: str) -> None

        self.hwnd = None
        self._thread: Optional[threading.Thread] = None
        self._running = False
        # 两个队列分开：_events 给主线程（设置窗口等），_data 给渲染线程（行情）。
        # 共用一个会被两边互相把事件吃掉。
        self._events: "queue.Queue[Tuple[str, Any]]" = queue.Queue()
        self._data_queue: "queue.Queue[Dict[str, Any]]" = queue.Queue()

        self.quotes: List[Dict[str, Any]] = []
        self.network: Dict[str, Any] = {}
        self.status_text = ""
        self._last_update = 0.0
        self._fetching = False
        self._force_refresh = False
        self._last_position = None
        self._quote_options = None
        self._style_options = None
        self._visible = True
        self._pos: Tuple[int, int] = (0, 0)
        self._size: Tuple[int, int] = (0, 0)
        self._drag_offset: Tuple[int, int] = (0, 0)
        self._drag_start_point = (0, 0)
        self._dragging = False
        self._placed = False
        self._drag_start_point = (0, 0)
        self._click_through = False
        self._mode = "desktop"

        self._renderer = CardRenderer(settings, dpr=system_dpr())
        self._hdc_screen = None
        self._hdc_mem = None
        self._hbm = None
        self._old_obj = None
        self._bits = None
        self._bmi = BITMAPINFO()
        self._dib_size: Tuple[int, int] = (0, 0)
        self._wndproc = WNDPROC(self._on_message)

    # ------------------------------------------------------------------ 线程
    def start(self) -> None:
        self._running = True
        self._thread = threading.Thread(target=self._run, name="market-ticker-overlay", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._running = False
        hwnd = self.hwnd
        if hwnd:
            try:
                user32.PostMessageW(hwnd, WM_CLOSE, 0, 0)
            except Exception:  # noqa: BLE001
                pass
        thread = self._thread
        if thread and thread.is_alive():
            thread.join(timeout=3)

    def poll_events(self) -> List[Tuple[str, Any]]:
        """取走主线程要处理的事件（打开设置等）。"""
        events = []
        while True:
            try:
                events.append(self._events.get_nowait())
            except queue.Empty:
                break
        return events

    def post(self, name: str, payload: Any = None) -> None:
        self._events.put((name, payload))

    # ------------------------------------------------------------------ 主循环
    def _run(self) -> None:
        hinstance = kernel32.GetModuleHandleW(None)
        wc = WNDCLASS()
        wc.style = CS_HREDRAW | CS_VREDRAW
        wc.lpfnWndProc = self._wndproc
        wc.hInstance = hinstance
        wc.hCursor = user32.LoadCursorW(None, ctypes.c_void_p(32512))
        wc.hbrBackground = None
        wc.lpszClassName = self.CLASS_NAME
        user32.RegisterClassW(ctypes.byref(wc))

        self.hwnd = user32.CreateWindowExW(
            WS_EX_LAYERED | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE,
            self.CLASS_NAME, "行情挂件", WS_POPUP,
            0, 0, 240, 120, None, None, hinstance, None,
        )
        if not self.hwnd:
            raise OSError("创建挂件窗口失败")

        self._hdc_screen = user32.GetDC(None)
        self._hdc_mem = gdi32.CreateCompatibleDC(self._hdc_screen)

        write_overlay_state(os.getpid())
        self._apply_settings()
        # ShowWindow 会把窗口放回普通层，所以要先显示、再摆位置、最后抬到置顶层
        user32.ShowWindow(self.hwnd, 5 if self._visible else 0)
        self._render()          # 先画一次，拿到真实尺寸
        self._place()           # 再按尺寸摆位置
        self._render()          # 重画一次，落到最终位置
        self._move()            # 确保真的在置顶层

        user32.SetTimer(self.hwnd, 1, 1000, None)
        msg = MSG()
        while self._running:
            got = user32.GetMessageW(ctypes.byref(msg), None, 0, 0)
            if got in (0, -1):
                break
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))
        self._cleanup()

    def _cleanup(self) -> None:
        clear_overlay_state()
        try:
            if self._hdc_mem:
                gdi32.DeleteDC(self._hdc_mem)
                self._hdc_mem = None
            if self._hdc_screen:
                user32.ReleaseDC(None, self._hdc_screen)
                self._hdc_screen = None
            if self._hbm:
                gdi32.DeleteObject(self._hbm)
                self._hbm = None
        except Exception:  # noqa: BLE001
            pass

    # ------------------------------------------------------------------ 消息
    def _on_message(self, hwnd, msg, wparam, lparam):
        try:
            if msg == WM_NCHITTEST:
                if self._click_through:
                    return HTTRANSPARENT
                return HTCLIENT
            if msg == WM_TIMER:
                self._on_timer()
                return 0
            if msg == WM_APP_DATA:
                self._on_data()
                return 0
            if msg == WM_LBUTTONDOWN:
                self._on_drag_start()
                return 0
            if msg == WM_MOUSEMOVE:
                if self._dragging and (wparam & MK_LBUTTON):
                    self._on_drag_move()
                return 0
            if msg == WM_LBUTTONUP:
                self._on_drag_end()
                return 0
            if msg == WM_LBUTTONDBLCLK:
                self.post("open_settings")
                return 0
            if msg == WM_RBUTTONUP:
                self._show_menu()
                return 0
            if msg == WM_CLOSE:
                self._running = False
                user32.DestroyWindow(hwnd)
                return 0
            if msg == WM_DESTROY:
                self._running = False
                user32.PostQuitMessage(0)
                return 0
        except Exception:  # noqa: BLE001 - 挂件不能因为一条消息就崩掉
            pass
        return user32.DefWindowProcW(hwnd, msg, wparam, lparam)

    # ------------------------------------------------------------------ 数据
    def _on_timer(self) -> None:
        self._apply_settings()
        # 置顶模式下每 3 秒把自己抬回最前，
        # 免得被别的置顶浮层（比如聊天软件的小窗）盖住找不到。
        self._tick_count = getattr(self, "_tick_count", 0) + 1
        if self._mode == "topmost" and self._visible and self._tick_count % 3 == 0:
            self._move()
        interval = max(int(self.settings.get("refresh_seconds", 30)), 5)
        now = time.time()
        if not self._fetching and (self._force_refresh or now - self._last_update >= interval):
            force = self._force_refresh
            self._force_refresh = False
            self._fetching = True
            threading.Thread(target=self._fetch, args=(force,), name="mt-fetch", daemon=True).start()

    def _fetch(self, force=False) -> None:
        try:
            data = self.client.request("/api/quotes?force=1" if force else "/api/quotes")
            if data is None:
                payload = {"error": "未连接"}
            else:
                payload = {"data": data}
        except Exception as exc:  # noqa: BLE001
            payload = {"error": str(exc)}
        self._data_queue.put(payload)
        try:
            user32.PostMessageW(self.hwnd, WM_APP_DATA, 0, 0)
        except Exception:  # noqa: BLE001
            pass

    def _on_data(self) -> None:
        self._fetching = False
        while True:
            try:
                payload = self._data_queue.get_nowait()
            except queue.Empty:
                break
            self._last_update = time.time()
            if "error" in payload:
                self.status_text = "未连接"
                self.quotes = []
                self.network = {}
            else:
                data = payload["data"]
                self.quotes = data.get("quotes") or []
                self.network = data.get("network") or {}
                self.status_text = time.strftime("%H:%M")
        self._render()

    # ------------------------------------------------------------------ 设置
    def _apply_settings(self) -> None:
        mode = str(self.settings.get("overlay_mode", "desktop"))
        click = mode == "topmost" and bool(self.settings.get("click_through", False))
        visible = bool(self.settings.get("overlay_visible", True))
        if mode != self._mode:
            self._mode = mode
            self._move()
        if click != self._click_through:
            self._click_through = click
            self._update_ex_style()
        if visible != self._visible:
            self._visible = visible
            user32.ShowWindow(self.hwnd, 5 if visible else 0)
            if visible:
                self._move()
        # 位置被外部改了（比如设置里换了锚点）就重新摆一次
        pos = self.settings.get("position") or {}
        if not self._dragging and pos != self._last_position:
            self._last_position = dict(pos)
            if self._placed:
                self._place()
        options = (self.settings.watchlist(), self.settings.get("market_type"),
                   self.settings.get("proxy_mode"), self.settings.get("proxy"))
        if self._quote_options is not None and self._quote_options != options:
            self._force_refresh = True
        self._quote_options = options
        style = tuple(self.settings.get(key) for key in ("opacity", "up_color", "theme", "show_change"))
        if self._style_options is not None and self._style_options != style:
            self._render()
        self._style_options = style

    def _update_ex_style(self) -> None:
        ex = user32.GetWindowLongW(self.hwnd, GWL_EXSTYLE)
        if self._click_through:
            ex |= WS_EX_TRANSPARENT
        else:
            ex &= ~WS_EX_TRANSPARENT
        # 置顶位要跟着显示方式走，别在这里丢掉
        if self._mode == "topmost":
            ex |= WS_EX_TOPMOST
        else:
            ex &= ~WS_EX_TOPMOST
        user32.SetWindowLongW(self.hwnd, GWL_EXSTYLE, ex)

    def _work_area(self) -> Tuple[int, int, int, int]:
        rect = wt.RECT()
        if user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(rect), 0):
            return rect.left, rect.top, rect.right, rect.bottom
        return 0, 0, user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)

    def _anchor(self) -> str:
        pos = self.settings.get("position") or {}
        return str(pos.get("anchor", "bottom-right"))

    def _place(self) -> None:
        pos = self.settings.get("position") or {}
        anchor = pos.get("anchor", "bottom-right")
        left, top, right, bottom = self._work_area()
        w, h = self._size or (240, 120)
        if anchor == "free" and pos.get("x") is not None:
            x, y = int(pos["x"]), int(pos["y"])
        else:
            dx = int(pos.get("dx", -28))
            dy = int(pos.get("dy", -28))
            if anchor == "top-right":
                x, y = right - w + dx, top + dy
            elif anchor == "bottom-left":
                x, y = left + dx, bottom - h + dy
            elif anchor == "top-left":
                x, y = left + dx, top + dy
            else:
                x, y = right - w + dx, bottom - h + dy
        # 无论哪种锚点，都保证整个卡片留在屏幕里，别跑到屏幕外面找不着
        x = left if w >= (right - left) else max(left, min(int(x), right - w))
        y = top if h >= (bottom - top) else max(top, min(int(y), bottom - h))
        self._pos = (int(x), int(y))
        self._placed = True
        self._move()

    def _move(self) -> None:
        if not self.hwnd:
            return
        x, y = self._pos
        flags = SWP_NOSIZE | SWP_NOACTIVATE
        if self._mode == "topmost":
            # 置顶位可能被 ShowWindow / SetWindowLong 清掉，这里每次都补回来，
            # 不然挂件会掉到普通层，被别的窗口盖住就找不着了。
            ex = user32.GetWindowLongW(self.hwnd, GWL_EXSTYLE)
            if not (ex & WS_EX_TOPMOST):
                user32.SetWindowLongW(self.hwnd, GWL_EXSTYLE, ex | WS_EX_TOPMOST)
            user32.SetWindowPos(self.hwnd, HWND_TOPMOST, x, y, 0, 0, flags)
        else:
            # 贴桌面：沉到最底，不挡任何窗口
            ex = user32.GetWindowLongW(self.hwnd, GWL_EXSTYLE)
            if ex & WS_EX_TOPMOST:
                user32.SetWindowLongW(self.hwnd, GWL_EXSTYLE, ex & ~WS_EX_TOPMOST)
            user32.SetWindowPos(self.hwnd, HWND_BOTTOM, x, y, 0, 0, flags)

    # ------------------------------------------------------------------ 绘制
    def _render(self) -> None:
        if not self.hwnd:
            return
        try:
            image = self._renderer.render(self.quotes, self.network, self.status_text, shadow=True)
        except Exception:  # noqa: BLE001
            return
        opacity = max(0.3, min(1.0, float(self.settings.get("opacity", 0.94))))
        if opacity < 0.999:
            image = self._apply_opacity(image, opacity)
        self._blit(image)

    def _apply_opacity(self, image, opacity: float):
        from PIL import Image

        alpha = image.getchannel("A").point(lambda v: int(v * opacity))
        out = image.copy()
        out.putalpha(alpha)
        return out

    def _blit(self, image) -> None:
        w, h = image.size
        if (w, h) != self._size:
            # 卡片大小变了（标的多一个少一个）就重新摆一次，
            # 否则窗口会从屏幕边缘长出去。
            self._size = (w, h)
            self._place()
        buffer = to_bgra_premultiplied(image)
        if (w, h) != self._dib_size:
            self._create_dib(w, h)
        ctypes.memmove(self._bits, buffer, len(buffer))

        dst = POINT(int(self._pos[0]), int(self._pos[1]))
        size = SIZE(w, h)
        src = POINT(0, 0)
        blend = BLENDFUNCTION(AC_SRC_OVER, 0, 255, AC_SRC_ALPHA)
        user32.UpdateLayeredWindow(
            self.hwnd, self._hdc_screen, ctypes.byref(dst), ctypes.byref(size),
            self._hdc_mem, ctypes.byref(src), 0, ctypes.byref(blend), ULW_ALPHA,
        )

    def _create_dib(self, w: int, h: int) -> None:
        if self._old_obj:
            gdi32.SelectObject(self._hdc_mem, self._old_obj)
        if self._hbm:
            gdi32.DeleteObject(self._hbm)
        header = self._bmi.bmiHeader
        header.biSize = ctypes.sizeof(BITMAPINFOHEADER)
        header.biWidth = w
        header.biHeight = -h  # 自上而下
        header.biPlanes = 1
        header.biBitCount = 32
        header.biCompression = 0
        self._bits = ctypes.c_void_p()
        self._hbm = gdi32.CreateDIBSection(
            self._hdc_mem, ctypes.byref(self._bmi), 0, ctypes.byref(self._bits), None, 0
        )
        self._old_obj = gdi32.SelectObject(self._hdc_mem, self._hbm)
        self._dib_size = (w, h)

    # ------------------------------------------------------------------ 交互
    def _on_drag_start(self) -> None:
        # 还没定位好的时候不接受拖动，否则位置会被存成乱七八糟的值
        if self._click_through or not self._placed:
            return
        cursor = POINT()
        user32.GetCursorPos(ctypes.byref(cursor))
        self._drag_offset = (cursor.x - self._pos[0], cursor.y - self._pos[1])
        self._drag_start_point = (cursor.x, cursor.y)
        self._dragging = True
        user32.SetCapture(self.hwnd)

    def _on_drag_move(self) -> None:
        cursor = POINT()
        user32.GetCursorPos(ctypes.byref(cursor))
        self._pos = (cursor.x - self._drag_offset[0], cursor.y - self._drag_offset[1])
        self._move()

    def _on_drag_end(self) -> None:
        if not self._dragging or not self._placed:
            self._dragging = False
            return
        self._dragging = False
        user32.ReleaseCapture()
        # 只是点了一下、没有真正拖动，就不要改位置
        cursor = POINT()
        user32.GetCursorPos(ctypes.byref(cursor))
        moved = max(abs(cursor.x - self._drag_start_point[0]),
                    abs(cursor.y - self._drag_start_point[1]))
        if moved < 4:
            return
        left, top, right, bottom = self._work_area()
        x = max(left, min(int(self._pos[0]), right - 40))
        y = max(top, min(int(self._pos[1]), bottom - 40))
        self.settings.set("position", {"anchor": "free", "x": int(x), "y": int(y)})

    def _show_menu(self) -> None:
        menu = user32.CreatePopupMenu()
        user32.AppendMenuW(menu, MF_STRING, ID_REFRESH, "立即刷新")
        user32.AppendMenuW(menu, MF_STRING, ID_SETTINGS, "设置…")
        if self._visible:
            user32.AppendMenuW(menu, MF_STRING, ID_HIDE, "隐藏挂件")
        else:
            user32.AppendMenuW(menu, MF_STRING, ID_SHOW, "显示挂件")
        user32.AppendMenuW(menu, MF_SEPARATOR, 0, None)
        user32.AppendMenuW(menu, MF_STRING, ID_QUIT, "退出挂件")

        cursor = POINT()
        user32.GetCursorPos(ctypes.byref(cursor))
        cmd = user32.TrackPopupMenu(
            menu, TPM_RIGHTBUTTON | TPM_RETURNCMD | TPM_NONOTIFY,
            cursor.x, cursor.y, 0, self.hwnd, None,
        )
        user32.DestroyMenu(menu)

        if cmd == ID_REFRESH:
            self._force_refresh = True
            self._on_timer()
        elif cmd == ID_SETTINGS:
            self.post("open_settings")
        elif cmd == ID_HIDE:
            self.settings.set("overlay_visible", False)
            self._visible = False
            user32.ShowWindow(self.hwnd, 0)
            self.client.request("/api/overlay", "POST", {"visible": False})
        elif cmd == ID_SHOW:
            self.settings.set("overlay_visible", True)
            self._visible = True
            user32.ShowWindow(self.hwnd, 5)
            self.client.request("/api/overlay", "POST", {"visible": True})
        elif cmd == ID_QUIT:
            self._running = False
            user32.PostMessageW(self.hwnd, WM_CLOSE, 0, 0)
