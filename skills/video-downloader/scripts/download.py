"""统一入口。退出码 0 表示成功，1 表示至少一项失败，2 表示输入有误。"""

import argparse
import importlib.util
import json
from pathlib import Path
import sys

import downloader
import resolve as resolver

SETTINGS = Path(__file__).resolve().parents[1] / "settings.local.json"
QUALITIES = ("best", "1080", "720", "h264")


def _options(args):
    settings = {}
    if SETTINGS.is_file():
        try:
            settings = json.loads(SETTINGS.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError) as exc:
            raise ValueError("无法读取 settings.local.json，请检查文件权限及 JSON 格式") from exc
        if not isinstance(settings, dict):
            raise ValueError("settings.local.json 须为 JSON 对象")
    directory = args.out or settings.get("out_dir", "downloads")
    quality = args.quality or settings.get("quality", "best")
    if not isinstance(directory, str) or not directory.strip():
        raise ValueError("out_dir 须为非空目录名")
    if quality not in QUALITIES:
        raise ValueError("quality 可选 best、1080、720、h264")
    return Path(directory).expanduser().resolve(), quality


def _check(as_json):
    """离线检查各平台所需组件，不请求视频站点。"""
    available = {name: importlib.util.find_spec(name) is not None
                 for name in ("requests", "json_repair", "playwright")}
    available["Chromium"] = False
    if available["playwright"]:
        try:
            from playwright.sync_api import sync_playwright
            with sync_playwright() as p:
                available["Chromium"] = Path(p.chromium.executable_path).is_file()
        except Exception:
            pass
    available["FFmpeg"] = bool(downloader.find_ffmpeg())
    needs = {"douyin": ("requests", "playwright", "Chromium"),
             "kuaishou": ("requests", "json_repair"),
             "bilibili": ("requests", "FFmpeg")}
    results = []
    for name, deps in needs.items():
        missing = [dep for dep in deps if not available[dep]]
        results.append({"platform": name, "ok": not missing, "missing": missing})
        if not as_json:
            print(f"[缺少] {name} | {', '.join(missing)}" if missing else f"[OK] {name}")
    if as_json:
        print(json.dumps(results, ensure_ascii=False, indent=2))
    return int(any(not row["ok"] for row in results))


def _parse_one(item, quality, headless):
    plat = item.get("platform")
    if plat == "douyin":
        import douyin
        return douyin.parse(item["aweme_id"], quality=quality, headless=headless)
    if plat == "kuaishou":
        import kuaishou
        # 快手页面必须带 authorId，优先用原始链接，其次用展开后的完整地址
        page_url = item.get("page_url") or item.get("source_url") or item.get("final_url")
        return kuaishou.parse(item["photo_id"], page_url=page_url,
                              quality=quality, author_id=item.get("author_id"))
    if plat == "bilibili":
        import bilibili
        return bilibili.parse(item["video_id"], page=item["page"], quality=quality)
    raise ValueError("不支持的平台")


def _run(item, args, out_dir, quality):
    if item.get("error"):
        raise ValueError(item["error"])
    info = _parse_one(item, quality, not args.headed)
    entry = {
        "ok": True,
        "platform": info["platform"],
        "id": info.get("aweme_id") or info.get("photo_id") or info.get("bvid"),
        "title": info.get("title"),
        "author": info.get("author"),
        "duration_sec": round((info.get("duration") or 0) / 1000, 2),
        "quality": info.get("quality"),
        "height": info.get("height"),
        "formats": len(info.get("formats") or []),
        "url": item["source_url"],
    }
    for field in ("page", "page_count", "codec"):
        if field in info:
            entry[field] = info[field]
    if not args.info:
        path = downloader.unique_path(out_dir, downloader.build_filename(info))
        _, size = downloader.download(
            info["play_url"], path, referer=info.get("referer"), progress=not args.json,
            backup_urls=info.get("play_urls"), audio_urls=info.get("audio_urls"))
        entry.update(path=path, bytes=size, size_mb=round(size / 1048576, 2))
    return entry


def main(argv=None):
    ap = argparse.ArgumentParser(description="从抖音、快手和 B 站的分享链接保存视频")
    ap.add_argument("target", nargs="?", help="分享链接、整段分享文案或单个 BV/av 号")
    ap.add_argument("--out", help="输出目录，默认 ./downloads")
    ap.add_argument("--page", type=int, help="指定一条 B 站视频的分 P 编号，优先于链接中的 p")
    ap.add_argument("--quality", choices=QUALITIES, help="画质偏好，默认 best")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--info", action="store_true", help="只解析，不下载或创建目录")
    mode.add_argument("--check", action="store_true", help="离线检查三平台的依赖")
    ap.add_argument("--headed", action="store_true", help="抖音解析时显示浏览器窗口")
    ap.add_argument("--json", action="store_true", help="输出 JSON 数组")
    args = ap.parse_args(argv)
    if args.check:
        return _check(args.json)
    try:
        out_dir, quality = _options(args)
        items = resolver.resolve(args.target)
        if not items:
            raise ValueError("未从输入中找到分享链接或 BV/av 号")
        if args.page is not None:
            if args.page < 1 or len(items) != 1 or items[0]["platform"] != "bilibili":
                raise ValueError("--page 需要一条 B 站视频链接或编号，分 P 从 1 开始")
            items[0]["page"] = args.page
    except (ValueError, OSError, ImportError) as exc:
        if args.json:
            print(json.dumps([{"ok": False, "error": str(exc)}], ensure_ascii=False))
        else:
            print(f"[FAIL] {exc}", file=sys.stderr)
        return 2

    results = []
    for item in items:
        label = item["source_url"]
        try:
            entry = _run(item, args, out_dir, quality)
            if not args.json:
                detail = "(仅解析)" if args.info else f"{entry['size_mb']} MB -> {entry['path']}"
                print(f"[OK] {entry['platform']} | {entry['title']} | {entry['quality']} | {detail}")
        except Exception as exc:
            entry = {"ok": False, "url": label, "error": f"{type(exc).__name__}: {exc}"}
            if not args.json:
                print(f"[FAIL] {label[:80]}\n       {entry['error']}", file=sys.stderr)
        results.append(entry)
    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=2))
    return int(any(not row["ok"] for row in results))


if __name__ == "__main__":
    # Windows 的管道可能默认使用本地代码页，JSON 和文件名统一按 UTF-8 输出。
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    sys.exit(main())
