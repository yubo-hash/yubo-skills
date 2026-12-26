"""project_init.py 的离线测试。"""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "project_init.py"


class TestProjectInit(unittest.TestCase):
    def run_init(self, *args):
        return subprocess.run([sys.executable, str(SCRIPT), *args],
                              capture_output=True, text=True, encoding="utf-8")

    def test_creates_all_documents(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = self.run_init("--name", "报修台账", "--dir", tmp)
            self.assertEqual(result.returncode, 0, result.stderr)
            for name in ("PROJECT.md", "TECH.md", "TODO.md", "BUGS.md", "THIRD_PARTY.md"):
                self.assertTrue((Path(tmp) / name).is_file(), f"缺少 {name}")
                self.assertIn("报修台账", (Path(tmp) / "README.md").read_text(encoding="utf-8"))

    def test_does_not_overwrite_without_force(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.run_init("--name", "A", "--dir", tmp)
            marker = Path(tmp) / "PROJECT.md"
            marker.write_text("我自己写的内容", encoding="utf-8")
            self.run_init("--name", "B", "--dir", tmp)
            self.assertEqual(marker.read_text(encoding="utf-8"), "我自己写的内容")

    def test_starter_rerun_preserves_work_and_feedback(self):
        with tempfile.TemporaryDirectory() as tmp:
            args = ("--dir", tmp, "--starter")
            result = self.run_init("--name", "报修", *args)
            self.assertEqual(result.returncode, 0, result.stderr)
            root = Path(tmp)
            paths = [root / p for p in ("README.md", "frontend/src/App.vue", "ACCEPTANCE.md")]
            for path in paths:
                self.assertTrue(path.is_file(), path)
                path.write_text("我的改动", encoding="utf-8")
            result = self.run_init("--name", "再次生成", *args)
            self.assertEqual(result.returncode, 0, result.stderr)
            for path in paths:
                self.assertEqual(path.read_text(encoding="utf-8"), "我的改动", path)
            result = subprocess.run([sys.executable, str(SCRIPT.with_name("gen_acceptance.py")), "--dir", tmp],
                                    capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(paths[-1].read_text(encoding="utf-8"), "我的改动")

    def test_starter_uses_real_template_even_with_force(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = self.run_init("--name", "示范", "--dir", tmp, "--starter", "--force")
            self.assertEqual(result.returncode, 0, result.stderr)
            root = Path(tmp)
            self.assertIn("/api/tickets", (root / "docs/api.md").read_text(encoding="utf-8"))
            self.assertIn("示范", (root / "README.md").read_text(encoding="utf-8"))
            self.assertTrue((root / "backend/.env.example").is_file())
            self.assertFalse((root / ".env.example").exists())
            self.assertTrue((root / "scripts/acceptance.ps1").is_file())
            self.assertTrue((root / "scripts/local.mjs").is_file())
            self.assertTrue((root / "scripts/runtime.mjs").is_file())

    def test_rejects_target_inside_template(self):
        template = SCRIPT.parents[1] / "assets" / "starter"
        if not template.is_dir():
            self.skipTest("安装包使用压缩模板")
        result = self.run_init("--name", "测试", "--dir", str(template), "--starter")
        self.assertNotEqual(result.returncode, 0)

    def test_force_overwrites(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.run_init("--name", "A", "--dir", tmp)
            marker = Path(tmp) / "PROJECT.md"
            marker.write_text("旧内容", encoding="utf-8")
            self.run_init("--name", "B", "--dir", tmp, "--force")
            self.assertIn("B", marker.read_text(encoding="utf-8"))

    def test_shell_templates_keep_braces(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.run_init("--name", "A", "--dir", tmp)
            verify = (Path(tmp) / "scripts" / "verify.sh").read_text(encoding="utf-8")
            self.assertIn("${PYTHON", verify)


if __name__ == "__main__":
    unittest.main()
