"""校验技能源码和公开下载包。只使用标准库。

python install/validate_skill.py 检查全部技能和三个公开下载包。
python install/validate_skill.py app-doctor 只检查指定技能及其本地单包。
"""

import argparse
import json
import re
import sys
from pathlib import Path
from zipfile import ZipFile

if __package__:
    from .pack import BUNDLE_NAME, MAX_BYTES, bundle_entries, skill_entries
else:
    from pack import BUNDLE_NAME, MAX_BYTES, bundle_entries, skill_entries

ROOT = Path(__file__).resolve().parents[1]
SUITE = ("app-from-zero", "app-doctor", "oss-reuse")
SINGLES = ("video-downloader", "market-ticker")

# 平台解析时只认顶层字段，缺一个就会报「缺少 xxx」
REQUIRED = ("name", "version", "display_name", "display_name_en",
            "description", "description_zh", "description_en", "author")
# 示例最多 3 条
MAX_EXAMPLES = 3
# 这些目录和文件不该进包
JUNK = ("__pycache__", ".pyc", ".DS_Store", ".venv", "venv", "settings.local.json")
VERSION_RE = re.compile(r"^\d+(\.\d+)*$")


def parse_frontmatter(text):
    """取 frontmatter 的顶层字段和顶层列表。只认行首的 `key:`，和平台的朴素解析方式一致。"""
    if not text.startswith("---\n"):
        raise ValueError("文件开头缺少 --- ")
    end = text.find("\n---", 3)
    if end < 0:
        raise ValueError("frontmatter 没有结束标记")
    fields = {}
    raws = {}
    lists = {}
    current = None
    for line in text[4:end].splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if stripped.startswith("- "):
            # 列表项，跟在上一个键后面（缩进和顶格都算）
            if current:
                value = stripped[2:].strip()
                if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
                    value = value[1:-1]
                lists.setdefault(current, []).append(value)
            continue
        if line.startswith((" ", "\t")):
            continue  # 嵌套字段（如 metadata）不算顶层字段
        if ":" not in line:
            continue
        key, _, value = line.partition(":")
        key = key.strip()
        raw = value.strip()
        current = key if not raw else None
        if raw:
            raws[key] = raw
            value = raw
            if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
                value = value[1:-1]
            fields[key] = value
    return fields, raws, lists


def check_skill_md(text, skill_name, where, errors):
    """校验一份 SKILL.md 的内容。"""
    if text.startswith("\ufeff"):
        errors.append(f"{where}: 文件带 BOM，请存成 UTF-8 无 BOM")
    if "\r" in text:
        errors.append(f"{where}: 含 CRLF 换行，请统一成 LF")
    try:
        fields, raws, lists = parse_frontmatter(text)
    except ValueError as exc:
        errors.append(f"{where}: {exc}")
        return
    for key in REQUIRED:
        if not fields.get(key):
            errors.append(f"{where}: 缺少顶层字段 {key}")
    if fields.get("name") and fields["name"] != skill_name:
        errors.append(f"{where}: name 是 {fields['name']}，应与技能目录名 {skill_name} 一致")
    version = fields.get("version", "")
    if version and not VERSION_RE.match(version):
        errors.append(f"{where}: version 是 {version}，应写成 1.2.3 这样的数字")
    if fields.get("display_name") and " " in fields["display_name"]:
        errors.append(f"{where}: display_name 里有空格，平台展示名尽量不含空格")
    for key, raw in raws.items():
        if not raw.startswith(('"', "'")) and ": " in raw:
            errors.append(f"{where}: {key} 的值里有「冒号加空格」，要用双引号包起来")
    for key in ("examples_zh", "examples_en"):
        items = lists.get(key, [])
        if len(items) > MAX_EXAMPLES:
            errors.append(f"{where}: {key} 有 {len(items)} 条，平台最多 {MAX_EXAMPLES} 条")


