"""桌面悬浮挂件。

Windows 走原生分层窗口（win_overlay）：真透明、圆角、投影，点击穿透稳定。
macOS / Linux 退回 Tk 实现（用色键抠透明）。
两边共用 card.py 的卡片渲染，以及同一份设置弹窗。
"""
from __future__ import annotations

import json
import os
import sys
import time
import urllib.request
from typing import Any, Dict, List, Optional, Tuple

from . import catalog, daemon as daemon_mod, render
from .card import THEMES, CardRenderer, flatten_to_key
from .settings import Settings, clear_overlay_state, local_token, write_overlay_state
from .util import build_opener

TRANSPARENT_KEY = "#FF00FE"
TRANSPARENT_RGB = (255, 0, 254)


def enable_dpi_awareness() -> None:
    if os.name != "nt":
        return
    try:
        import ctypes

        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:  # noqa: BLE001
        try:
            import ctypes

            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:  # noqa: BLE001
            pass


class LocalClient:
    """连本地守护进程的小客户端（本机回环强制直连，不走系统代理）。"""

    def __init__(self) -> None:
        self.token = local_token()
        self.base: Optional[str] = None

    def _runtime(self) -> Dict[str, Any]:
        path = daemon_mod.log_path().parent / "daemon.json"
        if not path.exists():
            return {}
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return {}

    def request(
        self, path: str, method: str = "GET", body: Optional[Dict[str, Any]] = None
    ) -> Optional[Dict[str, Any]]:
        if self.base is None:
            info = self._runtime()
            if not info.get("port"):
                return None
            self.base = f"http://127.0.0.1:{info['port']}"
        data = json.dumps(body or {}, ensure_ascii=False).encode("utf-8") if body else None
        req = urllib.request.Request(
            self.base + path,
            data=data,
            method=method,
            headers={"Content-Type": "application/json; charset=utf-8", "X-MT-Token": self.token},
        )
        try:
            with build_opener("").open(req, timeout=15) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except Exception:  # noqa: BLE001
            self.base = None
            return None


# --------------------------------------------------------------------- 设置弹窗
ANCHOR_LABELS = [
    ("bottom-right", "右下角"),
    ("bottom-left", "左下角"),
    ("top-right", "右上角"),
    ("top-left", "左上角"),
    ("free", "自由（拖动后记住位置）"),
]


