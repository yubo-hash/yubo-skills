"""拉取 GitHub 仓库元数据，输出人话评估卡。不需要 API key。

用法:
    python repo_check.py owner/repo [owner/repo ...]
    python repo_check.py --json owner/repo
    python repo_check.py --days 180 owner/repo     # 活跃度阈值，默认 180 天

拉不到（没网/被限流/仓库不存在）时给出明确提示，绝不编数据。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.error
import urllib.request
from urllib.parse import urlsplit
from dataclasses import dataclass, asdict
from datetime import datetime, timezone

API = "https://api.github.com"
UA = "yubo-skills-repo-check"


def _use_utf8() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            if not stream.isatty():
                stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass


@dataclass
class RepoInfo:
    full_name: str
    url: str
    description: str
    stars: int
    forks: int
    open_issues: int
    language: str
    license: str
    license_light: str
    archived: bool
    fork: bool
    pushed_at: str
    pushed_days_ago: int
    latest_release: str
    topics: list
    homepage: str
    created_at: str


def license_light(spdx: str) -> str:
    value = (spdx or "").upper()
    if not value or value in {"NOASSERTION", "NONE", "UNLICENSED"}:
        return "红灯"
    if " AND " in value or " OR " in value:
        return "黄灯"
    if "AGPL" in value:
        return "红灯"
    if "LGPL" in value or "MPL" in value:
        return "黄灯"
    if "GPL" in value:
        return "橙灯"
    if value in {"MIT", "APACHE-2.0", "BSD-2-CLAUSE", "BSD-3-CLAUSE", "ISC", "0BSD", "UNLICENSE"}:
        return "绿灯"
    return "黄灯"


def license_note(light: str, spdx: str) -> str:
    name = spdx or "未声明"
    return {
        "绿灯": f"{name}（优先候选，按原文保留许可、版权及相关声明）",
        "黄灯": f"{name}（有条件义务，用之前要确认用法）",
        "橙灯": f"{name}（闭源分发前需核对源码提供义务）",
        "红灯": f"{name}（暂停直接引入，先核对授权、分发或网络使用条件）",
    }[light]


def fetch(url: str) -> tuple[int, dict | None, str]:
    request = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/vnd.github+json"})
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            return response.status, json.loads(response.read().decode("utf-8", errors="replace")), ""
    except urllib.error.HTTPError as exc:
        body = ""
        try:
            body = exc.read().decode("utf-8", errors="replace")[:300]
        except Exception:  # noqa: BLE001
            pass
        if exc.code == 404:
            return 404, None, "仓库不存在或已改名/删除。请手动打开链接确认，不要写进方案。"
        if exc.code in (403, 429):
            return exc.code, None, "被 GitHub 限流了。请手动打开网页读取，或等几分钟再试。"
        return exc.code, None, f"请求失败：{exc.code} {body}"
    except Exception as exc:  # noqa: BLE001
        return 0, None, f"连不上 GitHub：{exc}。请手动打开网页读取。"


def check_repo(slug: str, stale_days: int) -> tuple[RepoInfo | None, str]:
    slug = slug.strip()
    if "://" in slug:
        try:
            url = urlsplit(slug)
        except ValueError:
            return None, "网址格式不对，请提供 GitHub 仓库的 owner/repo"
        if url.scheme not in {"http", "https"} or url.netloc.lower() not in {"github.com", "www.github.com"}:
            return None, "只读取 GitHub 公开仓库，请提供 owner/repo"
        slug = "/".join(url.path.strip("/").split("/")[:2])
    slug = slug.rstrip("/").removesuffix(".git")
    if not re.fullmatch(r"[A-Za-z0-9-]+/[A-Za-z0-9._-]+", slug) or slug.split("/")[1] in {".", ".."}:
        return None, "格式不对，请提供 owner/repo 或完整的 GitHub 仓库链接"
    owner, repo = slug.split("/")

    status, data, error = fetch(f"{API}/repos/{owner}/{repo}")
    if data is None:
        return None, f"{owner}/{repo}：{error}"
    if status != 200:
        return None, f"{owner}/{repo}：读取失败（{status}）"

    spdx = ((data.get("license") or {}).get("spdx_id") or "").upper()
    light = license_light(spdx)

    pushed_raw = data.get("pushed_at") or ""
    pushed_days = -1
    if pushed_raw:
        try:
            pushed = datetime.fromisoformat(pushed_raw.replace("Z", "+00:00"))
            pushed_days = (datetime.now(timezone.utc) - pushed).days
        except ValueError:
            pushed_days = -1

    release = ""
    status, rel, error = fetch(f"{API}/repos/{owner}/{repo}/releases/latest")
    if rel and status == 200:
        release = rel.get("tag_name") or ""

    info = RepoInfo(
        full_name=data.get("full_name", f"{owner}/{repo}"),
        url=data.get("html_url", f"https://github.com/{owner}/{repo}"),
        description=(data.get("description") or "").strip(),
        stars=data.get("stargazers_count", 0),
        forks=data.get("forks_count", 0),
        open_issues=data.get("open_issues_count", 0),
        language=data.get("language") or "多种",
        license=spdx or "未声明",
        license_light=light,
        archived=bool(data.get("archived")),
        fork=bool(data.get("fork")),
        pushed_at=pushed_raw[:10],
        pushed_days_ago=pushed_days,
        latest_release=release,
        topics=data.get("topics") or [],
        homepage=data.get("homepage") or "",
        created_at=(data.get("created_at") or "")[:10],
    )
    return info, ""


def freshness_text(days: int, stale_days: int) -> str:
    if days < 0:
        return "最后更新时间未知，建议手动确认"
    if days <= 30:
        return f"{days} 天前更新，很活跃"
    if days <= stale_days:
        return f"{days} 天前更新，还在维护"
    if days <= stale_days * 2:
        return f"{days} 天前更新，有点停滞，用之前要留意"
    return f"{days} 天前更新，很可能已经停更，不建议直接用"


def render(info: RepoInfo, stale_days: int) -> str:
    lines = ["", "=" * 60, f"  {info.full_name}", "=" * 60, ""]
    if info.description:
        lines.append(f"是什么    : {info.description}")
    lines.append(f"链接      : {info.url}")
    lines.append(f"主页      : {info.homepage or '（没有）'}")
    lines.append(f"许可证    : {license_note(info.license_light, info.license)}   [{info.license_light}]")
    lines.append(f"活跃度    : {freshness_text(info.pushed_days_ago, stale_days)}"
                 + (f"，最近版本 {info.latest_release}" if info.latest_release else "，最近版本未核实"))
    lines.append(f"上手参考  : 主语言 {info.language}，{info.stars} 个星标，{info.open_issues} 个未关闭的问题或合并请求")
    if info.archived:
        lines.append("状态      : ⚠️ 项目已归档，作者不再维护，慎用")
    if info.fork:
        lines.append("状态      : 这是别人的 fork，找它的原始仓库更靠谱")
    if info.topics:
        lines.append(f"标签      : {', '.join(info.topics[:10])}")
    lines += ["", "-" * 60,
              "  还需要人工确认的：",
              "  · README 能不能照着跑起来（上手门槛）",
              "  · 有没有中文文档、有没有界面截图",
              "  · issue 里有没有反复出现的坑（搜 windows / install / leak）",
              "  · 和当前项目的技术栈、规模是否匹配",
              "-" * 60, ""]
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repos", nargs="+", help="owner/repo")
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    parser.add_argument("--days", type=int, default=180, help="活跃度阈值（天），默认 180")
    args = parser.parse_args()
    _use_utf8()

    results, failed = [], []
    for slug in args.repos:
        info, error = check_repo(slug, args.days)
        if info is None:
            failed.append(error)
        else:
            results.append(info)

    if args.json:
        print(json.dumps({"repos": [asdict(r) for r in results], "failed": failed},
                         ensure_ascii=False, indent=2))
    else:
        for info in results:
            print(render(info, args.days))
        for item in failed:
            print(f"读取失败: {item}")

    if failed and not results and not args.json:
        print("\n提示：脚本拉不到时，请手动打开 https://github.com/<owner>/<repo> 读取，"
              "不要编造仓库信息。")
    return 0 if results else 1


if __name__ == "__main__":
    raise SystemExit(main())
