"""桌面挂件卡片的绘制。

纯 Pillow 实现，输出一张带透明圆角和投影的 RGBA 图。
Windows 上用 UpdateLayeredWindow 显示这张图，因此天然支持真透明；
其它平台（macOS / Linux）可以把它转成色键图交给 Tk。
"""
from __future__ import annotations

import os
from typing import Any, Dict, List, Optional, Tuple

from . import render

# 配色：卡片、边框、主文字、次要文字、涨、跌
THEMES: Dict[str, Dict[str, Tuple[int, int, int]]] = {
    "dark": {
        "card": (23, 26, 33),
        "border": (46, 52, 64),
        "text": (232, 236, 243),
        "muted": (124, 135, 153),
        "up": (255, 77, 94),
        "down": (31, 191, 117),
    },
    "light": {
        "card": (255, 255, 255),
        "border": (226, 231, 240),
        "text": (27, 34, 48),
        "muted": (122, 134, 153),
        "up": (229, 72, 77),
        "down": (18, 161, 80),
    },
}

FONT_CANDIDATES = {
    "ui": [r"C:\Windows\Fonts\msyh.ttc", "/System/Library/Fonts/PingFang.ttc",
           "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"],
    "ui_bold": [r"C:\Windows\Fonts\msyhbd.ttc", "/System/Library/Fonts/PingFang.ttc",
                "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"],
    "mono": [r"C:\Windows\Fonts\consola.ttf", "/System/Library/Fonts/Menlo.ttc",
             "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"],
    "mono_bold": [r"C:\Windows\Fonts\consolab.ttf", "/System/Library/Fonts/Menlo.ttc",
                  "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"],
}


def load_font(kind: str, size: int, cache: Dict[Tuple[str, int], Any], ImageFont):
    """按优先级找一个能用的字体文件。"""
    key = (kind, size)
    if key in cache:
        return cache[key]
    font = None
    for path in FONT_CANDIDATES.get(kind, []):
        if os.path.exists(path):
            try:
                font = ImageFont.truetype(path, size)
                break
            except Exception:  # noqa: BLE001
                font = None
    if font is None:
        font = ImageFont.load_default()
    cache[key] = font
    return font


def price_text(quote: Dict[str, Any]) -> str:
    """价格显示：带货币符号，按量级决定小数位。"""
    price = quote.get("price")
    if price is None:
        return "—"
    currency = quote.get("currency") or ""
    digits = 2 if abs(price) >= 1 else 4
    if currency == "CNY" and abs(price) < 10:
        digits = 3
    text = f"{price:,.{digits}f}"
    if currency == "USD":
        return "$" + text
    return text


def short_text(text: str, font, measure, max_px: float) -> str:
    """超长就截断加省略号。"""
    text = text or ""
    if measure(text, font=font) <= max_px:
        return text
    out = text
    while out and measure(out + "…", font=font) > max_px:
        out = out[:-1]
    return (out + "…") if out else ""


