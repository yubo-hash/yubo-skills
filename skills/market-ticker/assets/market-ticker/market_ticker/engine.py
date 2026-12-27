"""行情引擎：多数据源故障转移、网络分类、结果缓存。

核心判定逻辑（对应「网络不支持要明说」这条要求）：
  - 某个标的的第一个数据源失败，不会立刻判定为不支持，会自动降级到下一个源；
  - 只有当某个标的的所有数据源都因为网络原因失败时，才判定为「当前网络不支持」；
  - 如果某一类资产（加密货币 / A股 / 黄金 / 基金）的所有数据源都不可达，
    引擎会给出整类的不可用结论，界面上直接写清楚原因和建议。
"""
from __future__ import annotations

import threading
import time
from concurrent.futures import ThreadPoolExecutor, wait
from typing import Any, Dict, List, Optional, Sequence

from . import catalog
from .providers import PROVIDERS, Provider, providers_for
from .util import KIND_LABEL, FetchError, NetKind, route_of

STATUS_OK = "ok"
STATUS_UNSUPPORTED = "unsupported"
STATUS_ERROR = "error"
STATUS_STALE = "stale"

#: 探测失败后多久不再重试这个数据源
PROVIDER_COOLDOWN = 30.0
#: 行情结果的缓存时间下限
QUOTE_MIN_TTL = 5.0
#: 一轮抓取的整体时限（秒）——网络不通时要尽快给出「不支持」的结论
FETCH_DEADLINE = 12.0


class QuoteResult:
    """一条自选标的的行情结果。"""

    __slots__ = (
        "id",
        "label",
        "cls",
        "status",
        "price",
        "change_pct",
        "currency",
        "source",
        "updated_at",
        "message",
        "attempts",
        "extra",
    )

    def __init__(self, **kwargs: Any):
        for key in self.__slots__:
            setattr(self, key, kwargs.get(key))

    def to_dict(self) -> Dict[str, Any]:
        return {key: getattr(self, key) for key in self.__slots__}


