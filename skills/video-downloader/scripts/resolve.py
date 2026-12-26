"""
链接解析：把任意分享文案里的链接识别出来、展开短链、判定平台。

实测结论（本机 2026-12-01）：
- 抖音分享短链 v.douyin.com/xxx  302 -> www.iesdouyin.com/share/video/<aweme_id>/...
- 快手分享短链 v.kuaishou.com/xxx 302 -> www.kuaishou.com/short-video/<photo_id>?...
  注意：快手短链二次跳转会落到 kph1tf76.m.chenzhongtech.com（CDN），必须只跟第一跳。
"""

import re
from urllib.parse import parse_qs, urljoin, urlparse

# 从整段分享文案里抽链接（抖音/快手文案里常混着中文、表情、序号）
URL_RE = re.compile(r"https?://[^\s一-鿿，。！？、；：\"'<>（）()【】\[\]]+", re.I)

# 平台短链域名
DOUYIN_SHORT = ("v.douyin.com",)
KUAISHOU_SHORT = ("v.kuaishou.com",)
BILIBILI_SHORT = ("b23.tv",)
BILIBILI_HOSTS = ("bilibili.com", "m.bilibili.com") + BILIBILI_SHORT
BILIBILI_ID = re.compile(r"(?i:bv)[A-Za-z0-9]{10}|(?i:av)[1-9][0-9]{0,18}")

# 平台主域名
DOUYIN_HOSTS = ("douyin.com", "iesdouyin.com")
KUAISHOU_HOSTS = ("kuaishou.com", "chenzhongtech.com", "kuaishou.cn")

# 已知分享短链 host 前缀（用于判断「是否短链」）
SHORT_HOSTS = DOUYIN_SHORT + KUAISHOU_SHORT + BILIBILI_SHORT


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
        parsed = urlparse(url)
        if parsed.scheme not in ("http", "https") or parsed.username is not None:
            return ""
        if parsed.port not in (None, 80, 443):
            return ""
        h = parsed.hostname or ""
    except ValueError:
        return ""
    return h[4:] if h.startswith("www.") else h


def is_short_link(url):
    h = _host(url)
    return any(h == s or h.endswith("." + s) for s in SHORT_HOSTS)


def platform_of(url):
    """按域名识别平台，作品 ID 另行校验。"""
    h = _host(url)
    if not h:
        return None
    if any(h == d or h.endswith("." + d) for d in DOUYIN_HOSTS):
        return "douyin"
    if any(h == d or h.endswith("." + d) for d in KUAISHOU_HOSTS):
        return "kuaishou"
    if h in BILIBILI_HOSTS:
        return "bilibili"
    return None


def extract_bilibili_id(url):
    """只接收普通投稿视频页。BV 号主体区分大小写。"""
    path = urlparse(url).path
    if not path.startswith("/video/"):
        return None
    vid = path[len("/video/"):].rstrip("/")
    if not BILIBILI_ID.fullmatch(vid):
        return None
    return ("BV" if vid[:2].lower() == "bv" else "av") + vid[2:]


def bilibili_page(url, source_url):
    for link in (url, source_url):
        values = parse_qs(urlparse(link).query, keep_blank_values=True).get("p")
        if values is not None:
            if len(values) != 1 or not re.fullmatch(r"[1-9][0-9]{0,5}", values[0]):
                raise ValueError("B 站分 P 参数 p 必须是正整数")
            return int(values[0])
    return 1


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
    """仅沿同平台的短链跳转，命中作品页即停，不访问后续 CDN。"""
    import requests

    plat = platform_of(url)
    if not plat or not is_short_link(url):
        raise ValueError("无法识别短链")
    client = session or requests
    cur = url
    for _ in range(6):
        try:
            r = client.get(cur, timeout=timeout, allow_redirects=False,
                           headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                                                  "AppleWebKit/537.36 Chrome/142.0.0.0 Safari/537.36"})
        except requests.RequestException as exc:
            raise ValueError("短链访问失败，请检查网络或提供完整作品链接") from exc
        if r.status_code not in (301, 302, 303, 307, 308) or not r.headers.get("Location"):
            raise ValueError(f"短链未跳转到作品页（HTTP {r.status_code}），请复制完整链接")
        nxt = urljoin(cur, r.headers["Location"])
        if platform_of(nxt) != plat:
            raise ValueError("短链跳转到了其他站点，请提供完整作品链接")
        cur = nxt
        if not is_short_link(cur):
            return {"platform": plat, "final_url": cur}
    raise ValueError("短链跳转次数过多，请复制完整作品链接")


def resolve(text_or_url, session=None):
    """接收分享文案或单个 BV/av 号。一个链接出错不影响其余链接。"""
    text = (text_or_url or "").strip()
    if BILIBILI_ID.fullmatch(text):
        text = f"https://www.bilibili.com/video/{text}"
    results = []
    for source in extract_urls(text):
        plat = platform_of(source)
        item = {"source_url": source, "platform": plat}
        results.append(item)
        try:
            if not plat:
                raise ValueError("不支持的平台（当前支持抖音、快手和 B 站）")
            url = source
            if is_short_link(source):
                url = item["final_url"] = expand(source, session=session)["final_url"]
            if plat == "douyin":
                video_id = item["aweme_id"] = extract_douyin_id(url)
            elif plat == "kuaishou":
                video_id = item["photo_id"] = extract_kuaishou_id(url)
                item["author_id"] = kuaishou_author_id(url) or kuaishou_author_id(source)
                item["page_url"] = url
            else:
                video_id = item["video_id"] = extract_bilibili_id(url)
                if not video_id:
                    raise ValueError("请提供 B 站普通投稿视频的 BV/av 链接，不支持直播、番剧或合集页")
                item["page"] = bilibili_page(url, source)
            if not video_id:
                raise ValueError("未能从链接中提取作品 ID，请提供单条视频的分享链接")
        except ValueError as exc:
            item["error"] = str(exc)
    return results
