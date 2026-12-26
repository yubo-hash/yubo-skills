"""在 packages/ 生成可单独导入的技能 ZIP。只收录发布所需的文件。"""

import argparse
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
INCLUDE = ("SKILL.md", "README.md", "settings.example.json", "agents/openai.yaml",
           "scripts/*.py", "scripts/requirements.txt", "references/*.md", "tests/test_*.py")


def package(name):
    source = ROOT / "skills" / name
    if not (source / "SKILL.md").is_file() or source.is_symlink():
        raise ValueError("技能目录无效")
    files = {path for pattern in INCLUDE for path in source.glob(pattern) if path.is_file()}
    destination = ROOT / "packages" / f"{name}.zip"
    destination.parent.mkdir(exist_ok=True)
    with ZipFile(destination, "w") as archive:
        for path in [ROOT / "LICENSE", *sorted(files)]:
            if path.parent == ROOT:
                entry = path.name
            else:
                if path.is_symlink() or not path.resolve().is_relative_to(source):
                    raise ValueError(f"包内文件必须来自当前技能目录 {path}")
                entry = path.relative_to(source).as_posix()
            # 固定时间和权限，避免仅因换电脑或文件时间变化产生二进制差异。
            info = ZipInfo(entry)
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, path.read_bytes().replace(b"\r\n", b"\n"), ZIP_DEFLATED)
    print(destination)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("skill", choices=sorted(p.name for p in (ROOT / "skills").iterdir()
                                                if (p / "SKILL.md").is_file()))
    package(parser.parse_args().skill)
