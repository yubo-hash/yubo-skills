"""在 packages/ 生成可单独导入的技能 ZIP。只收录发布所需的文件。

单独打包:
    python install/pack.py app-from-zero

打成套件（解压后每个技能各占一个文件夹，适合不懂技术的用户一次拿走）:
    python install/pack.py --bundle app-from-zero app-doctor oss-reuse

单个技能的打包规则:
- SKILL.md 放在压缩包根层，平台才找得到
- 目录最多两层：assets/ 里的子目录整体压成 assets/<名字>.zip
- 不带 node_modules、dist、缓存和本地数据库
"""

import argparse
import re
from io import BytesIO
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
BUNDLE_NAME = "app-builder-suite"
INCLUDE = ("SKILL.md", "README.md", "settings.example.json", "agents/openai.yaml",
           "scripts/*.py", "scripts/*.ps1", "scripts/*.sh", "scripts/requirements.txt",
           "references/*.md", "tests/test_*.py")

# 打包时要跳过的目录：装依赖后的产物和缓存不进包。
SKIP_PARTS = {"node_modules", "__pycache__", ".venv", "dist", "build", ".pytest_cache",
              ".git", ".DS_Store", "coverage", "explore-output", "settings.local.json"}
# 本地状态不进包。
SKIP_SUFFIX = {".db", ".db-journal", ".db-shm", ".db-wal", ".sqlite", ".sqlite3", ".log", ".pyc"}
# 平台限制上传包不超过 3MB。
MAX_BYTES = 3 * 1024 * 1024


def read_entry(path):
    """只对文本统一换行，保留 PNG 等二进制资源的每一个字节。"""
    data = path.read_bytes()
    if path.suffix.lower() == ".ps1":
        return data.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
    if path.suffix.lower() in {".md", ".py", ".json", ".yaml", ".txt", ".svg",
                               ".sh", ".js", ".mjs", ".ts", ".tsx", ".css", ".html"}:
        return data.replace(b"\r\n", b"\n")
    return data


def skipped(path, root):
    """这个文件要不要排除。"""
    if SKIP_PARTS & set(path.relative_to(root).parts):
        return True
    if path.suffix.lower() in SKIP_SUFFIX:
        return True
    return path.name == ".env" or (path.name.startswith(".env.") and path.name != ".env.example")


def collect(source):
    """技能目录里需要打包的文件。"""
    if not (source / "SKILL.md").is_file() or source.is_symlink():
        raise ValueError(f"技能目录无效: {source}")
    files = set()
    for pattern in INCLUDE:
        for path in source.glob(pattern):
            if path.is_file() and not skipped(path, source):
                files.add(path)
    return sorted(files)


def collect_assets(source):
    """assets/ 下的资源。文件直接收，子目录整体压成一个 zip，保证包内不超过两层目录。"""
    assets = source / "assets"
    if not assets.is_dir():
        return []
    result = []
    for path in sorted(assets.iterdir()):
        if path.is_symlink():
            continue
        if path.is_file():
            if not skipped(path, assets):
                result.append((path.name, read_entry(path)))
        elif path.is_dir():
            members = []
            for member in sorted(path.rglob("*")):
                if member.is_file() and not member.is_symlink() and not skipped(member, path):
                    members.append((member, member.relative_to(path).as_posix()))
            result.append((path.name + ".zip", zip_bytes(members)))
    return result


def zip_bytes(members):
    """把 (路径, 包内名) 列表压成 zip 字节。"""
    buffer = BytesIO()
    with ZipFile(buffer, "w") as archive:
        for path, entry in members:
            info = ZipInfo(entry)
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, read_entry(path), ZIP_DEFLATED)
    return buffer.getvalue()


def write_entry(archive, name, data):
    """写入一个文件，固定时间和权限，避免仅因换电脑或文件时间变化产生二进制差异。"""
    info = ZipInfo(name)
    info.create_system = 3
    info.external_attr = 0o100644 << 16
    archive.writestr(info, data, ZIP_DEFLATED)


def check_inside(path, source):
    """包内文件必须来自当前技能目录。"""
    if path.is_symlink() or not path.resolve().is_relative_to(source):
        raise ValueError(f"包内文件必须来自当前技能目录 {path}")


def skill_entries(source):
    for path in collect(source):
        check_inside(path, source)
        yield path.relative_to(source).as_posix(), read_entry(path)
    for entry, data in collect_assets(source):
        yield f"assets/{entry}", data


def portable_skill(data):
    """手动安装套件保留标准字段，单包另含中英文简介和示例。"""
    header, body = data.decode("utf-8").removeprefix("---\n").split("\n---\n", 1)
    skip_keys = {"version", "author", "display_name", "display_name_en", "description_zh",
                 "description_en", "examples_zh", "examples_en"}
    blocks = re.split(r"\n(?=[\w-]+:)", header)
    kept = [block for block in blocks if block.partition(":")[0] not in skip_keys]
    return ("---\n" + "\n".join(kept) + "\n---\n" + body).encode("utf-8")


def package(name):
    """打成一个技能包。"""
    source = ROOT / "skills" / name
    entries = list(skill_entries(source))
    destination = ROOT / "packages" / f"{name}.zip"
    destination.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(destination, "w") as archive:
        write_entry(archive, "LICENSE", (ROOT / "LICENSE").read_bytes())
        for entry, data in entries:
            write_entry(archive, entry, data)
    report(destination)


def bundle_entries(names):
    """套件内的相对路径和文件内容，供打包与校验共用。"""
    for name in names:
        for entry, data in skill_entries(ROOT / "skills" / name):
            if entry == "SKILL.md":
                data = portable_skill(data)
            yield f"{name}/{entry}", data


def package_bundle(names, out_name):
    """把多个技能打成一个套件包，解压后每个技能各占一个文件夹。"""
    destination = ROOT / "packages" / f"{out_name}.zip"
    destination.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(destination, "w") as archive:
        write_entry(archive, "LICENSE", (ROOT / "LICENSE").read_bytes())
        for entry, data in bundle_entries(names):
            write_entry(archive, entry, data)
    report(destination)


def report(destination):
    """打印包的大小，超过平台上限时提醒。"""
    size = destination.stat().st_size
    print(f"{destination}  ({size / 1024:.1f} KB)")
    if size > MAX_BYTES:
        print("警告：超过平台 3MB 上限，上传会被拒绝")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("skill", nargs="?", choices=sorted(p.name for p in (ROOT / "skills").iterdir()
                                                           if (p / "SKILL.md").is_file()))
    parser.add_argument("--bundle", nargs="+", metavar="SKILL", help="把多个技能打成一个套件包")
    parser.add_argument("--out", default=BUNDLE_NAME, help="套件包文件名，不带 .zip")
    args = parser.parse_args()
    if args.bundle:
        package_bundle(args.bundle, args.out)
    elif args.skill:
        package(args.skill)
    else:
        parser.error("要指定一个技能名，或用 --bundle 打包套件")


if __name__ == "__main__":
    main()
