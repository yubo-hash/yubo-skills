"""
链接解析：把任意分享文案里的链接识别出来、展开短链、判定平台。

实测结论（本机 2026-12-01）：
- 抖音分享短链 v.douyin.com/xxx  302 -> www.iesdouyin.com/share/video/<aweme_id>/...
- 快手分享短链 v.kuaishou.com/xxx 302 -> www.kuaishou.com/short-video/<photo_id>?...
  注意：快手短链二次跳转会落到 kph1tf76.m.chenzhongtech.com（CDN），必须只跟第一跳。
"""

import re
from urllib.parse import urlparse, parse_qs

# 从整段分享文案里抽链接（抖音/快手文案里常混着中文、表情、序号）
URL_RE = re.compile(r"https?://[^\s一-鿿，。！？、；：\"'<>（）()【】\[\]]+", re.I)

# 平台短链域名
DOUYIN_SHORT = ("v.douyin.com",)
KUAISHOU_SHORT = ("v.kuaishou.com",)

# 平台主域名
DOUYIN_HOSTS = ("douyin.com", "iesdouyin.com")
KUAISHOU_HOSTS = ("kuaishou.com", "chenzhongtech.com", "kuaishou.cn")

# 已知分享短链 host 前缀（用于判断「是否短链」）
SHORT_HOSTS = DOUYIN_SHORT + KUAISHOU_SHORT


def extract_urls(text):
    """从分享文案中抽取所有候选链接，去重保序。"""
    out = []
    for m in URL_RE.finditer(text or ""):
        u = m.group(0).rstrip(".,;!?)]}\u201d\u2019")
        # 去掉可能粘连的中文标点尾巴
        u = re.sub(r"[\u2018\u2019\u201c\u201d]+$", "", u)
        if u and u not in out:
            out.append(u)
    return out


def _host(url):
    try:
        h = urlparse(url).netloc.lower()
    except Exception:
        return ""
    return h[4:] if h.startswith("www.") else h


def is_short_link(url):
    h = _host(url)
    return any(h == s or h.endswith("." + s) for s in SHORT_HOSTS)


def platform_of(url):
    """粗判平台：'douyin' / 'kuaishou' / None"""
    h = _host(url)
    if not h:
        return None
    if any(h == d or h.endswith("." + d) for d in DOUYIN_HOSTS):
        return "douyin"
    if any(h == d or h.endswith("." + d) for d in KUAISHOU_HOSTS):
        return "kuaishou"
    return None


def extract_douyin_id(url):
    """从抖音各种链接形态里抽 aweme_id：
    - www.douyin.com/video/123
    - www.douyin.com/note/123      (图文)
    - www.douyin.com/jingxuan?modal_id=123
    - www.iesdouyin.com/share/video/123/
    """
    u = url or ""
    m = re.search(r"/(?:video|note|slides)/(\d{6,})", u)
    if m:
        return m.group(1)
    q = parse_qs(urlparse(u).query)
    for k in ("modal_id", "aweme_id", "vid"):
        v = q.get(k)
        if v and v[0].isdigit():
            return v[0]
    m = re.search(r"/share/video/(\d{6,})", u)
    if m:
        return m.group(1)
    m = re.search(r"(\d{16,})", u)
    if m:
        return m.group(1)
    return None


def extract_kuaishou_id(url):
    """从快手链接抽 photo_id：
    - www.kuaishou.com/short-video/3xwzr5dveyqc5fa
    - www.kuaishou.com/f/xxxx  (旧形态)
    - ?photoId=xxx
    """
    u = url or ""
    m = re.search(r"/short-video/([A-Za-z0-9_-]{3,})", u)
    if m:
        return m.group(1)
    m = re.search(r"/f/([A-Za-z0-9_-]{3,})", u)
    if m:
        return m.group(1)
    q = parse_qs(urlparse(u).query)
    for k in ("photoId", "photo_id"):
        v = q.get(k)
        if v and v[0]:
            return v[0]
    m = re.search(r"short-video/([A-Za-z0-9_-]{3,})", u)
    if m:
        return m.group(1)
    return None


def kuaishou_author_id(url):
    """抽快手 authorId。

    实测：快手作品页必须带 authorId，否则服务端返回简化页面
    （__APOLLO_STATE__ 里只有 13 个节点，缺 VisionVideoDetailPhoto，解析不出播放地址）。
    """
    q = parse_qs(urlparse(url or "").query)
    for k in ("authorId", "author_id", "userId"):
        v = q.get(k)
        if v and v[0]:
            return v[0]
    return None

def expand(url, session=None, timeout=20):
    """展开分享短链。

    返回 dict: {final_url, aweme_id?, photo_id?, platform}
    快手短链必须只跟第一跳：它的第二跳指向 CDN 域名（chenzhongtech.com），
    跟到底会拿到非 HTML 页面，解析不出 __APOLLO_STATE__。
    """
    import requests

    s = session or requests.Session()
    s.headers.update({
        "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                       "(KHTML, like Gecko) Chrome/142.0.0.0 Safari/537.36"),
    })
    cur = url
    hops = 0
    while hops < 6:
        hops += 1
        try:
            r = s.get(cur, timeout=timeout, allow_redirects=False)
        except Exception:
            break
        if r.status_code in (301, 302, 303, 307, 308):
            loc = r.headers.get("Location", "")
            if not loc:
                break
            nxt = requests.compat.urljoin(cur, loc)
            # 快手：命中作品页就停，不要再跳 CDN
            if "/short-video/" in nxt or "/video/" in nxt:
                cur = nxt
                break
            cur = nxt
            continue
        break

    plat = platform_of(cur) or platform_of(url)
    out = {"final_url": cur, "platform": plat}
    if plat == "douyin":
        out["aweme_id"] = extract_douyin_id(cur) or extract_douyin_id(url)
    elif plat == "kuaishou":
        out["photo_id"] = extract_kuaishou_id(cur) or extract_kuaishou_id(url)
    return out


def resolve(text_or_url, session=None):
    """把用户给的分享文案/链接解析成结构化结果。

    返回 list[dict]，每项含 platform / aweme_id / photo_id / final_url。
    """
    urls = extract_urls(text_or_url)
    if not urls and text_or_url:
        urls = [text_or_url.strip()]
    results = []
    for u in urls:
        plat = platform_of(u)
        if plat is None:
            # 可能是短链，短链域名已登记；若都不是则尝试展开后再判
            if is_short_link(u):
                plat = platform_of(u)
            else:
                results.append({"platform": None, "source_url": u,
                                "error": "不支持的平台（当前仅支持抖音与快手）"})
                continue
        info = {"source_url": u, "platform": plat}
        if plat == "douyin":
            aid = extract_douyin_id(u)
            if not aid:
                exp = expand(u, session=session)
                aid = exp.get("aweme_id")
                info["final_url"] = exp.get("final_url")
            info["aweme_id"] = aid
        else:
            pid = extract_kuaishou_id(u)
            # 快手页面必须带 authorId，缺失时先展开短链取完整查询串
            if not pid or not kuaishou_author_id(u):
                exp = expand(u, session=session)
                pid = pid or exp.get("photo_id")
                if exp.get("final_url"):
                    info["final_url"] = exp["final_url"]
            info["photo_id"] = pid
            info["author_id"] = (kuaishou_author_id(u)
                                 or kuaishou_author_id(info.get("final_url", "")))
            # 展开后的完整地址优先（短链本身不带 authorId）
            info["page_url"] = info.get("final_url") or u
        if not info.get("aweme_id") and not info.get("photo_id"):
            info["error"] = "未能从链接中提取作品 ID"
        results.append(info)
    return results
