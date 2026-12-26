"""
统一入口：从分享链接/分享文案下载视频（抖音、快手）。

用法：
  python download.py "<分享链接或整段分享文案>" [选项]

选项：
  --out DIR         输出目录（默认 ./downloads）
  --quality Q       best（默认）| 1080 | 720 | h264
  --info            只解析并打印信息，不下载
  --no-browser      抖音不用无头浏览器（默认就是无头；该开关保留给调试）
  --json            以 JSON 输出结果，便于程序消费

退出码：0 全部成功；1 至少一个失败；2 参数错误。
"""

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import downloader  # noqa: E402
import resolve as resolver  # noqa: E402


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
    raise ValueError(item.get("error") or "不支持的平台")


def main(argv=None):
    ap = argparse.ArgumentParser(description="下载抖音/快手分享链接里的视频")
    ap.add_argument("target", help="分享链接或整段分享文案")
    ap.add_argument("--out", default="downloads", help="输出目录")
    ap.add_argument("--quality", default="best", help="清晰度：best | 1080 | 720 | h264")
    ap.add_argument("--info", action="store_true", help="只解析不下载")
    ap.add_argument("--headed", action="store_true",
                    help="抖音解析时显示浏览器窗口（调试用，默认无头）")
    ap.add_argument("--json", action="store_true", help="以 JSON 输出")
    args = ap.parse_args(argv)

    items = resolver.resolve(args.target)
    if not items:
        print("未从输入中找到链接", file=sys.stderr)
        return 2

    out_dir = os.path.abspath(args.out)
    os.makedirs(out_dir, exist_ok=True)

    results = []
    failed = False
    for item in items:
        label = item.get("source_url", "")
        try:
            if item.get("error") and not item.get("aweme_id") and not item.get("photo_id"):
                raise ValueError(item["error"])
            info = _parse_one(item, args.quality, not args.headed)
            entry = {
                "ok": True,
                "platform": info["platform"],
                "id": info.get("aweme_id") or info.get("photo_id"),
                "title": info.get("title"),
                "author": info.get("author"),
                "duration_sec": round((info.get("duration") or 0) / 1000, 2),
                "quality": info.get("quality"),
                "formats": len(info.get("formats") or []),
                "url": label,
            }
            if not args.info:
                fn = downloader.build_filename(info)
                path = downloader.unique_path(out_dir, fn)
                _, size = downloader.download(
                    info["play_url"], path, referer=info.get("referer"))
                entry["path"] = path
                entry["bytes"] = size
                entry["size_mb"] = round(size / 1048576, 2)
            results.append(entry)
            if not args.json:
                print(f"[OK] {info['platform']} | {info.get('title','')[:40]} | "
                      f"{entry.get('size_mb','-')} MB -> {entry.get('path','(仅解析)')}")
        except Exception as e:
            failed = True
            results.append({"ok": False, "url": label,
                            "error": f"{type(e).__name__}: {e}"})
            if not args.json:
                print(f"[FAIL] {label[:80]}\n       {type(e).__name__}: {e}", file=sys.stderr)

    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=2))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
