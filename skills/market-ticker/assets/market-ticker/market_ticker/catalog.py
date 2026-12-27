"""标的目录：加密货币、A 股、贵金属、基金的可选清单。

每个条目都带若干「别名」，方便用户用口语化的词直接添加自选：
比如输入「茅台」「600519」「ETH」「以太坊」「黄金」都能命中。
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

CLASS_LABELS = {
    "crypto": "加密货币",
    "stock": "A 股个股",
    "index": "A 股指数",
    "gold": "贵金属 / 外汇",
    "fund": "基金 / ETF",
}

CLASS_ORDER = ["crypto", "index", "stock", "gold", "fund"]

# --------------------------------------------------------------------------
# 加密货币：默认按 U 本位永续合约报价，可在设置里切成现货
# --------------------------------------------------------------------------
_CRYPTO_PAIRS = [
    ("ETH", "USDT", "ethereum", ["eth", "以太坊"]),
    ("BTC", "USDT", "bitcoin", ["btc", "比特币"]),
    ("SOL", "USDT", "solana", ["sol", "索拉纳"]),
    ("BNB", "USDT", "binancecoin", ["bnb", "币安币"]),
    ("XRP", "USDT", "ripple", ["xrp", "瑞波"]),
    ("DOGE", "USDT", "dogecoin", ["doge", "狗币"]),
    ("TON", "USDT", "the-open-network", ["ton"]),
    ("ADA", "USDT", "cardano", ["ada", "艾奥尼"]),
    ("AVAX", "USDT", "avalanche-2", ["avax"]),
    ("LINK", "USDT", "chainlink", ["link", "链上"]),
    ("DOT", "USDT", "polkadot", ["dot", "波卡"]),
    ("LTC", "USDT", "litecoin", ["ltc", "莱特币"]),
    ("TRX", "USDT", "tron", ["trx", "波场"]),
    ("NEAR", "USDT", "near", ["near"]),
    ("APT", "USDT", "aptos", ["apt"]),
    ("ARB", "USDT", "arbitrum", ["arb"]),
    ("OP", "USDT", "optimism", ["op"]),
    ("SUI", "USDT", "sui", ["sui"]),
    ("PEPE", "USDT", "pepe", ["pepe", "佩佩"]),
    ("SHIB", "USDT", "shiba-inu", ["shib", "柴犬"]),
    ("WIF", "USDT", "dogwifcoin", ["wif"]),
    ("BONK", "USDT", "bonk", ["bonk"]),
    ("ATOM", "USDT", "cosmos", ["atom", "原子"]),
    ("FIL", "USDT", "filecoin", ["fil"]),
    ("ICP", "USDT", "internet-computer", ["icp"]),
    ("INJ", "USDT", "injective-protocol", ["inj"]),
    ("RENDER", "USDT", "render-token", ["render"]),
    ("TAO", "USDT", "bittensor", ["tao"]),
    ("SEI", "USDT", "sei-network", ["sei"]),
    ("TIA", "USDT", "celestia", ["tia"]),
    ("FET", "USDT", "artificial-superintelligence-alliance", ["fet"]),
    ("IMX", "USDT", "immutable-x", ["imx"]),
    ("GRT", "USDT", "the-graph", ["grt"]),
    ("SAND", "USDT", "the-sandbox", ["sand"]),
    ("MANA", "USDT", "decentraland", ["mana"]),
    ("AXS", "USDT", "axie-infinity", ["axs"]),
    ("GALA", "USDT", "gala", ["gala"]),
    ("EOS", "USDT", "eos", ["eos"]),
    ("XTZ", "USDT", "tezos", ["xtz"]),
    ("THETA", "USDT", "theta-token", ["theta"]),
    ("AAVE", "USDT", "aave", ["aave"]),
    ("UNI", "USDT", "uniswap", ["uni", "uniswap"]),
    ("CRV", "USDT", "curve-dao-token", ["crv"]),
]

#: 稳定币本身（锚定美元），走 CoinGecko
_CRYPTO_PEG = [
    ("USDT", "USDT", "tether", ["usdt", "泰达", " tether"]),
    ("USDC", "USD", "usd-coin", ["usdc", "美元币"]),
    ("DAI", "USD", "dai", ["dai"]),
    ("FDUSD", "USD", "first-digital-usd", ["fdusd"]),
]

# --------------------------------------------------------------------------
# A 股指数
# --------------------------------------------------------------------------
_INDICES = [
    ("sh000001", "1.000001", "上证指数", ["上证", "沪指", "000001"]),
    ("sz399001", "0.399001", "深证成指", ["深成指", "深证", "399001"]),
    ("sz399006", "0.399006", "创业板指", ["创业板", "399006"]),
    ("sh000688", "1.000688", "科创50", ["科创板", "000688"]),
    ("sh000300", "1.000300", "沪深300", ["300", "沪深300指数"]),
    ("sh000905", "1.000905", "中证500", ["500"]),
    ("sh000016", "1.000016", "上证50", ["50"]),
    ("sh000852", "1.000852", "中证1000", ["1000"]),
    ("bj899050", "0.899050", "北证50", ["北交所"]),
    ("sh000922", "1.000922", "中证红利", ["红利"]),
]

# --------------------------------------------------------------------------
# A 股个股
# --------------------------------------------------------------------------
_STOCKS = [
    ("sh600519", "1.600519", "贵州茅台", ["茅台", "600519"]),
    ("sz300750", "0.300750", "宁德时代", ["宁德", "300750"]),
    ("sz002594", "0.002594", "比亚迪", ["002594"]),
    ("sh601318", "1.601318", "中国平安", ["平安", "601318"]),
    ("sh600036", "1.600036", "招商银行", ["招行", "600036"]),
    ("sz000858", "0.000858", "五粮液", ["000858"]),
    ("sz000333", "0.000333", "美的集团", ["美的", "000333"]),
    ("sh600900", "1.600900", "长江电力", ["长电", "600900"]),
    ("sh601398", "1.601398", "工商银行", ["工行", "601398"]),
    ("sh600030", "1.600030", "中信证券", ["600030"]),
    ("sz002415", "0.002415", "海康威视", ["海康", "002415"]),
    ("sh601012", "1.601012", "隆基绿能", ["隆基", "601012"]),
    ("sz002475", "0.002475", "立讯精密", ["立讯", "002475"]),
    ("sh603259", "1.603259", "药明康德", ["药明", "603259"]),
    ("sh601888", "1.601888", "中国中免", ["中免", "601888"]),
    ("sz000725", "0.000725", "京东方A", ["京东方", "000725"]),
    ("sh600309", "1.600309", "万华化学", ["万华", "600309"]),
    ("sh600031", "1.600031", "三一重工", ["三一", "600031"]),
    ("sh601899", "1.601899", "紫金矿业", ["紫金", "601899"]),
    ("sh601888x", None, "", []),  # 占位会被过滤
]

# --------------------------------------------------------------------------
# 贵金属 / 外汇（新浪外盘代码）
# --------------------------------------------------------------------------
_GOLDS = [
    ("hf_XAU", "hf", "伦敦金（现货）", ["现货黄金", "黄金", "xau", "国际金"]),
    ("gds_AU9999", "gds", "沪金99", ["沪金", "au9999", "上海金"]),
    ("hf_XAG", "hf", "伦敦银（现货）", ["现货白银", "白银", "xag"]),
    ("hf_GC", "hf", "纽约黄金", ["comex黄金", "纽约金", "gc"]),
    ("hf_SI", "hf", "纽约白银", ["comex白银", "si"]),
    ("DINIW", "diniw", "美元指数", ["美元指数", "dxy"]),
]

# --------------------------------------------------------------------------
# 基金：场内 ETF（实时价）+ 场外基金（每日净值）
# --------------------------------------------------------------------------
_FUND_ETF = [
    ("510300", "sh510300", "1.510300", "沪深300ETF", ["沪深300etf", "300etf"]),
    ("510500", "sh510500", "1.510500", "中证500ETF", ["500etf"]),
    ("159915", "sz159915", "0.159915", "创业板ETF", ["创业板etf"]),
    ("588000", "sh588000", "1.588000", "科创50ETF", ["科创50etf"]),
    ("512880", "sh512880", "1.512880", "证券ETF", ["券商etf"]),
    ("512170", "sh512170", "1.512170", "医疗ETF", ["医疗etf"]),
    ("515790", "sh515790", "1.515790", "光伏ETF", ["光伏etf"]),
    ("516160", "sh516160", "1.516160", "新能源ETF", ["新能源etf"]),
    ("518880", "sh518880", "1.518880", "黄金ETF", ["黄金etf"]),
    ("513500", "sh513500", "1.513500", "标普500ETF", ["标普500etf", "美股etf"]),
    ("159941", "sz159941", "0.159941", "纳指ETF", ["纳指etf", "纳斯达克etf"]),
    ("511990", "sh511990", "1.511990", "华宝添益", ["货币etf", "余额宝"]),
]

_FUND_OTC = [
    ("110022", "易方达消费行业", ["易方达消费", "110022"]),
    ("005827", "易方达蓝筹精选", ["蓝筹精选", "005827"]),
    ("161725", "招商中证白酒", ["白酒", "161725"]),
    ("110011", "易方达优质精选", ["110011"]),
    ("163402", "兴全趋势投资", ["兴全", "163402"]),
    ("000001", "华夏成长混合", ["华夏成长", "000001"]),
    ("003096", "中欧医疗健康", ["中欧医疗", "003096"]),
    ("001594", "天弘中证银行", ["银行指数基金", "001594"]),
    ("260108", "景顺长城新兴成长", ["景顺", "260108"]),
    ("320007", "诺安成长混合", ["诺安", "320007"]),
]


def _build() -> List[Dict[str, Any]]:
    items: List[Dict[str, Any]] = []

    for base, quote, cg, alias in _CRYPTO_PAIRS:
        items.append(
            {
                "id": f"crypto.{base.lower()}.{quote.lower()}",
                "cls": "crypto",
                "label": f"{base}/{quote}",
                "base": base,
                "quote": quote,
                "coingecko": cg,
                "aliases": alias + [base + quote, base + "-" + quote],
            }
        )
    for base, quote, cg, alias in _CRYPTO_PEG:
        items.append(
            {
                "id": f"crypto.{base.lower()}.peg",
                "cls": "crypto",
                "label": base,
                "base": base,
                "quote": quote,
                "coingecko": cg,
                "peg": True,
                "aliases": alias,
            }
        )
    for code, secid, label, alias in _INDICES:
        if not label:
            continue
        items.append(
            {
                "id": f"index.{code}",
                "cls": "index",
                "label": label,
                "code": code,
                "qcode": code,
                "secid": secid,
                "aliases": alias,
            }
        )
    for code, secid, label, alias in _STOCKS:
        if not label:
            continue
        items.append(
            {
                "id": f"stock.{code}",
                "cls": "stock",
                "label": label,
                "code": code,
                "qcode": code,
                "secid": secid,
                "aliases": alias,
            }
        )
    for code, kind, label, alias in _GOLDS:
        items.append(
            {
                "id": f"gold.{code.lower().replace('_', '.')}",
                "cls": "gold",
                "label": label,
                "code": code,
                "qcode": code,
                "sina_kind": kind,
                "aliases": alias,
            }
        )
    for code, qcode, secid, label, alias in _FUND_ETF:
        items.append(
            {
                "id": f"fund.etf.{code}",
                "cls": "fund",
                "label": label,
                "code": code,
                "qcode": qcode,
                "secid": secid,
                "kind": "etf",
                "aliases": alias,
            }
        )
    for code, label, alias in _FUND_OTC:
        items.append(
            {
                "id": f"fund.otc.{code}",
                "cls": "fund",
                "label": label,
                "code": code,
                "kind": "otc",
                "aliases": alias,
            }
        )
    return items


CATALOG: List[Dict[str, Any]] = _build()
BY_ID: Dict[str, Dict[str, Any]] = {item["id"]: item for item in CATALOG}


def _norm(text: str) -> str:
    return "".join(text.lower().split())


_SEARCH_INDEX: List[tuple] = []
for _item in CATALOG:
    _keys = [
        _item["id"],
        _item["label"],
        _item.get("code", ""),
        _item.get("base", ""),
    ]
    _keys.extend(_item.get("aliases", []))
    _SEARCH_INDEX.append((_item, [_norm(k) for k in _keys if k]))


def search(query: str, cls: Optional[str] = None, limit: int = 20) -> List[Dict[str, Any]]:
    """模糊搜索标的。空查询返回全部（可按类别过滤）。"""
    q = _norm(query or "")
    exact: List[Dict[str, Any]] = []
    results: List[Dict[str, Any]] = []
    for item, keys in _SEARCH_INDEX:
        if cls and item["cls"] != cls:
            continue
        if q in keys:
            exact.append(item)
        elif not q or any(q in key for key in keys):
            results.append(item)
    return (exact + results)[:max(0, limit)]


def resolve(query: str) -> Optional[Dict[str, Any]]:
    """把用户输入解析成唯一标的。解析不了返回 None。"""
    q = _norm(query or "")
    if not q:
        return None
    if q in BY_ID:
        return BY_ID[q]
    exact = [item for item, keys in _SEARCH_INDEX if q in keys]
    if len(exact) == 1:
        return exact[0]
    if exact:
        # 完全同名的多个标的：优先加密货币这种最常见的场景
        for preferred in ("crypto", "index", "stock", "fund", "gold"):
            same = [i for i in exact if i["cls"] == preferred]
            if len(same) == 1:
                return same[0]
        return exact[0]
    partial = search(query, limit=2)
    return partial[0] if len(partial) == 1 else None


def by_class(cls: str) -> List[Dict[str, Any]]:
    return [item for item in CATALOG if item["cls"] == cls]
