"""repo_check.py 的离线测试（不联网，只测纯函数）。"""
import json
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import repo_check  # noqa: E402


class TestLicenseLight(unittest.TestCase):
    def test_green(self):
        for spdx in ("MIT", "Apache-2.0", "BSD-3-Clause", "ISC"):
            self.assertEqual(repo_check.license_light(spdx), "绿灯", spdx)

    def test_orange_and_red(self):
        self.assertEqual(repo_check.license_light("GPL-3.0"), "橙灯")
        self.assertEqual(repo_check.license_light("AGPL-3.0"), "红灯")
        self.assertEqual(repo_check.license_light("NOASSERTION"), "红灯")
        self.assertEqual(repo_check.license_light(""), "红灯")

    def test_yellow(self):
        self.assertEqual(repo_check.license_light("LGPL-3.0"), "黄灯")
        self.assertEqual(repo_check.license_light("MPL-2.0"), "黄灯")
        self.assertEqual(repo_check.license_light("MIT AND GPL-3.0"), "黄灯")
        self.assertEqual(repo_check.license_light("MIT-Custom"), "黄灯")


class TestSlugParsing(unittest.TestCase):
    def test_repository_link_with_branch_and_query(self):
        with patch.object(repo_check, "fetch", side_effect=[
            (200, {"full_name": "example/app", "updated_at": "2025-01-01T00:00:00Z"}, ""),
            (403, None, "限流"),
        ]) as fetch:
            info, error = repo_check.check_repo("https://github.com/example/app/tree/main?tab=readme", 180)
        self.assertFalse(error)
        self.assertEqual(fetch.call_args_list[0].args[0], "https://api.github.com/repos/example/app")
        self.assertEqual(info.pushed_days_ago, -1)
        self.assertIn("未核实", repo_check.render(info, 180))

    def test_failure_json_has_no_trailing_message(self):
        result = subprocess.run([sys.executable, repo_check.__file__, "--json", "https://example.org/owner/repo"],
                                capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(result.returncode, 1)
        self.assertTrue(json.loads(result.stdout)["failed"])

    def test_bad_format_returns_error(self):
        info, error = repo_check.check_repo("not-a-slug", 180)
        self.assertIsNone(info)
        self.assertIn("owner/repo", error)

    def test_empty_owner_returns_error(self):
        info, error = repo_check.check_repo("/repo", 180)
        self.assertIsNone(info)
        self.assertTrue(error)


class TestFreshness(unittest.TestCase):
    def test_wording(self):
        self.assertIn("很活跃", repo_check.freshness_text(3, 180))
        self.assertIn("不建议", repo_check.freshness_text(900, 180))
        self.assertIn("未知", repo_check.freshness_text(-1, 180))


if __name__ == "__main__":
    unittest.main()