class CardRenderer:
    """把行情数据画成一张卡片图（RGBA）。"""

    def __init__(self, settings, dpr: float = 1.0):
        self.settings = settings
        self.dpr = max(1.0, float(dpr))
        self._font_cache: Dict[Tuple[str, int], Any] = {}

    # ------------------------------------------------------------------ 字体
    def font(self, kind: str, size: int):
        from PIL import ImageFont

        return load_font(kind, size, self._font_cache, ImageFont)

    def theme(self) -> Dict[str, Tuple[int, int, int]]:
        return THEMES.get(self.settings.get("theme", "dark"), THEMES["dark"])

    # ------------------------------------------------------------------ 绘制
    def render(
        self,
        quotes: List[Dict[str, Any]],
        network: Optional[Dict[str, Any]] = None,
        status_text: str = "",
        shadow: bool = True,
    ):
        """返回一张 RGBA 卡片图（含圆角；shadow=True 时带柔和投影）。"""
        from PIL import Image, ImageDraw, ImageFilter

        Image_, ImageDraw_ = Image, ImageDraw
        theme = self.theme()

        dpr = self.dpr
        ss = 2
        s = dpr * ss  # 逻辑像素 → 渲染像素

        def px(v: float) -> int:
            return int(round(v * s))

        rows = quotes or []
        up_is_red = self.settings.get("up_color", "red") == "red"
        up_rgb = theme["up"] if up_is_red else theme["down"]
        down_rgb = theme["down"] if up_is_red else theme["up"]

        f_title = self.font("ui_bold", px(11.5))
        f_time = self.font("mono", px(10))
        f_label = self.font("ui", px(11.5))
        f_price = self.font("mono", px(11.5))
        f_pct = self.font("mono", px(10.5))
        f_small = self.font("ui", px(10))

        pad = px(14)
        row_h = px(22)
        header_h = px(16)
        gap = px(9)
        radius = px(12)
        pill_pad = px(7)
        pill_h = px(17)

        measure = ImageDraw_.Draw(Image_.new("RGBA", (1, 1))).textlength

        labels = [short_text(q.get("label") or q.get("id") or "", f_label, measure, px(132)) for q in rows]
        prices = [price_text(q) for q in rows]
        pct_strs = []
        for q in rows:
            if q.get("status") == "ok":
                pct_strs.append(render.format_pct(q.get("change_pct")))
            elif q.get("status") == "unsupported":
                pct_strs.append("不支持")
            else:
                pct_strs.append("离线")

        label_w = max([measure(x, font=f_label) for x in labels], default=0)
        price_w = max([measure(x, font=f_price) for x in prices], default=0)
        pct_w = max([measure(x, font=f_pct) for x in pct_strs], default=0)

        pill_w = pct_w + pill_pad * 2
        gap1 = px(10)
        gap2 = px(8)
        content_w = pad * 2 + label_w + gap1 + price_w + gap2 + pill_w
        min_w = px(196)
        max_w = px(320)
        W = int(max(min_w, min(max_w, content_w)))

        unsupported_cls = [
            info["label"]
            for info in ((network or {}).get("classes") or {}).values()
            if info.get("status") == "unsupported"
        ]
        footer_h = px(18) if unsupported_cls else 0

        H = int(pad + header_h + gap + max(len(rows), 1) * row_h + footer_h + pad - px(2))

        # 卡片本体：圆角之外的区域 alpha 为 0
        card = Image_.new("RGBA", (W, H), (0, 0, 0, 0))
        draw = ImageDraw_.Draw(card)
        draw.rounded_rectangle(
            [0, 0, W - 1, H - 1], radius=radius,
            fill=theme["card"] + (255,), outline=theme["border"] + (255,), width=max(1, px(1)),
        )

        # 头部
        draw.text((pad, pad), "行情", font=f_title, fill=theme["text"] + (255,), anchor="la")
        draw.text(
            (W - pad, pad + px(1)), status_text or "实时",
            font=f_time, fill=theme["muted"] + (255,), anchor="ra",
        )

        top = pad + header_h + gap
        if not rows:
            draw.multiline_text(
                (W // 2, top + row_h), "还没有自选标的\n右键 → 设置 添加",
                font=f_small, fill=theme["muted"] + (255,), anchor="ma", align="center",
            )
        else:
            for i, q in enumerate(rows):
                cy = top + i * row_h + row_h // 2
                draw.text((pad, cy), labels[i], font=f_label, fill=theme["text"] + (255,), anchor="lm")
                draw.text((W - pad - pill_w - gap2, cy), prices[i], font=f_price,
                          fill=theme["text"] + (255,), anchor="rm")

                status = q.get("status")
                if status == "ok":
                    sign = render.change_sign(q.get("change_pct"))
                    color = up_rgb if sign > 0 else down_rgb if sign < 0 else theme["muted"]
                    fill = tuple(int(theme["card"][k] * 0.84 + color[k] * 0.16) for k in range(3))
                else:
                    color = theme["muted"]
                    fill = tuple(int(theme["card"][k] * 0.9 + theme["muted"][k] * 0.1) for k in range(3))

                x0 = W - pad - pill_w
                y0 = cy - pill_h // 2
                draw.rounded_rectangle([x0, y0, x0 + pill_w, y0 + pill_h], radius=pill_h // 2,
                                       fill=fill + (255,))
                draw.text((x0 + pill_w // 2, cy), pct_strs[i], font=f_pct,
                          fill=color + (255,), anchor="mm")

            if unsupported_cls:
                draw.text(
                    (pad, H - pad + px(1)),
                    "⚠ 当前网络不支持：" + "、".join(unsupported_cls),
                    font=f_small, fill=theme["muted"] + (255,), anchor="la",
                )

        if not shadow:
            return _downsample(card, ss)

        # 柔和投影
        margin = px(14)
        canvas = Image_.new("RGBA", (W + margin * 2, H + margin * 2), (0, 0, 0, 0))
        layer = Image_.new("RGBA", canvas.size, (0, 0, 0, 0))
        ld = ImageDraw_.Draw(layer)
        ld.rounded_rectangle(
            [margin, margin + px(3), margin + W - 1, margin + H - 1 + px(3)],
            radius=radius, fill=(0, 0, 0, 130),
        )
        canvas = Image_.alpha_composite(canvas, layer.filter(ImageFilter.GaussianBlur(px(4))))
        canvas.paste(card, (margin, margin), card)
        return _downsample(canvas, ss)


def _downsample(image, ss: int):
    """超采样图缩回真实像素，顺带把边缘抗锯齿掉。"""
    from PIL import Image

    if ss <= 1:
        return image
    w = max(1, image.width // ss)
    h = max(1, image.height // ss)
    return image.resize((w, h), Image.LANCZOS)




def flatten_to_key(image, key_rgb=(255, 0, 254)):
    """把 RGBA 压到色键底色上，给只支持色键透明的地方（macOS / Linux 的 Tk）用。"""
    from PIL import Image

    base = Image.new("RGB", image.size, key_rgb)
    base.paste(image.convert("RGB"), (0, 0), image.getchannel("A"))
    return base