def check_zip(zip_path, skill_name, errors, *, bundle=()):
    """核对公开套件或单个技能的目录、文件内容及本地残留。"""
    build_args = "--bundle " + " ".join(bundle) if bundle else skill_name
    if not zip_path.is_file():
        errors.append(f"{zip_path.name}: 没有这个安装包，先跑 python install/pack.py {build_args}")
        return
    size = zip_path.stat().st_size
    if size > MAX_BYTES:
        errors.append(f"{zip_path.name}: {size} 字节，超过 3MB 限制")
    with ZipFile(zip_path) as archive:
        names = archive.namelist()
        depth = 3 if bundle else 2
        for name in names:
            if any(part in name for part in JUNK):
                errors.append(f"{zip_path.name}: 含有不该上传的文件 {name}")
            if len(name.strip("/").split("/")) > depth:
                errors.append(f"{zip_path.name}: {name} 超过 {depth} 层")
        if bundle:
            expected = dict(bundle_entries(bundle))
        else:
            if "SKILL.md" not in names:
                errors.append(f"{zip_path.name}: SKILL.md 不在压缩包根层")
                return
            check_skill_md(archive.read("SKILL.md").decode("utf-8"), skill_name,
                           f"{zip_path.name}:SKILL.md", errors)
            expected = dict(skill_entries(ROOT / "skills" / skill_name))
        expected["LICENSE"] = (ROOT / "LICENSE").read_bytes()
        for name in names:
            if name.endswith(".png") and name in expected:
                folder = ROOT / "skills" if bundle else ROOT / "skills" / skill_name
                if archive.read(name) != (folder / name).read_bytes():
                    errors.append(f"{zip_path.name}: {name} 图片内容在打包时被改写")
        different = set(expected).symmetric_difference(names)
        different.update(name for name in set(expected).intersection(names)
                         if archive.read(name) != expected[name])
        if different or len(set(names)) != len(names):
            files = "、".join(sorted(different)[:5]) or "重复文件"
            errors.append(f"{zip_path.name}: 内容与源码不一致（{files}），请运行 python install/pack.py {build_args}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("skill", nargs="*", help="单独校验指定技能和单包，默认校验全部源码与公开下载包")
    args = parser.parse_args()

    names = args.skill or sorted(set(SUITE + SINGLES) |
                                 {p.parent.name for p in (ROOT / "skills").glob("*/SKILL.md")})

    errors = []
    checked = []
    for name in names:
        skill_md = ROOT / "skills" / name / "SKILL.md"
        if not skill_md.is_file():
            errors.append(f"{name}: 缺少 SKILL.md")
            continue
        check_skill_md(skill_md.read_bytes().decode("utf-8"), name, f"{name}/SKILL.md", errors)
        example = skill_md.with_name("settings.example.json")
        if example.is_file():
            try:
                json.loads(example.read_text(encoding="utf-8"))
            except ValueError as exc:
                errors.append(f"{name}/{example.name}: {exc}")
        preview = skill_md.parent / "assets" / "preview.png"
        if preview.is_file() and not preview.read_bytes().startswith(b"\x89PNG\r\n\x1a\n"):
            errors.append(f"{name}: preview.png 格式错误")
        if args.skill or name in SINGLES:
            check_zip(ROOT / "packages" / f"{name}.zip", name, errors)
            checked.append(f"{name}.zip")

    if not args.skill and not errors:
        check_zip(ROOT / "packages" / f"{BUNDLE_NAME}.zip", BUNDLE_NAME, errors, bundle=SUITE)
        checked.append(f"{BUNDLE_NAME}.zip")

    if errors:
        print("发现问题：")
        for line in errors:
            print(f"  - {line}")
        return 1
    print("[OK] 技能源码：" + "、".join(names))
    print("[OK] 安装包与源码一致：" + "、".join(checked))
    return 0


if __name__ == "__main__":
    sys.exit(main())
