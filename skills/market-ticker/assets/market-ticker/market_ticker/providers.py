"""数据源层：按资产类别分组的数据源池，每个源都能单独探测可用性。

为什么要分池：
  - 加密货币要连 Binance / OKX / Bybit / CoinGecko，国内网络经常连不上；
  - A 股、黄金、基金走新浪 / 腾讯 / 东方财富，国内可直连。
分成池子之后，某一类资产的网络不通不会影响其他类别，
并且能精确告诉用户「哪一类不支持、为什么」。
"""
from __future__ import annotations

import re
from typing import Any, Callable, Dict, List, Optional, Tuple

from .util import (
    NetKind,
    FetchError,
    fetch_json_auto,
    fetch_text_auto,
    to_float,
)

SINA_HEADERS = {"Referer": "https://finance.sina.com.cn"}
EM_HEADERS = {"Referer": "https://quote.eastmoney.com/"}
FUND_HEADERS = {"Referer": "https://fund.eastmoney.com/"}


class Quote:
    """一条行情结果。"""

    __slots__ = ("price", "change_pct", "currency", "source", "extra")

    def __init__(
        self,
        price: float,
        change_pct: Optional[float] = None,
        currency: str = "",
        source: str = "",
        extra: Optional[Dict[str, Any]] = None,
    ):
        self.price = price
        self.change_pct = change_pct
        self.currency = currency
        self.source = source
        self.extra = extra or {}

    def to_dict(self) -> Dict[str, Any]:
        return {
            "price": self.price,
            "change_pct": self.change_pct,
            "currency": self.currency,
            "source": self.source,
            "extra": self.extra,
        }


# ---------------------------------------------------------------------------
# 加密货币
# ---------------------------------------------------------------------------
def _binance(kind: str):
    base = "https://api.binance.com/api/v3" if kind == "spot" else "https://fapi.binance.com/fapi/v1"

    def fetch(item: Dict[str, Any], settings: Dict[str, Any]) -> Quote:
        symbol = f"{item['base']}{item['quote']}"
        path = "/ticker/24hr" if kind == "spot" else "/ticker/24hr"
        data = fetch_json_auto(
            f"{base}{path}?symbol={symbol}",
            timeout=settings.get("timeout_seconds", 8),
            settings=settings,
            prefer="proxy",
        )
        price = to_float(data.get("lastPrice"))
        if price is None:
            raise FetchError(NetKind.BAD_DATA, "Binance 未返回有效价格")
        pct = to_float(data.get("priceChangePercent"))
        return Quote(price, pct, item["quote"], f"binance_{kind}")

    return fetch


def _okx(kind: str):
    def fetch(item: Dict[str, Any], settings: Dict[str, Any]) -> Quote:
        inst = f"{item['base']}-{item['quote']}"
        if kind == "perp":
            inst += "-SWAP"
        url = f"https://www.okx.com/api/v5/market/ticker?instId={inst}"
        data = fetch_json_auto(
            url, timeout=settings.get("timeout_seconds", 8), settings=settings, prefer="proxy"
        )
        rows = data.get("data") or []
        if not rows:
            raise FetchError(NetKind.NOT_FOUND, f"OKX 没有 {inst} 这个标的")
        row = rows[0]
        price = to_float(row.get("last"))
        if price is None:
            raise FetchError(NetKind.BAD_DATA, "OKX 未返回有效价格")
        open24h = to_float(row.get("open24h"))
        pct = None
        if open24h:
            pct = (price - open24h) / open24h * 100
        return Quote(price, pct, item["quote"], f"okx_{kind}")

    return fetch


def _bybit(kind: str):
    category = "linear" if kind == "perp" else "spot"

    def fetch(item: Dict[str, Any], settings: Dict[str, Any]) -> Quote:
        symbol = f"{item['base']}{item['quote']}"
        url = (
            f"https://api.bybit.com/v5/market/tickers?category={category}&symbol={symbol}"
        )
        data = fetch_json_auto(
            url, timeout=settings.get("timeout_seconds", 8), settings=settings, prefer="proxy"
        )
        rows = (data.get("result") or {}).get("list") or []
        if not rows:
            raise FetchError(NetKind.NOT_FOUND, f"Bybit 没有 {symbol} 这个标的")
        row = rows[0]
        price = to_float(row.get("lastPrice"))
        if price is None:
            raise FetchError(NetKind.BAD_DATA, "Bybit 未返回有效价格")
        pct = to_float(row.get("price24hPcnt"))
        if pct is not None:
            pct *= 100
        return Quote(price, pct, item["quote"], f"bybit_{kind}")

    return fetch


