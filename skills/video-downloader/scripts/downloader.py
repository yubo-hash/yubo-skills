"""流式写入临时文件，检查响应后交付 MP4。B 站的音视频轨在本地合并。"""

import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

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


def find_ffmpeg():
    """系统 FFmpeg 优先，其次使用 imageio-ffmpeg 提供的本地可执行文件。"""
    path = shutil.which("ffmpeg")
    if path:
        return path
    try:
        from imageio_ffmpeg import get_ffmpeg_exe
        return get_ffmpeg_exe()
    except (ImportError, RuntimeError, OSError):
        return None


def _fetch(url, path, referer, timeout, progress, max_bytes):
    import requests

    headers = {"User-Agent": "Mozilla/5.0 (compatible; YuboSkills/1.1)", "Accept-Encoding": "identity"}
    if referer:
        headers["Referer"] = referer
    with requests.get(url, headers=headers, stream=True, timeout=timeout) as response:
        if response.status_code != 200:
            raise RuntimeError(f"下载失败 HTTP {response.status_code}")
        if response.headers.get("Content-Type", "").lower().startswith(("text/", "application/json")):
            raise RuntimeError("服务器没有返回媒体文件")
        total = int(response.headers.get("Content-Length") or 0)
        if max_bytes is not None and total > max_bytes:
            raise RuntimeError("文件超过大小限制")
        done, last_pct = 0, -1
        with open(path, "wb") as stream:
            for chunk in response.iter_content(chunk_size=1 << 16):
                done += len(chunk)
                if max_bytes is not None and done > max_bytes:
                    raise RuntimeError("文件超过大小限制")
                stream.write(chunk)
                if progress and total:
                    pct = done * 100 // total
                    if pct != last_pct:
                        print(f"\r下载中 {pct:3d}%  {done // 1024}/{total // 1024} KB",
                              end="", file=sys.stderr, flush=True)
                        last_pct = pct
        if progress and total:
            print(file=sys.stderr)
        if not done or (total and done != total):
            raise RuntimeError(f"下载不完整，收到 {done} 字节，预期 {total} 字节")
        with open(path, "rb") as stream:
            if stream.read(8)[4:] not in (b"ftyp", b"styp"):
                raise RuntimeError("返回的内容不是 MP4 媒体文件")


def _fetch_track(urls, path, referer, timeout, progress, max_bytes=None):
    import requests

    # 只在同一档位的候选地址间重试，避免静默切换画质。
    error = "没有可用播放地址"
    for url in list(dict.fromkeys(urls))[:3]:
        try:
            _fetch(url, path, referer, timeout, progress, max_bytes)
            return
        except requests.RequestException as exc:
            error = f"媒体连接失败（{type(exc).__name__}）"
        except RuntimeError as exc:
            error = str(exc)
    raise RuntimeError(error)


def _merge(ffmpeg, video, audio, output):
    proc = subprocess.run(
        [ffmpeg, "-nostdin", "-loglevel", "error", "-i", str(video), "-i", str(audio),
         "-map", "0:v:0", "-map", "1:a:0", "-c", "copy", "-movflags", "+faststart", str(output)],
        stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, encoding="utf-8", errors="replace",
    )
    if proc.returncode or not output.is_file() or not output.stat().st_size:
        raise RuntimeError(f"FFmpeg 合并音视频失败，{proc.stderr.strip()[-300:]}")


def download(url, out_path, referer=None, timeout=60, progress=True, max_bytes=None,
             *, backup_urls=None, audio_urls=None):
    """中断时清理临时文件，只有完整的媒体文件才进入目标目录。"""
    ffmpeg = find_ffmpeg() if audio_urls else None
    if audio_urls and not ffmpeg:
        raise RuntimeError("B 站音视频分轨，请安装 FFmpeg 或运行 python -m pip install imageio-ffmpeg")
    target = Path(out_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".video-", dir=target.parent) as folder:
        video = Path(folder) / "video.mp4"
        _fetch_track([url, *(backup_urls or [])], video, referer, timeout, progress, max_bytes)
        result = video
        if audio_urls:
            audio = Path(folder) / "audio.m4a"
            _fetch_track(audio_urls, audio, referer, timeout, progress, max_bytes)
            result = Path(folder) / "merged.mp4"
            _merge(ffmpeg, video, audio, result)
        size = result.stat().st_size
        if max_bytes is not None and size > max_bytes:
            raise RuntimeError("文件超过大小限制")
        if target.exists():
            raise FileExistsError(f"目标文件已存在，未覆盖 {target}")
        os.replace(result, target)
    return out_path, size


def build_filename(info, ext="mp4"):
    """给多 P 作品保留分 P 编号，即使长标题被截断也能区分。"""
    title = safe_filename(info.get("title") or "video")
    platform = safe_filename(info.get("platform") or "video")
    pid = str(info.get("aweme_id") or info.get("photo_id") or info.get("bvid") or "")
    if info.get("page_count", 1) > 1:
        pid += f"_P{info['page']}"
    stem = f"{platform}_{title}"
    if pid:
        stem += f"_{pid}"
    return f"{safe_filename(stem, max_len=120)}.{ext}"