class Engine:
    def __init__(self, settings):
        self.settings = settings
        self._lock = threading.RLock()
        self._provider_status: Dict[str, Dict[str, Any]] = {}
        self._quote_cache: Dict[str, tuple] = {}
        self._pool = ThreadPoolExecutor(max_workers=8, thread_name_prefix="mt-fetch")

    # -- 数据源可用性 ----------------------------------------------------
    def _provider_state(self, key: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            return self._provider_status.get(key)

    def _mark_provider(self, key: str, status: str, message: str) -> None:
        with self._lock:
            self._provider_status[key] = {
                "status": status,
                "message": message,
                "checked_at": time.time(),
            }

    def _provider_usable(self, key: str) -> bool:
        state = self._provider_state(key)
        if not state:
            return True
        age = time.time() - state.get("checked_at", 0)
        return state["status"] not in (
            NetKind.BLOCKED, NetKind.UNREACHABLE, NetKind.RATE_LIMITED
        ) or age >= PROVIDER_COOLDOWN

    def probe(self, force: bool = False) -> Dict[str, Dict[str, Any]]:
        """探测全部数据源。"""
        keys = list(PROVIDERS.keys())
        settings = self.settings.all()

        def run(key: str) -> tuple:
            provider = PROVIDERS[key]
            result = provider.probe(settings)
            self._mark_provider(key, result["status"], result["message"])
            return key, result

        with ThreadPoolExecutor(max_workers=8, thread_name_prefix="mt-probe") as pool:
            list(pool.map(run, keys))
        return self.network_report()

    def network_report(self) -> Dict[str, Dict[str, Any]]:
        """按数据源 + 按资产类别汇总可用性。"""
        settings = self.settings.all()
        providers_state: Dict[str, Dict[str, Any]] = {}
        for key, provider in PROVIDERS.items():
            state = self._provider_state(key)
            if state is None:
                providers_state[key] = {
                    "key": key,
                    "name": provider.name,
                    "status": "unknown",
                    "label": "未探测",
                    "message": "",
                    "note": provider.note,
                    "route": route_of(provider.probe_url),
                }
            else:
                providers_state[key] = {
                    "key": key,
                    "name": provider.name,
                    "status": state["status"],
                    "label": KIND_LABEL.get(state["status"], state["status"]),
                    "message": state["message"],
                    "note": provider.note,
                    "route": route_of(provider.probe_url),
                    "checked_at": state.get("checked_at"),
                }

        classes: Dict[str, Dict[str, Any]] = {}
        for cls in catalog.CLASS_ORDER:
            members = [p for p in PROVIDERS.values() if cls in p.classes]
            if cls == "crypto":
                # 稳定币美元参考价和现货探测成功，不能说明合约线路可用。
                members = [p for p in members if p.market == settings.get("market_type", "perp")]
            reachable = [
                p.key
                for p in members
                if providers_state[p.key]["status"] == NetKind.OK
            ]
            blocked = [
                p.key
                for p in members
                if providers_state[p.key]["status"] in (NetKind.BLOCKED, NetKind.RATE_LIMITED)
            ]
            unreachable = [
                p.key
                for p in members
                if providers_state[p.key]["status"]
                == NetKind.UNREACHABLE
            ]
            unknown = [
                p.key
                for p in members
                if providers_state[p.key]["status"] == "unknown"
            ]
            if reachable:
                status = "ok"
                summary = f"{catalog.CLASS_LABELS[cls]}行情可用"
            elif unknown:
                # 还有数据源没试过，不能急着下「不支持」的结论
                status = "unknown"
                summary = f"{catalog.CLASS_LABELS[cls]}尚未探测"
            elif len(blocked) + len(unreachable) != len(members):
                status = "error"
                summary = f"{catalog.CLASS_LABELS[cls]}数据源返回异常"
            elif blocked and not unreachable:
                status = "blocked"
                summary = f"{catalog.CLASS_LABELS[cls]}接口被当前网络/地区限制访问"
            else:
                status = "unsupported"
                summary = f"当前网络不支持获取{catalog.CLASS_LABELS[cls]}行情"
            classes[cls] = {
                "cls": cls,
                "label": catalog.CLASS_LABELS[cls],
                "status": status,
                "summary": summary,
                "reachable": reachable,
                "blocked": blocked,
                "unreachable": unreachable,
                "unknown": unknown,
            }

        return {"providers": providers_state, "classes": classes}

    # -- 行情获取 --------------------------------------------------------
    def _fetch_items(
        self, items: List[Dict[str, Any]], settings: Dict[str, Any], force: bool = False
    ) -> Dict[str, QuoteResult]:
        """按数据源分组批量抓取，逐级降级。

        第 0 级用首选数据源一次性取回所有能取的标的，
        取不到的那些再走下一级数据源，直到所有备选都试完。
        """
        results: Dict[str, QuoteResult] = {}
        attempts: Dict[str, List[Dict[str, Any]]] = {i["id"]: [] for i in items}
        pending = {i["id"]: i for i in items}
        depth = 0
        deadline = time.time() + FETCH_DEADLINE

        while pending:
            if time.time() > deadline:
                for symbol_id, item in pending.items():
                    attempts[symbol_id].append(
                        {
                            "provider": "-",
                            "name": "本轮超时",
                            "status": NetKind.UNREACHABLE,
                            "message": f"超过 {int(FETCH_DEADLINE)} 秒还没拿到数据，停止继续尝试",
                        }
                    )
                    results[symbol_id] = self._failure_result(item, attempts[symbol_id])
                pending = {}
                break
            groups: Dict[str, List[Dict[str, Any]]] = {}
            next_pending: Dict[str, Dict[str, Any]] = {}
            for symbol_id, item in pending.items():
                chain = providers_for(item, settings)
                if depth >= len(chain):
                    results[symbol_id] = self._failure_result(item, attempts[symbol_id])
                    continue
                provider_key = chain[depth]
                if not force and not self._provider_usable(provider_key):
                    state = self._provider_state(provider_key) or {}
                    attempts[symbol_id].append(
                        {
                            "provider": provider_key,
                            "name": PROVIDERS[provider_key].name,
                            "status": state.get("status", "unknown"),
                            "message": f"{state.get('message', '')}（刚刚失败，暂时跳过）",
                        }
                    )
                    # 冷却中的数据源直接跳到下一个备选
                    next_pending[symbol_id] = item
                    continue
                groups.setdefault(provider_key, []).append(item)

            # 互不依赖的数据源同时取价，避免币价超时拖累同一张卡片里的黄金。
            jobs = {}
            for provider_key, group in groups.items():
                provider = PROVIDERS[provider_key]
                batches = [group] if provider.fetch_many else [[item] for item in group]
                for batch in batches:
                    job = self._pool.submit(provider.fetch_batch, batch, settings)
                    jobs[job] = provider, batch
            if jobs:
                wait(jobs, timeout=max(0.0, deadline - time.time()))
            for job, (provider, group) in jobs.items():
                provider_key = provider.key
                group_error: Optional[Dict[str, Any]] = None
                try:
                    if not job.done():
                        job.cancel()
                        raise FetchError(NetKind.UNREACHABLE, "本轮取价超时")
                    quotes = job.result()
                except FetchError as exc:
                    self._mark_provider(provider_key, exc.kind, exc.message)
                    group_error = {
                        "provider": provider_key,
                        "name": provider.name,
                        "status": exc.kind,
                        "message": exc.message,
                    }
                    quotes = {}
                except Exception as exc:  # noqa: BLE001
                    self._mark_provider(provider_key, NetKind.BAD_DATA, str(exc))
                    group_error = {
                        "provider": provider_key,
                        "name": provider.name,
                        "status": NetKind.BAD_DATA,
                        "message": str(exc),
                    }
                    quotes = {}

                for item in group:
                    quote = quotes.get(item["id"])
                    if quote is not None:
                        self._mark_provider(provider_key, NetKind.OK, "正常")
                        attempts[item["id"]].append(
                            {
                                "provider": provider_key,
                                "name": provider.name,
                                "status": "ok",
                                "message": "成功",
                            }
                        )
                        results[item["id"]] = self._ok_result(item, quote, attempts[item["id"]])
                        continue
                    if group_error is not None:
                        # 整组请求都失败了，原因就是 group_error，不要再补一条 not_found
                        attempts[item["id"]].append(dict(group_error))
                    else:
                        attempts[item["id"]].append(
                            {
                                "provider": provider_key,
                                "name": provider.name,
                                "status": "not_found",
                                "message": "该数据源没有返回这个标的",
                            }
                        )
                    next_pending[item["id"]] = item

            pending = next_pending
            depth += 1

        for symbol_id, item in pending.items():
            results.setdefault(symbol_id, self._failure_result(item, attempts[symbol_id]))
        return results

    def _ok_result(
        self, item: Dict[str, Any], quote, attempts: List[Dict[str, Any]]
    ) -> QuoteResult:
        return QuoteResult(
            id=item["id"],
            label=item["label"],
            cls=item["cls"],
            status=STATUS_OK,
            price=quote.price,
            change_pct=quote.change_pct,
            currency=quote.currency,
            source=quote.source,
            updated_at=time.time(),
            message="",
            attempts=attempts,
            extra=quote.extra,
        )

    def _failure_result(
        self, item: Dict[str, Any], attempts: List[Dict[str, Any]]
    ) -> QuoteResult:
        """所有数据源都失败了——判断是「网络不支持」还是「数据本身有问题」。"""
        network_failures = [
            a
            for a in attempts
            if a["status"] in (NetKind.UNREACHABLE, NetKind.BLOCKED, NetKind.RATE_LIMITED)
        ]
        detail = "；".join(
            f"{a['name']}：{a['message']}" for a in attempts if a.get("message")
        )
        if attempts and len(network_failures) == len(attempts):
            status = STATUS_UNSUPPORTED
            message = f"当前网络无法获取该标的行情。{detail}"
        elif not attempts:
            status = STATUS_UNSUPPORTED
            message = "当前网络不支持获取该标的行情（没有可用的数据源）。"
        else:
            status = STATUS_ERROR
            message = f"数据获取失败。{detail}" if detail else "数据获取失败。"
        return QuoteResult(
            id=item["id"],
            label=item["label"],
            cls=item["cls"],
            status=status,
            price=None,
            change_pct=None,
            currency="",
            source="",
            updated_at=time.time(),
            message=message,
            attempts=attempts,
            extra={},
        )

    def get_quotes(
        self, ids: Optional[Sequence[str]] = None, force: bool = False
    ) -> List[QuoteResult]:
        """并发获取行情。ids 为空时取当前自选列表。"""
        target_ids = list(ids) if ids else self.settings.watchlist()
        items = [catalog.BY_ID[i] for i in target_ids if i in catalog.BY_ID]
        if not items:
            return []

        ttl = max(float(self.settings.get("refresh_seconds", 30)), QUOTE_MIN_TTL)
        settings = self.settings.all()
        signatures = {
            item["id"]: (settings.get("proxy_mode"), settings.get("proxy"),
                         tuple(providers_for(item, settings)))
            for item in items
        }
        results: List[QuoteResult] = []
        to_fetch: List[Dict[str, Any]] = []
        with self._lock:
            for item in items:
                signature, cached = self._quote_cache.get(item["id"], (None, None))
                if (
                    not force
                    and signature == signatures[item["id"]]
                    and cached
                    and cached.status == STATUS_OK
                    and time.time() - (cached.updated_at or 0) < ttl
                ):
                    results.append(cached)
                else:
                    to_fetch.append(item)

        if to_fetch:
            fetched = self._fetch_items(to_fetch, settings, force)
            for item in to_fetch:
                result = fetched.get(item["id"])
                if result is not None:
                    with self._lock:
                        self._quote_cache[item["id"]] = signatures[item["id"]], result
                    results.append(result)

        order = {item_id: idx for idx, item_id in enumerate(target_ids)}
        results.sort(key=lambda r: order.get(r.id, 999))
        return results

    def close(self) -> None:
        self._pool.shutdown(wait=False)