def _coingecko(item: Dict[str, Any], settings: Dict[str, Any]) -> Quote:
    cg_id = item.get("coingecko")
    if not cg_id:
        raise FetchError(NetKind.NOT_FOUND, "该标的不在 CoinGecko 目录里")
    # CoinGecko 只支持 usd 等少数计价币，不支持 usdt，统一用美元报价
    vs = "usd"
    url = (
        f"https://api.coingecko.com/api/v3/simple/price?ids={cg_id}"
        f"&vs_currencies={vs}&include_24hr_change=true"
    )
    data = fetch_json_auto(
        url, timeout=settings.get("timeout_seconds", 8), settings=settings, prefer="proxy"
    )
    row = data.get(cg_id) or {}
    price = to_float(row.get(vs))
    if price is None:
        raise FetchError(NetKind.NOT_FOUND, f"CoinGecko 没有 {cg_id} 的美元价格")
    pct = to_float(row.get(f"{vs}_24h_change"))
    return Quote(price, pct, "USD", "coingecko")


# ---------------------------------------------------------------------------
# A 股 / 指数 / ETF —— 东方财富
# ---------------------------------------------------------------------------
def _eastmoney_many(items: List[Dict[str, Any]], settings: Dict[str, Any]) -> Dict[str, Quote]:
    """东方财富批量取价：一次请求拿回多个 A 股 / ETF 标的。

    用的是 push2 的 ulist.np 接口（比单标的接口稳定），
    其中 f1 = 小数位数，f2 = 最新价，f3 = 涨跌幅×100，f4 = 涨跌额，f18 = 昨收。
    """
    targets = [i for i in items if i.get("secid")]
    if not targets:
        return {}
    secids = ",".join(i["secid"] for i in targets)
    url = (
        "https://push2.eastmoney.com/api/qt/ulist.np/get"
        "?fields=f1,f2,f3,f4,f12,f13,f14,f15,f16,f17,f18"
        f"&secids={secids}"
    )
    data = fetch_json_auto(
        url,
        headers=EM_HEADERS,
        timeout=settings.get("timeout_seconds", 8),
        settings=settings,
        prefer="proxy",
    )
    rows = ((data.get("data") or {}).get("diff")) or []
    if not rows:
        raise FetchError(NetKind.NOT_FOUND, "东方财富没有返回这些标的")

    by_secid = {}
    for row in rows:
        market = row.get("f13")
        code = row.get("f12")
        if code is None:
            continue
        by_secid[f"{market}.{code}"] = row

    out: Dict[str, Quote] = {}
    for item in targets:
        row = by_secid.get(item["secid"])
        if not row:
            continue
        digits = row.get("f1")
        if not isinstance(digits, int) or not 0 <= digits <= 6:
            digits = 2
        scale = 10 ** digits
        price = to_float(row.get("f2"))
        if price is None:
            continue
        price = price / scale
        pct = to_float(row.get("f3"))
        pct = pct / 100 if pct is not None else None
        prev = to_float(row.get("f18"))
        prev = prev / scale if prev is not None else None
        if pct is None and prev:
            pct = (price - prev) / prev * 100
        out[item["id"]] = Quote(
            price,
            pct,
            "CNY",
            "eastmoney",
            {
                "name": row.get("f14") or item.get("label"),
                "code": row.get("f12"),
                "open": (to_float(row.get("f17")) or 0) / scale,
                "high": (to_float(row.get("f15")) or 0) / scale,
                "low": (to_float(row.get("f16")) or 0) / scale,
                "prev_close": prev,
            },
        )
    return out


def _eastmoney(item: Dict[str, Any], settings: Dict[str, Any]) -> Quote:
    quotes = _eastmoney_many([item], settings)
    quote = quotes.get(item["id"])
    if quote is None:
        raise FetchError(NetKind.NOT_FOUND, "东方财富没有返回该标的")
    return quote


