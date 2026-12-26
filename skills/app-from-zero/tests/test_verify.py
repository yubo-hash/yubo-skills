"""verify.py 的离线测试。"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "verify.py"
INIT = Path(__file__).resolve().parents[1] / "scripts" / "project_init.py"


class TestVerify(unittest.TestCase):
    def run_verify(self, tmp, *args):
        return subprocess.run([sys.executable, str(SCRIPT), "--dir", tmp, "--json", *args],
                              capture_output=True, text=True, encoding="utf-8")

    def test_empty_dir_reports_problems(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = self.run_verify(tmp)
            self.assertEqual(result.returncode, 1)
            payload = json.loads(result.stdout)
            self.assertEqual(payload["verdict"], "有问题")
            names = {c["name"] for c in payload["checks"]}
            self.assertIn("项目档案", names)
            self.assertIn("项目文件", names)

    def test_initialised_project_passes_docs_check(self):
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run([sys.executable, str(INIT), "--name", "A", "--dir", tmp], check=True,
                           capture_output=True, text=True, encoding="utf-8")
            result = self.run_verify(tmp, "--fast")
            payload = json.loads(result.stdout)
            docs = [c for c in payload["checks"] if c["name"] == "项目档案"]
            self.assertEqual(docs[0]["level"], "ok")

    def test_split_starter_layout_and_failed_frontend_build(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            subprocess.run([sys.executable, str(INIT), "--name", "A", "--dir", tmp, "--starter"],
                           check=True, capture_output=True)
            (root / "backend/.env").write_text('DATABASE_URL="file:./dev.db"', encoding="utf-8")
            (root / "backend/prisma/dev.db").touch()
            for name in ("backend", "frontend"):
                (root / name / "node_modules").mkdir()
                scripts = {"build": 'node -e "process.exit(1)"'} if name == "frontend" else {}
                (root / name / "package.json").write_text(json.dumps({"scripts": scripts}), encoding="utf-8")
            result = self.run_verify(tmp, "--fast")
            self.assertEqual(result.returncode, 0, result.stdout)
            checks = {c["name"]: c["level"] for c in json.loads(result.stdout)["checks"]}
            for name in ("项目文件", "本机配置 .env", "数据库文件", "backend 依赖", "frontend 依赖"):
                self.assertEqual(checks[name], "ok", name)
            result = self.run_verify(tmp)
            self.assertEqual(result.returncode, 1, result.stdout)
            self.assertTrue(any("frontend" in c["name"] and c["level"] == "error"
                                for c in json.loads(result.stdout)["checks"]))

    def test_env_example_hint(self):
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run([sys.executable, str(INIT), "--name", "A", "--dir", tmp], check=True,
                           capture_output=True, text=True, encoding="utf-8")
            result = self.run_verify(tmp, "--fast")
            payload = json.loads(result.stdout)
            env = [c for c in payload["checks"] if c["name"] == "本机配置 .env"]
            self.assertEqual(env[0]["level"], "warn")
            self.assertIn(".env", env[0]["fix"])


if __name__ == "__main__":
    unittest.main()
