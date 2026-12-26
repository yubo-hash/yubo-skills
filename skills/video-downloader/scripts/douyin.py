"""读取公开作品页正常返回的作品详情。无需登录或复制浏览器凭据。"""


class DouyinError(Exception):
    pass


def _read_detail(aweme_id, timeout_ms=45000, headless=True):
    try:
        from playwright.sync_api import Error, TimeoutError, sync_playwright
    except ImportError as exc:
        raise DouyinError("请安装 playwright 并运行 python -m playwright install chromium") from exc

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=headless)
            try:
                page = browser.new_page(locale="zh-CN")
                page.route("**/*", lambda route: route.abort() if route.request.resource_type
                           in ("media", "image", "font") else route.continue_())
                with page.expect_response(
                    lambda r: "/aweme/v1/web/aweme/detail/" in r.url,
                    timeout=timeout_ms,
                ) as pending:
                    page.goto(f"https://www.douyin.com/video/{aweme_id}",
                              wait_until="domcontentloaded", timeout=timeout_ms)
                response = pending.value
                if not response.ok:
                    raise DouyinError(f"抖音作品页返回 HTTP {response.status}，请确认作品公开可访问")
                detail = response.json().get("aweme_detail")
            finally:
                browser.close()
    except TimeoutError as exc:
        raise DouyinError("抖音作品页未返回详情，请检查网络和作品可见性") from exc
    except (Error, ValueError) as exc:
        raise DouyinError("无法读取抖音作品页，请检查 Chromium 安装和作品可见性") from exc
    if not detail or str(detail.get("aweme_id")) != aweme_id:
        raise DouyinError("抖音未返回该作品的公开详情")
    if detail.get("images"):
        raise DouyinError("暂不支持抖音图集")
    return detail


def _pick_play_url(detail, quality="best"):
    """从 bit_rate 里挑播放地址。quality: best | 1080 | 720 | 原 play_addr"""
    video = detail.get("video") or {}
    bit_rate = video.get("bit_rate") or []
    cands = []
    for b in bit_rate:
        pa = b.get("play_addr") or {}
        urls = pa.get("url_list") or []
        if not urls:
            continue
        cands.append({
            "url": urls[0],
            "urls": urls,
            "bit_rate": b.get("bit_rate") or 0,
            "gear": b.get("gear_name") or "",
            "h265": bool(b.get("is_h265") or b.get("is_bytevc1")
                         or "h265" in (b.get("gear_name") or "").lower()),
            "w": b.get("play_addr", {}).get("width") or 0,
            "h": b.get("play_addr", {}).get("height") or 0,
        })
    cands.sort(key=lambda c: c["bit_rate"], reverse=True)

    if quality.isdigit():
        want = int(quality)
        for c in cands:
            if want in (c["w"], c["h"]) or str(want) in c["gear"]:
                return c
    if quality == "h264":
        cands = [c for c in cands if not c["h265"]]
    if cands:
        return cands[0]

    pa = video.get("play_addr") or {}
    urls = pa.get("url_list") or []
    if urls:
        return {"url": urls[0], "urls": urls, "bit_rate": 0, "gear": "play_addr",
                "w": pa.get("width") or 0, "h": pa.get("height") or 0}
    return None


def parse(aweme_id, quality="best", headless=True):
    aweme_id = str(aweme_id).strip()
    if not aweme_id.isdigit():
        raise DouyinError(f"无效的抖音作品 ID：{aweme_id}")
    detail = _read_detail(aweme_id, headless=headless)
    picked = _pick_play_url(detail, quality)
    if not picked:
        raise DouyinError("抖音返回的详情里没有可用播放地址（可能是图文作品或受限制）")

    author = detail.get("author") or {}
    video = detail.get("video") or {}
    cover = (video.get("cover") or {}).get("url_list") or []
    return {
        "platform": "douyin",
        "aweme_id": aweme_id,
        "title": detail.get("desc") or "",
        "author": author.get("nickname") or "",
        "duration": detail.get("duration") or 0,
        "cover": cover[0] if cover else "",
        "play_url": picked["url"],
        "play_urls": picked.get("urls") or [picked["url"]],
        "quality": picked.get("gear") or "",
        "height": picked.get("h") or 0,
        "bit_rate": picked.get("bit_rate") or 0,
        "formats": [
            {"gear": c["gear"], "bit_rate": c["bit_rate"], "height": c["h"], "url": c["url"]}
            for c in sorted(
                [{"gear": b.get("gear_name") or "", "bit_rate": b.get("bit_rate") or 0,
                  "h": (b.get("play_addr") or {}).get("height") or 0,
                  "url": ((b.get("play_addr") or {}).get("url_list") or [""])[0]}
                 for b in (video.get("bit_rate") or [])
                 if (b.get("play_addr") or {}).get("url_list")],
                key=lambda x: x["bit_rate"], reverse=True)
        ],
        "referer": f"https://www.douyin.com/video/{aweme_id}",
    }
