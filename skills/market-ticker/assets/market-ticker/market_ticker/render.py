"""输出格式化：给 Agent 看的中文表格，和给桌面挂件看的短行。"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from . import catalog
from .engine import STATUS_ERROR, STATUS_OK, STATUS_UNSUPPORTED

UP_WORDS = {"red": ("涨", "#F5475B"), "green": ("涨", "#12B76A")}


def format_price(value: Optional[float], currency: str = "") -> str:
    if value is None:
        return "—"
    if currency in ("CNY", "USD", "USDT"):
        digits = 2 if abs(value) >= 1 else 4
        if currency == "CNY" and abs(value) < 10:
            digits = 3
        text = f"{value:,.{digits}f}"
    else:
        text = f"{value:,.4f}"
    return f"{text} {currency}".strip()


def format_pct(value: Optional[float]) -> str:
    if value is None:
        return "—"
    return f"{value:+.2f}%"


def change_sign(value: Optional[float]) -> int:
    if value is None or value == 0:
        return 0
    return 1 if value > 0 else -1


def quote_line(quote: Dict[str, Any], show_change: bool = True) -> str:
    """给桌面挂件用的一行。"""
    label = quote.get("label") or quote.get("id")
    if quote.get("status") == STATUS_OK:
        price = format_price(quote.get("price"), quote.get("currency") or "")
        if show_change and quote.get("change_pct") is not None:
            return f"{label}  {price}  {format_pct(quote.get('change_pct'))}"
        return f"{label}  {price}"
    if quote.get("status") == STATUS_UNSUPPORTED:
        return f"{label}  ⚠ 当前网络不支持"
    return f"{label}  ✕ {quote.get('message') or '获取失败'}"


def quotes_table(quotes: List[Dict[str, Any]], title: str = "行情") -> str:
    """给 Agent 看的文本表格。"""
    if not quotes:
        return f"（{title}：暂无自选标的）"
    lines = [f"{title}"]
    width = max(len(q.get("label") or q.get("id") or "") for q in quotes)
    for q in quotes:
        label = (q.get("label") or q.get("id") or "").ljust(width)
        status = q.get("status")
        if status == STATUS_OK:
            price = format_price(q.get("price"), q.get("currency") or "")
            pct = format_pct(q.get("change_pct"))
            src = q.get("source") or ""
            lines.append(f"  {label}  {price}  {pct}  [{src}]")
        elif status == STATUS_UNSUPPORTED:
            lines.append(f"  {label}  ⚠ 当前网络不支持该标的行情")
            for attempt in q.get("attempts") or []:
                lines.append(
                    f"      - {attempt.get('name')}：{attempt.get('message')}"
                )
        else:
            lines.append(f"  {label}  ✕ {q.get('message') or '获取失败'}")
    return "\n".join(lines)


def class_support_summary(network: Dict[str, Any]) -> str:
    """把网络探测结果整理成一段给用户看的话。"""
    classes = network.get("classes") or {}
    providers = network.get("providers") or {}
    lines = ["各资产类别的网络可用性"]
    for cls in catalog.CLASS_ORDER:
        info = classes.get(cls)
        if not info:
            continue
        if info["status"] == "ok":
            lines.append(f"  ✅ {info['label']}：可用（{', '.join(info['reachable'])}）")
        elif info["status"] == "blocked":
            lines.append(f"  ⛔ {info['label']}：接口拒绝访问或限流")
        elif info["status"] == "unknown":
            lines.append(f"  … {info['label']}：尚未探测")
        elif info["status"] == "error":
            lines.append(f"  ⚠ {info['label']}：数据源返回异常")
        else:
            lines.append(f"  ⚠ {info['label']}：当前网络不支持")
            for key in info.get("unreachable", []):
                p = providers.get(key) or {}
                lines.append(f"      - {p.get('name')}：{p.get('message')}")
            for key in info.get("blocked", []):
                p = providers.get(key) or {}
                lines.append(f"      - {p.get('name')}：{p.get('message')}")
    return "\n".join(lines)
