"""
下载执行：把解析出的播放地址落成本地文件。

要点：
- 抖音 CDN 需要 Referer 头（抖音网页），否则 403。
- 快手 CDN 需要 Referer: https://www.kuaishou.com/。
- 流式下载 + 进度输出；已存在同名文件默认跳过。
"""

import os
import re

ILLEGAL = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def safe_filename(name, max_len=80):
    name = ILLEGAL.sub("_", (name or "").strip())
    name = re.sub(r"\s+", " ", name).strip(" .")
    if len(name) > max_len:
        name = name[:max_len].rstrip(" .")
    return name or "video"


def unique_path(directory, filename):
    base, ext = os.path.splitext(filename)
    path = os.path.join(directory, filename)
    if not os.path.exists(path):
        return path
    i = 2
    while os.path.exists(os.path.join(directory, f"{base}_{i}{ext}")):
        i += 1
    return os.path.join(directory, f"{base}_{i}{ext}")


def download(url, out_path, referer=None, timeout=60, progress=True, max_bytes=None):
    """下载单个视频到 out_path，返回实际写入路径与字节数。"""
    import requests

    headers = {
        "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                       "(KHTML, like Gecko) Chrome/142.0.0.0 Safari/537.36"),
    }
    if referer:
        headers["Referer"] = referer

    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    tmp = out_path + ".part"

    with requests.get(url, headers=headers, stream=True, timeout=timeout) as r:
        if r.status_code != 200:
            raise RuntimeError(f"下载失败 HTTP {r.status_code}")
        total = int(r.headers.get("content-length") or 0)
        done = 0
        with open(tmp, "wb") as f:
            for chunk in r.iter_content(chunk_size=1 << 16):
                if not chunk:
                    continue
                f.write(chunk)
                done += len(chunk)
                if progress and total:
                    pct = done * 100 // total
                    sys_print(f"\r下载中 {pct:3d}%  {done // 1024}/{total // 1024} KB", end="")
                if max_bytes and done > max_bytes:
                    break
        if progress:
            print()
    os.replace(tmp, out_path)
    return out_path, done


def sys_print(text, end=""):
    import sys
    sys.stdout.write(text + end)
    sys.stdout.flush()


def guess_ext(url, default="mp4"):
    m = re.search(r"\.(mp4|m4s|webm|mov|flv|m3u8|mp3|m4a)(?:\?|$)", url, re.I)
    return m.group(1).lower() if m else default


def build_filename(info, ext=None):
    """生成 "<平台>_<标题>_<作品ID>.<ext>"，各段都做非法字符清理。"""
    title = safe_filename(info.get("title") or "video")
    platform = safe_filename(info.get("platform") or "video")
    pid = str(info.get("aweme_id") or info.get("photo_id") or "")
    ext = (ext or guess_ext(info.get("play_url", ""))).lstrip(".")
    stem = f"{platform}_{title}"
    if pid:
        stem += f"_{pid}"
    return f"{safe_filename(stem, max_len=120)}.{ext}"
