"""
快手解析：请求作品页 HTML，正则取出 window.__APOLLO_STATE__，
从中定位 VisionVideoDetailPhoto，读取 photoUrl / photoH265Url 与多清晰度清单。

实测要点：
- 快手作品页是 SSR 的，__APOLLO_STATE__ 里直接带播放地址，**不需要 cookie、不需要浏览器**。
- 短链 v.kuaishou.com/xxx 302 -> www.kuaishou.com/short-video/<id>?...
  必须只跟第一跳：第二跳会指向 kph1tf76.m.chenzhongtech.com（CDN），跟到底拿不到页面。
- 若落地页只有 VisionVideoDetail 而没有 VisionVideoDetailPhoto，说明该作品已下架/失效，
  不是解析失败，应直接报「作品不可用」。
"""

import json
import re
from urllib.parse import parse_qs, urlparse

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/142.0.0.0 Safari/537.36")

APOLLO_RE = re.compile(r"window\.__APOLLO_STATE__\s*=\s*(\{.*?\});", re.S)


class KuaishouError(Exception):
    pass


def _apollo_state(html):
    m = APOLLO_RE.search(html)
    if not m:
        return None
    raw = m.group(1)
    try:
        return json.loads(raw)
    except Exception:
        try:
            import json_repair
            return json_repair.loads(raw)
        except Exception:
            return None


def _collect_photo(client, photo_id):
    """从 defaultClient 里找出作品节点与多清晰度信息。"""
    photo_key = None
    for k, v in client.items():
        if (isinstance(v, dict) and v.get("__typename") == "VisionVideoDetailPhoto"
                and str(v.get("id") or k.split(":")[-1]) == photo_id):
            photo_key = k
            break
    if photo_key is None:
        return None, []

    photo = client[photo_key]
    cands = []

    # 单文件（直接可下）
    if photo.get("photoH265Url"):
        cands.append({"url": photo["photoH265Url"], "codec": "hevc", "bit_rate": 0,
                      "height": 0, "gear": "photoH265Url"})
    if photo.get("photoUrl"):
        cands.append({"url": photo["photoUrl"], "codec": "h264", "bit_rate": 0,
                      "height": 0, "gear": "photoUrl"})

    # 多清晰度（DASH 自适应）
    vr = photo.get("videoResource")
    if isinstance(vr, dict):
        j = vr.get("json") or {}
        for codec in ("h264", "hevc"):
            block = j.get(codec) or {}
            for aset in block.get("adaptationSet") or []:
                if not isinstance(aset, dict):
                    continue
                for rep in aset.get("representation") or []:
                    if not isinstance(rep, dict) or not rep.get("url"):
                        continue
                    cands.append({
                        "url": rep["url"],
                        "codec": codec,
                        "bit_rate": rep.get("maxBitrate") or 0,
                        "height": rep.get("height") or 0,
                        "width": rep.get("width") or 0,
                        "gear": rep.get("qualityLabel") or codec,
                    })

    # 排序：hevc 优先（体积更小），其次码率、分辨率
    codec_pri = {"hevc": 2, "h264": 1}
    cands.sort(key=lambda c: (codec_pri.get(c["codec"], 0), c.get("bit_rate") or 0,
                              (c.get("height") or 0) * (c.get("width") or 0)), reverse=True)
    return photo, cands


def _find_cover(client, photo):
    for k, v in client.items():
        if isinstance(v, dict) and v.get("__typename") in ("VisionVideoDetailPhoto", "VisionVideoDetail"):
            for key in ("coverUrl", "posterUrl"):
                if v.get(key):
                    return v[key]
    if photo:
        for key in ("coverUrl", "posterUrl"):
            if photo.get(key):
                return photo[key]
    return ""