def open_settings_window(root, settings: Settings, client: LocalClient, on_saved=None):
    """弹出设置窗口。root 可以是隐藏的 Tk 根窗口。

    注意：Windows 上进程是 DPI 感知的，Tk 的一个"像素"就是一个物理像素，
    而字号是按 DPI 缩放的。所以固定像素的留白要自己乘上缩放系数，
    否则在高分屏上会挤成一团。
    """
    import tkinter as tk
    from tkinter import ttk

    win = tk.Toplevel(root)
    win.title("行情挂件设置")
    scale = max(1.0, float(root.winfo_fpixels("1i")) / 96.0)

    def px(value: float) -> int:
        return int(round(value * scale))

    width, height = px(560), px(660)
    sw = root.winfo_screenwidth()
    sh = root.winfo_screenheight()
    pos_x = max(0, (sw - width) // 2)
    pos_y = max(0, (sh - height) // 3)
    win.geometry(f"{width}x{height}+{pos_x}+{pos_y}")
    win.minsize(px(520), px(560))
    win.configure(bg="#FFFFFF")

    style = ttk.Style(win)
    try:
        style.theme_use("clam")
    except Exception:  # noqa: BLE001
        pass

    def head(text: str) -> None:
        ttk.Label(win, text=text, font=("Microsoft YaHei UI", 12, "bold")).pack(
            anchor="w", padx=px(16), pady=(px(14), px(2)))

    head("展示哪些标的")
    ttk.Label(win, text="点一行选中，可多选；再点一次取消。搜索框可以按名称过滤。",
              foreground="#777").pack(anchor="w", padx=px(16))

    search_var = tk.StringVar()
    entry = ttk.Entry(win, textvariable=search_var)
    entry.pack(fill="x", padx=px(16), pady=(px(8), px(4)))

    frame = ttk.Frame(win)
    frame.pack(fill="both", expand=True, padx=px(16))
    listbox = tk.Listbox(frame, selectmode="single", exportselection=False,
                         font=("Microsoft YaHei UI", 10), activestyle="none",
                         highlightthickness=0, borderwidth=1)
    scroll = ttk.Scrollbar(frame, orient="vertical", command=listbox.yview)
    listbox.configure(yscrollcommand=scroll.set)
    listbox.pack(side="left", fill="both", expand=True)
    scroll.pack(side="right", fill="y")

    current = dict.fromkeys(settings.watchlist())
    entries: Dict[int, Dict[str, Any]] = {}

    def row_text(item):
        return f"  {'●' if item['id'] in current else '○'} {item['label']}"

    def rebuild(keyword: str = "") -> None:
        listbox.delete(0, "end")
        entries.clear()
        kw = keyword.strip().lower()
        for cls in catalog.CLASS_ORDER:
            matched = [
                it for it in catalog.by_class(cls)
                if not kw or kw in it["label"].lower() or kw in it["id"].lower()
                or any(kw in a.lower() for a in it.get("aliases", []))
            ]
            if not matched:
                continue
            listbox.insert("end", f"-- {catalog.CLASS_LABELS[cls]} --")
            listbox.itemconfig("end", fg="#999")
            for it in matched:
                entries[listbox.size()] = it
                listbox.insert("end", row_text(it))

    def on_select(_e=None) -> None:
        for row in listbox.curselection():
            item = entries.get(row)
            if item is None:  # 分组标题
                continue
            if item["id"] in current:
                del current[item["id"]]
            else:
                current[item["id"]] = None
            # Tk Listbox 不支持 itemconfig(text=...)，替换当前行并保留滚动位置。
            offset = listbox.yview()[0]
            listbox.delete(row)
            listbox.insert(row, row_text(item))
            listbox.yview_moveto(offset)
        listbox.selection_clear(0, "end")

    listbox.bind("<<ListboxSelect>>", on_select)
    search_var.trace_add("write", lambda *_: rebuild(search_var.get()))
    rebuild()

    head("外观与行为")
    form = ttk.Frame(win)
    form.pack(fill="x", padx=px(16), pady=px(8))
    form.columnconfigure(1, weight=1)

    def put(row_index: int, label: str, widget) -> None:
        # ttk 的 width 单位是像素，不是字符，所以这里用 grid 让标签列自动对齐
        ttk.Label(form, text=label).grid(row=row_index, column=0, sticky="w",
                                         padx=(0, px(12)), pady=px(5))
        widget.grid(row=row_index, column=1, sticky="ew", pady=px(5))

    refresh_var = tk.IntVar(value=int(settings.get("refresh_seconds", 30)))
    put(0, "刷新间隔(秒)", ttk.Spinbox(form, from_=5, to=3600, increment=5,
                                       textvariable=refresh_var, width=px(80)))

    market_var = tk.StringVar(value=settings.get("market_type", "perp"))
    f1 = ttk.Frame(form)
    ttk.Radiobutton(f1, text="U 本位合约", variable=market_var, value="perp").pack(side="left")
    ttk.Radiobutton(f1, text="现货", variable=market_var, value="spot").pack(side="left", padx=px(12))
    put(1, "加密行情", f1)

    up_var = tk.StringVar(value=settings.get("up_color", "red"))
    f2 = ttk.Frame(form)
    ttk.Radiobutton(f2, text="红涨绿跌", variable=up_var, value="red").pack(side="left")
    ttk.Radiobutton(f2, text="绿涨红跌", variable=up_var, value="green").pack(side="left", padx=px(12))
    put(2, "涨跌配色", f2)

    theme_var = tk.StringVar(value=settings.get("theme", "dark"))
    put(3, "主题", ttk.Combobox(form, textvariable=theme_var, state="readonly",
                                values=["dark", "light"], width=px(140)))

    mode_var = tk.StringVar(value=settings.get("overlay_mode", "desktop"))
    f3 = ttk.Frame(form)
    ttk.Radiobutton(f3, text="贴桌面（不挡窗口）", variable=mode_var, value="desktop").pack(side="left")
    ttk.Radiobutton(f3, text="置顶", variable=mode_var, value="topmost").pack(side="left", padx=px(12))
    put(4, "显示方式", f3)

    click_var = tk.BooleanVar(value=bool(settings.get("click_through", False)))
    put(5, "", ttk.Checkbutton(form, text="置顶时点击穿透（鼠标直接点到下面的窗口）",
                               variable=click_var))

    opacity_var = tk.DoubleVar(value=float(settings.get("opacity", 0.94)))
    put(6, "不透明度", ttk.Scale(form, from_=0.4, to=1.0, variable=opacity_var,
                                 orient="horizontal"))

    pos = settings.get("position") or {}
    stored_anchor = str(pos.get("anchor", "bottom-right"))
    anchor_label = next((label for value, label in ANCHOR_LABELS if value == stored_anchor),
                        "右下角")
    anchor_var = tk.StringVar(value=anchor_label)
    put(7, "位置", ttk.Combobox(form, textvariable=anchor_var, state="readonly",
                                values=[label for _v, label in ANCHOR_LABELS], width=px(260)))

    proxy_var = tk.StringVar(value=str(settings.get("proxy") or ""))
    put(8, "自定义代理", ttk.Entry(form, textvariable=proxy_var))

    btns = ttk.Frame(win)
    btns.pack(fill="x", padx=px(16), pady=px(14))

    def save() -> None:
        try:
            interval = int(refresh_var.get())
            if not 5 <= interval <= 3600:
                raise ValueError()
        except (ValueError, tk.TclError):
            from tkinter import messagebox

            messagebox.showerror("刷新间隔", "请输入 5 到 3600 之间的整数。", parent=win)
            return
        anchor = anchor_var.get()
        for value, label in ANCHOR_LABELS:
            if label == anchor:
                anchor = value
                break
        new_pos = dict(pos)
        new_pos["anchor"] = anchor
        if anchor != "free":
            new_pos.pop("x", None)
            new_pos.pop("y", None)
        updates = {
            "watchlist": list(current),
            "refresh_seconds": interval,
            "market_type": market_var.get(),
            "up_color": up_var.get(),
            "theme": theme_var.get(),
            "overlay_mode": mode_var.get(),
            "click_through": bool(click_var.get()),
            "opacity": float(opacity_var.get()),
            "proxy": proxy_var.get().strip() or None,
            "position": new_pos,
        }
        if updates["proxy"] != (settings.get("proxy") or None):
            updates["proxy_mode"] = "custom" if updates["proxy"] else "auto"
        if client.request("/api/settings", "POST", {"settings": updates}) is None:
            settings.update(updates)
        if on_saved:
            on_saved()
        win.destroy()

    ttk.Button(btns, text="取消", command=win.destroy).pack(side="right", padx=px(4))
    ttk.Button(btns, text="保存", command=save).pack(side="right")

    win.bind("<Escape>", lambda _e: win.destroy())
    win.lift()
    win.focus_force()
    return win


# --------------------------------------------------------------------- Tk 实现
class TkOverlay:
    """Tk 版本的挂件，给 macOS / Linux 用。Windows 走原生分层窗口。"""

    def __init__(self) -> None:
        import tkinter as tk
        from PIL import Image, ImageDraw, ImageFont, ImageTk  # noqa: F401

        self.tk = tk
        self.Image = Image
        self.ImageDraw = ImageDraw
        self.ImageFont = ImageFont
        self.ImageTk = ImageTk

        self.settings = Settings()
        self.client = LocalClient()
        self.quotes: List[Dict[str, Any]] = []
        self.network: Dict[str, Any] = {}
        self.visible = True
        self.drag_offset = (0, 0)
        self.last_update = 0.0
        self.status_text = ""
        self._photo = None
        self._win_w = 0
        self._win_h = 0
        self.pos: Optional[Tuple[int, int]] = None
        self._position_dragged = False
        self._placed = False

        self.root = tk.Tk()
        self.root.title("行情挂件")
        self.root.overrideredirect(True)
        theme = THEMES.get(self.settings.get("theme", "dark"), THEMES["dark"])
        self.root_bg = TRANSPARENT_KEY
        try:
            self.root.wm_attributes("-transparentcolor", TRANSPARENT_KEY)
        except Exception:  # noqa: BLE001
            self.root_bg = "#%02x%02x%02x" % theme["card"]
        self.root.configure(bg=self.root_bg)

        self.dpr = max(1.0, self.root.winfo_fpixels("1i") / 96.0)
        self.renderer = CardRenderer(self.settings, dpr=self.dpr)

        self.label = tk.Label(self.root, bd=0, bg=self.root_bg, highlightthickness=0)
        self.label.pack()
        self.label.bind("<ButtonPress-1>", self._on_drag_start)
        self.label.bind("<B1-Motion>", self._on_drag_move)
        self.label.bind("<ButtonRelease-1>", self._on_drag_end)
        self.label.bind("<Button-3>", self._on_right_click)
        self.label.bind("<Double-Button-1>", lambda _e: self.open_settings())

        write_overlay_state(os.getpid())
        self.root.protocol("WM_DELETE_WINDOW", self.quit)
        self._apply_position()
        self.root.after(1000, self._tick)

    # ------------------------------------------------------------------ 位置
    def _work_area(self) -> Tuple[int, int, int, int]:
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        return 0, 0, sw, sh

    def _apply_position(self) -> None:
        pos = self.settings.get("position") or {}
        anchor = pos.get("anchor", "bottom-right")
        dx = int(pos.get("dx", -28))
        dy = int(pos.get("dy", -28))
        left, top, right, bottom = self._work_area()
        w = self._win_w or int(250 * self.dpr)
        h = self._win_h or int(150 * self.dpr)
        if anchor == "free" and pos.get("x") is not None:
            x, y = int(pos["x"]), int(pos["y"])
        elif anchor == "top-right":
            x, y = right - w + dx, top + dy
        elif anchor == "bottom-left":
            x, y = left + dx, bottom - h + dy
        elif anchor == "top-left":
            x, y = left + dx, top + dy
        else:
            x, y = right - w + dx, bottom - h + dy
        self.pos = (int(x), int(y))
        self._placed = True
        self._set_geometry()

    def _set_geometry(self) -> None:
        if not self.pos or not self._win_w:
            return
        left, top, right, bottom = self._work_area()
        max_x = max(left, right - self._win_w)
        max_y = max(top, bottom - self._win_h)
        x = max(left, min(int(self.pos[0]), max_x))
        y = max(top, min(int(self.pos[1]), max_y))
        self.pos = (x, y)
        self.root.geometry(f"{self._win_w}x{self._win_h}+{x}+{y}")

    # ------------------------------------------------------------------ 交互
    def _on_drag_start(self, event) -> None:
        if not self._placed:
            return
        self.drag_offset = (
            event.x_root - self.root.winfo_x(),
            event.y_root - self.root.winfo_y(),
        )

    def _on_drag_move(self, event) -> None:
        x = event.x_root - self.drag_offset[0]
        y = event.y_root - self.drag_offset[1]
        self._position_dragged = True
        self.pos = (int(x), int(y))
        self._set_geometry()

    def _on_drag_end(self, _event=None) -> None:
        if self._position_dragged and self.pos and self._placed:
            self.settings.set("position", {"anchor": "free", "x": self.pos[0], "y": self.pos[1]})

    def _on_right_click(self, event) -> None:
        menu = self.tk.Menu(self.root, tearoff=0)
        menu.add_command(label="立即刷新", command=lambda: self.refresh(force=True))
        menu.add_command(label="设置…", command=self.open_settings)
        menu.add_command(label="隐藏挂件", command=self.hide)
        menu.add_separator()
        menu.add_command(label="退出", command=self.quit)
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

    def hide(self) -> None:
        self.visible = False
        self.root.withdraw()
        self.settings.set("overlay_visible", False)

    def show(self) -> None:
        self.visible = True
        self.root.deiconify()

    def quit(self) -> None:
        clear_overlay_state()
        try:
            self.root.destroy()
        except Exception:  # noqa: BLE001
            pass
        raise SystemExit(0)

    def open_settings(self) -> None:
        open_settings_window(self.root, self.settings, self.client, on_saved=self._on_settings_saved)

    def _on_settings_saved(self) -> None:
        self._apply_position()
        self.refresh()

    # ------------------------------------------------------------------ 渲染
    def redraw(self) -> None:
        image = self.renderer.render(self.quotes, self.network, self.status_text, shadow=False)
        key = TRANSPARENT_RGB if self.root_bg == TRANSPARENT_KEY else self.renderer.theme()["card"]
        rgb = flatten_to_key(image, key)
        self._photo = self.ImageTk.PhotoImage(rgb)
        self.label.configure(image=self._photo, width=rgb.width, height=rgb.height)
        if (rgb.width, rgb.height) != (self._win_w, self._win_h):
            self._win_w, self._win_h = rgb.width, rgb.height
            if self._position_dragged:
                self._set_geometry()
            else:
                self._apply_position()

    # ------------------------------------------------------------------ 数据
    def refresh(self, force=False) -> None:
        data = self.client.request("/api/quotes?force=1" if force else "/api/quotes")
        self.last_update = time.time()
        if data is None:
            self.status_text = "未连接"
            self.quotes = []
            self.network = {}
            self.redraw()
            return
        self.quotes = data.get("quotes") or []
        self.network = data.get("network") or {}
        self.status_text = time.strftime("%H:%M")
        self.redraw()

    def _tick(self) -> None:
        try:
            now = time.time()
            should_show = bool(self.settings.get("overlay_visible", True))
            if should_show and not self.visible:
                self.show()
            elif not should_show and self.visible:
                self.visible = False
                self.root.withdraw()

            interval = max(int(self.settings.get("refresh_seconds", 30)), 5)
            if now - self.last_update >= interval:
                self.refresh()
        except Exception:  # noqa: BLE001 - 挂件不能因为一次异常就崩掉
            pass
        self.root.after(1000, self._tick)

    def run(self) -> None:
        self.refresh()
        self.root.mainloop()


# --------------------------------------------------------------------- Windows
def run_native() -> int:
    """Windows：原生分层窗口 + Tk 只负责弹设置窗口。"""
    import tkinter as tk

    from .win_overlay import WinOverlay, enable_dpi_awareness as native_dpi

    native_dpi()

    settings = Settings()
    client = LocalClient()
    overlay = WinOverlay(settings, client)
    overlay.start()

    root = tk.Tk()
    root.withdraw()

    def pump() -> None:
        for name, _payload in overlay.poll_events():
            if name == "open_settings":
                try:
                    open_settings_window(root, settings, client)
                except Exception:  # noqa: BLE001
                    pass
        if overlay._thread and overlay._thread.is_alive():
            root.after(150, pump)
        else:
            root.quit()

    root.after(150, pump)
    try:
        root.mainloop()
    finally:
        overlay.stop()
    return 0


def main() -> int:
    if os.name == "nt":
        return run_native()
    enable_dpi_awareness()
    TkOverlay().run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