# ---------------------------------------------------------------------------
# A 股 / 指数 / ETF —— 腾讯
# ---------------------------------------------------------------------------
def _tencent_rows(text: str) -> Dict[str, List[str]]:
    """把腾讯返回的多条行情拆成 {代码: 字段列表}。"""
    rows: Dict[str, List[str]] = {}
    for match in re.finditer(r'v_([A-Za-z0-9_]+)="([^"]*)"', text):
        body = match.group(2)
        # A 股 / 指数 / ETF 用 ~ 分隔；外盘（hf_XAU 这类）用逗号分隔
        fields = body.split("~") if "~" in body else body.split(",")
        rows[match.group(1).upper()] = fields
    return rows


def _tencent_quote(fields: List[str], item: Dict[str, Any]) -> Quote:
    if item.get("cls") == "gold":
        # 外盘：现价,涨跌幅,买价,...,时间,昨收,开盘,...,名称
        if len(fields) < 8:
            raise FetchError(NetKind.NOT_FOUND, "腾讯没有返回该标的")
        price = to_float(fields[0])
        pct = to_float(fields[1])
        if price is None:
            raise FetchError(NetKind.NOT_FOUND, "腾讯没有返回该标的")
        name = fields[13] if len(fields) > 13 else item.get("label")
        return Quote(price, pct, "USD", "tencent", {"name": name})
    if len(fields) < 6:
        raise FetchError(NetKind.NOT_FOUND, "腾讯没有返回该标的")
    price = to_float(fields[3])
    prev = to_float(fields[4])
    if price is None:
        raise FetchError(NetKind.NOT_FOUND, "腾讯没有返回该标的")
    pct = (price - prev) / prev * 100 if prev else None
    name = fields[1]
    extra = {"name": name, "time": fields[31] if len(fields) > 31 else ""}
    return Quote(price, pct, "CNY", "tencent", extra)


def _tencent_many(
    items: List[Dict[str, Any]], settings: Dict[str, Any]
) -> Dict[str, Quote]:
    """腾讯支持一次问多个代码：q=sh600519,sz300750,...。"""
    targets = [i for i in items if i.get("qcode") or i.get("code")]
    if not targets:
        return {}
    codes = ",".join((i.get("qcode") or i["code"]) for i in targets)
    text = fetch_text_auto(
        f"https://qt.gtimg.cn/q={codes}",
        headers={"Referer": "https://gu.qq.com/"},
        timeout=settings.get("timeout_seconds", 6),
        encoding="gbk",
        settings=settings,
        prefer="proxy",
    )
    rows = _tencent_rows(text)
    out: Dict[str, Quote] = {}
    for item in targets:
        code = (item.get("qcode") or item["code"]).upper()
        fields = rows.get(code)
        if not fields or not fields[0]:
            continue
        try:
            out[item["id"]] = _tencent_quote(fields, item)
        except FetchError:
            continue
    return out


def _tencent(item: Dict[str, Any], settings: Dict[str, Any]) -> Quote:
    code = item.get("qcode") or item.get("code")
    if not code:
        raise FetchError(NetKind.NOT_FOUND, "该标的不支持腾讯行情")
    text = fetch_text_auto(
        f"https://qt.gtimg.cn/q={code}",
        headers={"Referer": "https://gu.qq.com/"},
        timeout=settings.get("timeout_seconds", 6),
        encoding="gbk",
        settings=settings,
        prefer="proxy",
    )
    rows = _tencent_rows(text)
    fields = rows.get(code.upper())
    if not fields:
        raise FetchError(NetKind.NOT_FOUND, "腾讯没有返回该标的")
    return _tencent_quote(fields, item)


# ---------------------------------------------------------------------------
# A 股 / 指数 / ETF / 贵金属 —— 新浪
# ---------------------------------------------------------------------------
_SINA_LAYOUT = {
    # 代码形态 -> (现价下标, 昨收下标, 最高下标, 最低下标, 名称下标)
    "cn": (3, 2, 4, 5, 0),
    "hf": (0, 7, 4, 5, 13),
    "gds": (0, 2, 4, 5, 13),
    "diniw": (8, 1, 6, 7, 9),
}


def _sina_rows(text: str) -> Dict[str, List[str]]:
    rows: Dict[str, List[str]] = {}
    for match in re.finditer(r'var hq_str_([A-Za-z0-9_]+)="([^"]*)"', text):
        rows[match.group(1).upper()] = match.group(2).split(",")
    return rows