def _fetch_state(page_url, timeout=25, retries=3):
    """抓取作品页并解析 __APOLLO_STATE__。

    实测：桌面 Chrome UA 稳定拿到状态树；移动端 UA 返回的是另一套页面（无该字段），
    因此固定用桌面 UA。偶发拿不到时按间隔重试。
    """
    import requests
    import time

    last_err = None
    for attempt in range(retries):
        s = requests.Session()
        s.headers.update({
            "User-Agent": UA,
            "Referer": "https://v.kuaishou.com/",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9",
        })
        try:
            r = s.get(page_url, timeout=timeout, allow_redirects=True)
            state = _apollo_state(r.text)
            if state and state.get("defaultClient"):
                return state, r.text
            last_err = f"页面未包含 __APOLLO_STATE__（HTTP {r.status_code}，{len(r.text)} 字节）"
        except Exception as e:
            last_err = f"{type(e).__name__}: {e}"
        if attempt < retries - 1:
            time.sleep(1.5 * (attempt + 1))
    raise KuaishouError(f"快手页面请求失败（重试 {retries} 次）：{last_err}")


def parse(photo_id, page_url=None, quality="best", timeout=25, retries=3, author_id=None):
    """解析快手作品，返回 dict（同 douyin.parse 的结构）。

    page_url / author_id：作品页地址与作者 ID。
    实测两者都必须齐备——缺 authorId 时服务端返回简化页面，解析不出播放地址。
    """
    if not photo_id:
        raise KuaishouError("未提供快手作品 ID")

    if page_url is None:
        page_url = f"https://www.kuaishou.com/short-video/{photo_id}"

    # 从 page_url 补 author_id
    if not author_id:
        q = parse_qs(urlparse(page_url).query)
        for k in ("authorId", "author_id", "userId"):
            if q.get(k):
                author_id = q[k][0]
                break

    # 缺 author_id 时尝试在页面里找（short-video 链接通常带在查询串里）
    if not author_id:
        m = re.search(r"authorId=([A-Za-z0-9_-]{6,})", page_url)
        if m:
            author_id = m.group(1)

    if not author_id:
        raise KuaishouError(
            "缺少快手作者 ID（authorId）：该链接未携带作者信息，"
            "请改用 App「分享 → 复制链接」得到的完整短链，或直接提供含 authorId 的链接")

    state, _html = _fetch_state(page_url, timeout=timeout, retries=retries)
    client = state.get("defaultClient") or {}
    photo, cands = _collect_photo(client, photo_id)
    if photo is None:
        typename = {v.get("__typename") for v in client.values()
                    if isinstance(v, dict) and v.get("__typename")}
        if "VisionVideoDetail" in typename:
            raise KuaishouError(
                "该快手作品已失效或不可访问（页面无作品节点，通常是作品被删除、设为私密或已过期）")
        raise KuaishouError("快手页面结构异常：未找到作品节点")

    if not cands:
        raise KuaishouError("快手作品节点中没有播放地址")

    picked = cands[0]
    if quality.isdigit():
        want = int(quality)
        for c in cands:
            if want in (c.get("height"), c.get("width")):
                picked = c
                break
    elif quality == "h264":
        for c in cands:
            if c["codec"] == "h264":
                picked = c
                break

    title = (photo.get("caption") or "").strip()
    author = ""
    for k, v in client.items():
        if isinstance(v, dict) and v.get("__typename") == "VisionVideoDetailAuthor":
            author = v.get("name") or v.get("userName") or ""
            break

    return {
        "platform": "kuaishou",
        "photo_id": photo_id,
        "title": title,
        "author": author,
        "duration": photo.get("duration") or 0,
        "cover": _find_cover(client, photo),
        "play_url": picked["url"],
        "play_urls": [picked["url"]],
        "codec": picked["codec"],
        "quality": picked.get("gear") or "",
        "height": picked.get("height") or 0,
        "bit_rate": picked.get("bit_rate") or 0,
        "formats": [
            {"gear": c["gear"], "bit_rate": c.get("bit_rate", 0),
             "height": c.get("height", 0), "codec": c["codec"], "url": c["url"]}
            for c in cands
        ],
        "referer": "https://www.kuaishou.com/",
    }
