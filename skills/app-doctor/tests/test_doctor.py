"""doctor.py 的离线测试：造一个埋了典型 bug 的项目，看能不能挖出来。"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "doctor.py"

BUGGY_TS = """
import { Controller, Get, Post } from '@nestjs/common';
const API_KEY = "sk-abcdefghijklmnop1234567890";

@Controller('users')
export class UserController {
  @Get() findAll() {
    try { return []; } catch (e) {}
  }
  @Post() create() { return { API_KEY }; }
}
"""

PRISMA = """
model User {
  id    Int    @id @default(autoincrement())
  email String @unique
  name  String?
}
"""

MIGRATION = "CREATE TABLE User (id INTEGER PRIMARY KEY, email TEXT);"


class TestDoctor(unittest.TestCase):
    def build(self, tmp):
        root = Path(tmp)
        (root / "src").mkdir(parents=True, exist_ok=True)
        (root / "prisma" / "migrations" / "0_init").mkdir(parents=True, exist_ok=True)
        (root / "package.json").write_text(
            json.dumps({"name": "x", "scripts": {"test": "node -e \"process.exit(0)\""}}),
            encoding="utf-8")
        (root / "src" / "user.controller.ts").write_text(BUGGY_TS, encoding="utf-8")
        (root / "prisma" / "schema.prisma").write_text(PRISMA, encoding="utf-8")
        (root / "prisma" / "migrations" / "0_init" / "migration.sql").write_text(MIGRATION, encoding="utf-8")
        return root

    def run_doctor(self, tmp, *args):
        return subprocess.run([sys.executable, str(SCRIPT), "--dir", tmp, "--json", *args],
                              capture_output=True, text=True, encoding="utf-8")

    def test_finds_planted_problems(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self.build(tmp)
            result = self.run_doctor(str(root))
            self.assertEqual(result.returncode, 1)
            payload = json.loads(result.stdout)
            titles = [f["title"] for f in payload["findings"]]
            self.assertTrue(any("疑似" in t for t in titles), titles)
            self.assertIn("异常被吞掉了", titles)
            self.assertIn("依赖没有锁版本", titles)
            self.assertIn("模型和数据库对不上", titles)
            self.assertIn("有接口文件里看不到登录校验", titles)
            self.assertGreaterEqual(payload["p0"], 1)
            self.assertNotIn("abcdefghijklmnop1234567890", result.stdout)

    def test_relation_and_unknown_license_are_not_confirmed_defects(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            migration = root / "prisma" / "migrations" / "init"
            migration.mkdir(parents=True)
            (migration / "migration.sql").write_text(MIGRATION, encoding="utf-8")
            (root / "prisma/schema.prisma").write_text(
                "model User {\n  id Int\n  tickets Ticket[]\n}\nmodel Ticket {\n  id Int\n}", encoding="utf-8")
            module = root / "frontend/node_modules/@group/tool"
            module.mkdir(parents=True)
            (module / "package.json").write_text('{"name":"@group/tool"}', encoding="utf-8")
            result = self.run_doctor(str(root))
            self.assertEqual(result.returncode, 0, result.stdout)
            payload = json.loads(result.stdout)
            self.assertEqual(payload["p2"], 1)
            self.assertIn("@group/tool", result.stdout)

    def test_model_drift_names_missing_field(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self.build(tmp)
            result = self.run_doctor(str(root))
            payload = json.loads(result.stdout)
            drift = [f for f in payload["findings"] if f["title"] == "模型和数据库对不上"]
            self.assertTrue(drift)
            self.assertIn("User.name", drift[0]["detail"])

    def test_clean_project_has_no_p0(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "package.json").write_text(json.dumps({"name": "x", "scripts": {}}), encoding="utf-8")
            (root / "package-lock.json").write_text("{}", encoding="utf-8")
            result = self.run_doctor(str(root))
            payload = json.loads(result.stdout)
            self.assertEqual(payload["p0"], 0)


if __name__ == "__main__":
    unittest.main()