def _sina_quote(fields: List[str], item: Dict[str, Any]) -> Quote:
    kind = item.get("sina_kind") or (
        "cn" if (item.get("code") or "")[:2] in ("sh", "sz", "bj") else "cn"
    )
    layout = _SINA_LAYOUT.get(kind, _SINA_LAYOUT["cn"])
    if len(fields) <= max(layout):
        raise FetchError(NetKind.NOT_FOUND, "新浪没有返回该标的")
    price = to_float(fields[layout[0]])
    prev = to_float(fields[layout[1]])
    if price is None:
        raise FetchError(NetKind.NOT_FOUND, "新浪没有返回该标的")
    pct = (price - prev) / prev * 100 if prev else None
    name = fields[layout[4]] if len(fields) > layout[4] else item.get("label")
    currency = "CNY" if kind in ("cn", "gds") else "USD"
    return Quote(price, pct, currency, "sina", {"name": name})


def _sina_many(items: List[Dict[str, Any]], settings: Dict[str, Any]) -> Dict[str, Quote]:
    """新浪也支持一次问多个代码。"""
    targets = [i for i in items if i.get("qcode") or i.get("code")]
    if not targets:
        return {}
    codes = ",".join((i.get("qcode") or i["code"]) for i in targets)
    text = fetch_text_auto(
        f"https://hq.sinajs.cn/list={codes}",
        headers=SINA_HEADERS,
        timeout=settings.get("timeout_seconds", 6),
        encoding="gbk",
        settings=settings,
        prefer="proxy",
    )
    rows = _sina_rows(text)
    out: Dict[str, Quote] = {}
    for item in targets:
        code = (item.get("qcode") or item["code"]).upper()
        fields = rows.get(code)
        if not fields:
            continue
        try:
            out[item["id"]] = _sina_quote(fields, item)
        except FetchError:
            continue
    return out


def _sina(item: Dict[str, Any], settings: Dict[str, Any]) -> Quote:
    code = item.get("qcode") or item.get("code")
    if not code:
        raise FetchError(NetKind.NOT_FOUND, "该标的不支持新浪行情")
    text = fetch_text_auto(
        f"https://hq.sinajs.cn/list={code}",
        headers=SINA_HEADERS,
        timeout=settings.get("timeout_seconds", 6),
        encoding="gbk",
        settings=settings,
        prefer="proxy",
    )
    rows = _sina_rows(text)
    fields = rows.get(code.upper())
    if not fields:
        raise FetchError(NetKind.NOT_FOUND, "新浪没有返回该标的")
    return _sina_quote(fields, item)


# ---------------------------------------------------------------------------
# 场外基金 —— 东方财富天天基金
# ---------------------------------------------------------------------------
def _fundmobapi(item: Dict[str, Any], settings: Dict[str, Any]) -> Quote:
    code = item.get("code")
    if not code:
        raise FetchError(NetKind.NOT_FOUND, "该标的不支持基金净值查询")
    url = (
        "https://fundmobapi.eastmoney.com/FundMApi/FundBaseTypeInformation.ashx"
        f"?FCODE={code}&deviceid=1&plat=Android&product=EFund&version=6.2.8"
    )
    data = fetch_json_auto(
        url,
        headers=FUND_HEADERS,
        timeout=settings.get("timeout_seconds", 8),
        settings=settings,
        prefer="proxy",
    )
    row = data.get("Datas")
    if not row:
        raise FetchError(NetKind.NOT_FOUND, f"没有找到基金 {code}")
    nav = to_float(row.get("DWJZ"))
    if nav is None:
        raise FetchError(NetKind.BAD_DATA, "基金净值返回异常")
    pct = to_float(row.get("RZDF"))
    return Quote(
        nav,
        pct,
        "CNY",
        "fundmobapi",
        {"name": row.get("SHORTNAME"), "date": row.get("FSRQ"), "type": row.get("FTYPE")},
    )


