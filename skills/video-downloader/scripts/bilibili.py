"""B 站普通投稿。只读取访客可见的元数据和音视频轨，不使用登录凭据。"""

from urllib.parse import urlparse

import requests

from resolve import BILIBILI_ID

API = "https://api.bilibili.com"
REFERER = "https://www.bilibili.com/"
HEADERS = {"Referer": REFERER, "User-Agent": "Mozilla/5.0 (compatible; YuboSkills/1.1)"}


class BilibiliError(Exception):
    pass


def _data(path, params):
    try:
        response = requests.get(API + path, params=params, headers=HEADERS,
                                timeout=20, allow_redirects=False)
        if response.status_code != 200:
            raise BilibiliError(f"B 站接口返回 HTTP {response.status_code}，请确认视频能公开访问")
        payload = response.json()
    except (requests.RequestException, ValueError) as exc:
        raise BilibiliError("B 站接口访问失败，请检查网络连接和链接") from exc
    if payload.get("code") != 0 or not isinstance(payload.get("data"), dict):
        code = payload.get("code")
        message = payload.get("message") or "作品不可用"
        raise BilibiliError(f"B 站返回 {code}（{message}），请确认视频能在未登录时播放")
    return payload["data"]


def _urls(track):
    primary = track.get("baseUrl") or track.get("base_url")
    backups = track.get("backupUrl") or track.get("backup_url") or []
    return list(dict.fromkeys(url for url in [primary, *backups] if url and
                              urlparse(url).scheme in ("https", "http")))


def _tracks(dash, kind):
    result = []
    for track in dash.get(kind) or []:
        urls = _urls(track)
        mime = track.get("mimeType") or track.get("mime_type")
        if not urls or (mime and mime != f"{kind}/mp4"):
            continue
        result.append({
            "urls": urls,
            "height": track.get("height") or 0,
            "width": track.get("width") or 0,
            "codec": track.get("codecs") or "",
            "bit_rate": track.get("bandwidth") or 0,
        })
    return result


def _resolution(track):
    # 竖屏按短边判断，避免把 720×1280 当成 1280p。
    height = track["height"]
    return min(height, track["width"] or height)


def _pick_video(videos, quality):
    if quality == "h264":
        videos = [v for v in videos if v["codec"].startswith(("avc", "h264"))]
        if not videos:
            raise BilibiliError("当前视频没有公开的 H.264 档位，请改用 best")
    elif quality.isdigit():
        lower = [v for v in videos if _resolution(v) <= int(quality)]
        if lower:
            videos = lower
    return max(videos, key=lambda v: (_resolution(v), v["codec"].startswith("avc"), v["bit_rate"]))


def parse(video_id, page=1, quality="best"):
    """取得指定分 P 的访客档位。只请求该分 P，绝不自动下载整套。"""
    if not BILIBILI_ID.fullmatch(video_id) or page < 1:
        raise BilibiliError("B 站视频编号或分 P 无效")
    lookup = {"bvid": video_id} if video_id.startswith("BV") else {"aid": video_id[2:]}
    video = _data("/x/web-interface/view", lookup)
    rights = video.get("rights") or {}
    if (rights.get("download") != 1 or any(rights.get(k) for k in
            ("pay", "ugc_pay", "ugc_pay_preview", "arc_pay", "movie", "is_stein_gate"))
            or video.get("is_upower_exclusive") or video.get("is_upower_preview")
            or video.get("is_chargeable_season") or video.get("redirect_url")):
        raise BilibiliError("该作品限制下载或不属于公开普通投稿，已停止")
    pages = video.get("pages") or []
    if page > len(pages):
        raise BilibiliError(f"视频共 {len(pages)} P，没有第 {page} P")
    part = pages[page - 1]
    if not part.get("cid") or part.get("page", page) != page:
        raise BilibiliError("未找到指定分 P 的播放信息")

    # 详情页接受 aid，播放接口统一使用返回的 BV 号。
    bvid = video.get("bvid")
    if not bvid:
        raise BilibiliError("B 站未返回对应的 BV 号")
    data = _data("/x/player/playurl", {"bvid": bvid, "cid": part["cid"], "fnval": 16})
    if data.get("is_preview") or data.get("is_drm"):
        raise BilibiliError("该视频只提供试看或受保护的播放流，已停止")
    dash = data.get("dash") or {}
    videos = _tracks(dash, "video")
    audios = _tracks(dash, "audio")
    if not videos or not audios:
        raise BilibiliError("B 站没有返回可用的 MP4 视频轨与音频轨，无法生成带声音的文件")
    selected = _pick_video(videos, quality)
    audio = max(audios, key=lambda a: a["bit_rate"])
    title = video.get("title") or video_id
    if len(pages) > 1:
        title += f" - P{page} {part.get('part') or ''}".rstrip()
    return {
        "platform": "bilibili",
        "bvid": bvid,
        "page": page,
        "page_count": len(pages),
        "title": title,
        "author": (video.get("owner") or {}).get("name", ""),
        "duration": data.get("timelength") or (part.get("duration") or 0) * 1000,
        "cover": video.get("pic") or "",
        "quality": f"{_resolution(selected)}p",
        "height": selected["height"],
        "bit_rate": selected["bit_rate"],
        "codec": selected["codec"],
        "formats": videos,
        "play_url": selected["urls"][0],
        "play_urls": selected["urls"],
        "audio_urls": audio["urls"],
        "referer": REFERER,
    }
