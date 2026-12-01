"""
抖音解析：用 Playwright 打开作品页，抓取页面自身发出的
aweme/v1/web/aweme/detail 请求（含平台生成的 a_bogus 签名与 cookie），
再用普通 HTTP 重放该请求拿 JSON。

为什么必须借浏览器：
  抖音 web 接口要求 a_bogus 签名 + uifid/webid/fp 指纹 + version_code=190500 等参数，
  直接构造会被 ArgusSecurityPlugin 拦成 403（实测 "Signature Not Found"）。
  上游 yt-dlp 的 DouyinIE 同样受阻（其源码里 a_bogus 签名仍是 TODO，未实现），
  f2 0.0.1.7 与 master 版实测均 403。因此由浏览器生成签名最稳。

实测要点：
  - 重放时不要设置 Accept-Encoding（或用 deflate/zstd），服务器会直接回明文 JSON；
    若声明 br，requests 不会自动解 brotli，会拿到乱码。
  - 该接口的签名与具体作品绑定（a_bogus/fp/webid/uifid 每次都变），不能跨作品复用。
"""

import json

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/142.0.0.0 Safari/537.36")

BASE_HEADERS = {
    "User-Agent": UA,
    "Accept": "application/json, text/plain, */*",
    "sec-ch-ua": '"Chromium";v="142", "Not?A_Brand";v="24", "Google Chrome";v="142"',
    "sec-ch-ua-mobile": "?0",
    "sec-ch-ua-platform": '"Windows"',
    "Sec-Fetch-Dest": "empty",
    "Sec-Fetch-Mode": "cors",
    "Sec-Fetch-Site": "same-origin",
}


class DouyinError(Exception):
    pass


def _capture_with_browser(aweme_id, timeout_ms=45000, wait_ms=7000, headless=True):
    """开一次浏览器，让页面自己发出 detail 请求，捕获其 URL 与 cookie。"""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as e:
        raise DouyinError(
            "缺少 playwright，请先安装：pip install playwright && python -m playwright install chromium"
        ) from e

    captured = {}
    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=headless,
            args=["--disable-blink-features=AutomationControlled"],
        )
        try:
            ctx = browser.new_context(user_agent=UA, locale="zh-CN")
            page = ctx.new_page()

            def on_response(resp):
                if "aweme/v1/web/aweme/detail" in resp.url and "url" not in captured:
                    captured["url"] = resp.url
                    try:
                        captured["body"] = resp.text()
                    except Exception:
                        captured["body"] = None

            page.on("response", on_response)
            page.goto(f"https://www.douyin.com/video/{aweme_id}",
                      wait_until="domcontentloaded", timeout=timeout_ms)
            page.wait_for_timeout(wait_ms)
            captured["cookies"] = {c["name"]: c["value"] for c in ctx.cookies() if c["name"]}
            captured["title"] = page.title()
        finally:
            browser.close()

    if "url" not in captured:
        raise DouyinError(
            f"抖音作品 {aweme_id} 未产生 detail 请求（作品可能已删除、设为私密或需要登录）"
        )
    return captured


def _replay(url, cookies, aweme_id):
    """用捕获到的签名 + cookie 重放请求，返回 aweme_detail 字典。"""
    import requests

    headers = dict(BASE_HEADERS)
    headers["Referer"] = f"https://www.douyin.com/video/{aweme_id}"
    r = requests.get(url, headers=headers, timeout=25, cookies=cookies)
    if r.status_code != 200:
        raise DouyinError(f"抖音接口返回 HTTP {r.status_code}（签名可能已过期或被风控）")
    try:
        j = r.json()
    except Exception:
        # 声明 br 时服务器可能压缩而 requests 不解
        raise DouyinError("抖音接口返回非 JSON（编码层问题），请检查响应头 Accept-Encoding")
    detail = j.get("aweme_detail")
    if not detail:
        raise DouyinError(f"抖音接口未返回作品详情，status_msg={j.get('status_msg')}")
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
            "quality_type": b.get("quality_type"),
            "w": b.get("play_addr", {}).get("width") or 0,
            "h": b.get("play_addr", {}).get("height") or 0,
        })
    cands.sort(key=lambda c: c["bit_rate"], reverse=True)

    if quality in ("best", "max"):
        if cands:
            return cands[0]
    elif quality.isdigit():
        want = int(quality)
        for c in cands:
            if c.get("h") == want or str(want) in c.get("gear", ""):
                return c

    pa = video.get("play_addr") or {}
    urls = pa.get("url_list") or []
    if urls:
        return {"url": urls[0], "urls": urls, "bit_rate": 0, "gear": "play_addr",
                "quality_type": None, "w": 0, "h": 0}
    return None


def parse(aweme_id, quality="best", headless=True, use_browser_body=True):
    """解析抖音作品，返回 dict：
    {title, author, duration, cover, play_url, play_urls, formats, aweme_id}
    """
    aweme_id = str(aweme_id).strip()
    if not aweme_id.isdigit():
        raise DouyinError(f"无效的抖音作品 ID：{aweme_id}")

    cap = _capture_with_browser(aweme_id, headless=headless)

    detail = None
    if use_browser_body and cap.get("body"):
        try:
            j = json.loads(cap["body"])
            if j.get("aweme_detail"):
                detail = j["aweme_detail"]
        except Exception:
            detail = None
    if detail is None:
        detail = _replay(cap["url"], cap.get("cookies") or {}, aweme_id)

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