def _fund_lsjz(item: Dict[str, Any], settings: Dict[str, Any]) -> Quote:
    code = item.get("code")
    url = (
        "https://api.fund.eastmoney.com/f10/lsjz"
        f"?fundCode={code}&pageIndex=1&pageSize=2"
    )
    data = fetch_json_auto(
        url,
        headers=FUND_HEADERS,
        timeout=settings.get("timeout_seconds", 8),
        settings=settings,
        prefer="proxy",
    )
    rows = ((data.get("Data") or {}).get("LSJZList")) or []
    if not rows:
        raise FetchError(NetKind.NOT_FOUND, f"没有找到基金 {code}")
    nav = to_float(rows[0].get("DWJZ"))
    prev_nav = to_float(rows[1].get("DWJZ")) if len(rows) > 1 else None
    if nav is None:
        raise FetchError(NetKind.BAD_DATA, "基金净值返回异常")
    pct = (nav - prev_nav) / prev_nav * 100 if prev_nav else None
    return Quote(
        nav,
        pct,
        "CNY",
        "fund_lsjz",
        {"name": item.get("label"), "date": rows[0].get("FSRQ")},
    )


# ---------------------------------------------------------------------------
# 数据源注册表
# ---------------------------------------------------------------------------
class Provider:
    def __init__(
        self,
        key: str,
        name: str,
        classes: Tuple[str, ...],
        probe_url: str,
        probe_headers: Optional[Dict[str, str]] = None,
        probe_encoding: str = "utf-8",
        fetch: Optional[Callable[[Dict[str, Any], Dict[str, Any]], Quote]] = None,
        fetch_many: Optional[Callable[[List[Dict[str, Any]], Dict[str, Any]], Dict[str, Quote]]] = None,
        market: str = "any",
        note: str = "",
        prefer: str = "",
    ):
        self.key = key
        self.name = name
        self.classes = classes
        self.probe_url = probe_url
        self.probe_headers = probe_headers
        self.probe_encoding = probe_encoding
        self.fetch = fetch
        self.fetch_many = fetch_many
        self.market = market
        self.note = note
        self.prefer = prefer

    def fetch_batch(
        self, items: List[Dict[str, Any]], settings: Dict[str, Any]
    ) -> Dict[str, Quote]:
        """批量取价。默认逐个调用 fetch，支持批量的数据源可以覆盖。"""
        if self.fetch_many is not None:
            return self.fetch_many(items, settings)
        out: Dict[str, Quote] = {}
        first_error: Optional[FetchError] = None
        for item in items:
            if self.fetch is None:
                continue
            try:
                out[item["id"]] = self.fetch(item, settings)
            except FetchError as exc:
                first_error = first_error or exc
            except Exception as exc:  # noqa: BLE001
                first_error = first_error or FetchError(NetKind.BAD_DATA, str(exc))
        if not out and first_error is not None:
            # 一个都没取到就把原因抛出去，引擎才知道是「网络不通」而不是「没这个标的」
            raise first_error
        return out

    def probe(self, settings: Dict[str, Any]) -> Dict[str, Any]:
        """轻量探测：只验证「能不能连上并拿到合法响应」。"""
        try:
            text = fetch_text_auto(
                self.probe_url,
                headers=self.probe_headers,
                timeout=min(float(settings.get("timeout_seconds", 8)), 6.0),
                encoding=self.probe_encoding,
                settings=settings,
                prefer=self.prefer,
            )
        except FetchError as exc:
            return {"key": self.key, "name": self.name, "status": exc.kind, "message": exc.message}
        except Exception as exc:  # noqa: BLE001
            return {
                "key": self.key,
                "name": self.name,
                "status": NetKind.BAD_DATA,
                "message": f"探测失败：{exc}",
            }
        if not text or not text.strip() or text.lstrip().startswith("<"):
            return {
                "key": self.key,
                "name": self.name,
                "status": NetKind.BAD_DATA,
                "message": "接口可达但返回空内容或网页",
            }
        return {"key": self.key, "name": self.name, "status": NetKind.OK, "message": "正常"}


PROVIDERS: Dict[str, Provider] = {}


def _reg(provider: Provider) -> None:
    PROVIDERS[provider.key] = provider


_reg(
    Provider(
        "binance_spot",
        "Binance 现货",
        ("crypto",),
        "https://api.binance.com/api/v3/ping",
        fetch=_binance("spot"),
        market="spot",
        note="国内直连通常被阻断",
        prefer="proxy",
    )
)
_reg(
    Provider(
        "binance_perp",
        "Binance U 本位合约",
        ("crypto",),
        "https://fapi.binance.com/fapi/v1/ping",
        fetch=_binance("perp"),
        market="perp",
        note="国内直连通常被阻断",
        prefer="proxy",
    )
)
_reg(
    Provider(
        "okx_spot",
        "OKX 现货",
        ("crypto",),
        "https://www.okx.com/api/v5/public/time",
        fetch=_okx("spot"),
        market="spot",
        prefer="proxy",
    )
)
_reg(
    Provider(
        "okx_perp",
        "OKX 永续合约",
        ("crypto",),
        "https://www.okx.com/api/v5/public/time",
        fetch=_okx("perp"),
        market="perp",
        prefer="proxy",
    )
)
_reg(
    Provider(
        "bybit_spot",
        "Bybit 现货",
        ("crypto",),
        "https://api.bybit.com/v5/market/time",
        fetch=_bybit("spot"),
        market="spot",
        prefer="proxy",
    )
)
_reg(
    Provider(
        "bybit_perp",
        "Bybit 永续合约",
        ("crypto",),
        "https://api.bybit.com/v5/market/time",
        fetch=_bybit("perp"),
        market="perp",
        prefer="proxy",
    )
)
_reg(
    Provider(
        "coingecko",
        "CoinGecko",
        ("crypto",),
        "https://api.coingecko.com/api/v3/ping",
        fetch=_coingecko,
        market="any",
        prefer="proxy",
        note="免费额度有限，只做兜底",
    )
)
_reg(
    Provider(
        "eastmoney",
        "东方财富",
        ("index", "stock", "fund"),
        "https://push2.eastmoney.com/api/qt/ulist.np/get?fields=f12,f13,f14&secids=1.000001",
        probe_headers=EM_HEADERS,
        fetch=_eastmoney,
        fetch_many=_eastmoney_many,
        prefer="proxy",
    )
)
_reg(
    Provider(
        "tencent",
        "腾讯财经",
        ("index", "stock", "fund", "gold"),
        "https://qt.gtimg.cn/q=sh000001",
        probe_headers={"Referer": "https://gu.qq.com/"},
        probe_encoding="gbk",
        fetch=_tencent,
        fetch_many=_tencent_many,
        prefer="proxy",
    )
)
_reg(
    Provider(
        "sina",
        "新浪财经",
        ("index", "stock", "fund", "gold"),
        "https://hq.sinajs.cn/list=sh000001",
        probe_headers=SINA_HEADERS,
        probe_encoding="gbk",
        fetch=_sina,
        fetch_many=_sina_many,
        prefer="proxy",
    )
)
_reg(
    Provider(
        "fundmobapi",
        "天天基金（场外净值）",
        ("fund",),
        "https://fundmobapi.eastmoney.com/FundMApi/FundBaseTypeInformation.ashx"
        "?FCODE=110022&deviceid=1&plat=Android&product=EFund&version=6.2.8",
        probe_headers=FUND_HEADERS,
        fetch=_fundmobapi,
        prefer="proxy",
    )
)
_reg(
    Provider(
        "fund_lsjz",
        "天天基金（历史净值）",
        ("fund",),
        "https://api.fund.eastmoney.com/f10/lsjz?fundCode=110022&pageIndex=1&pageSize=1",
        probe_headers=FUND_HEADERS,
        fetch=_fund_lsjz,
        prefer="proxy",
    )
)


def providers_for(item: Dict[str, Any], settings: Dict[str, Any]) -> List[str]:
    """返回某个标的按优先级排好的数据源列表。"""
    cls = item["cls"]
    override = (settings.get("provider_order") or {}).get(cls)
    if cls == "crypto":
        if item.get("peg"):
            base_order = ["coingecko"]
        else:
            market = settings.get("market_type", "perp")
            # USD 美元参考价不能替代 USDT 交易对，更不能冒充永续合约。
            base_order = [
                f"binance_{market}",
                f"okx_{market}",
                f"bybit_{market}",
            ]
    elif cls in ("index", "stock"):
        # 实测腾讯、新浪最稳；东方财富 push2 经常抽风，放最后兜底
        base_order = ["tencent", "sina", "eastmoney"]
    elif cls == "gold":
        base_order = ["sina", "tencent"]
    elif cls == "fund":
        base_order = (
            ["tencent", "sina", "eastmoney"]
            if item.get("kind") == "etf"
            else ["fundmobapi", "fund_lsjz"]
        )
    else:
        base_order = []

    if override:
        ordered = [p for p in override if p in base_order]
        ordered += [p for p in base_order if p not in ordered]
        base_order = ordered
    return [p for p in base_order if p in PROVIDERS]
