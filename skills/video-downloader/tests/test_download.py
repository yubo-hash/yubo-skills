"""离线验证 CLI、文件交付和分轨合并。测试视频和静音轨由本机生成。"""

import contextlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import download
import downloader
import douyin
import kuaishou


URL = "https://www.douyin.com/video/7315711007567924489"
SAMPLE = b"\x00\x00\x00\x18ftypisom" + bytes(24)


def response(data=SAMPLE, status=200, mime="video/mp4", length=None):
    value = MagicMock(status_code=status, headers={
        "Content-Length": str(len(data) if length is None else length), "Content-Type": mime,
    })
    value.__enter__.return_value = value
    value.iter_content.return_value = [data[:5], data[5:]]
    return value


def main(*args):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = download.main([*args, "--json"])
    return code, json.loads(out.getvalue())


class TestCLI(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.config = self.dir / "settings.local.json"
        settings = patch.object(download, "SETTINGS", self.config)
        settings.start()
        self.addCleanup(settings.stop)
        parse = patch.object(download, "_parse_one", return_value={
            "platform": "douyin", "aweme_id": "123456", "title": '演示 / "短片"',
            "quality": "720p", "play_url": "https://media.example/video",
        })
        self.parse = parse.start()
        self.addCleanup(parse.stop)

    def test_info_no_directory_and_mixed_results(self):
        folder = self.dir / "不会创建"
        code, results = main(f"https://example.org/a {URL}", "--info", "--out", str(folder))
        self.assertEqual(code, 1)
        self.assertEqual([r["ok"] for r in results], [False, True])
        self.assertNotIn("path", results[1])
        self.assertFalse(folder.exists())

    def test_invalid_input_and_settings(self):
        self.assertEqual(main("没有链接")[0], 2)
        self.config.write_text('{"quality": "other"}', encoding="utf-8")
        code, results = main(URL)
        self.assertEqual(code, 2)
        self.assertIn("quality", results[0]["error"])
        self.parse.assert_not_called()

    def test_page_explicit_override(self):
        link = "https://www.bilibili.com/video/BV1WF411b7EW/?p=3"
        code, _ = main(link, "--info", "--page", "2")
        self.assertEqual(code, 0)
        self.assertEqual(self.parse.call_args.args[0]["page"], 2)
        self.assertEqual(main(URL, "--page", "2")[0], 2)
        self.assertEqual(main(link, "--page", "0")[0], 2)

    @patch("requests.get")
    def test_settings_precedence_unique_names_and_clean_json(self, get):
        get.return_value = response()
        self.config.write_text(json.dumps({"out_dir": str(self.dir), "quality": "720"}), encoding="utf-8")
        code, results = main(URL)
        self.assertEqual(code, 0)
        self.assertEqual(self.parse.call_args.args[1], "720")
        first = Path(results[0]["path"])
        self.assertEqual(first.parent, self.dir)
        self.assertEqual(first.read_bytes(), SAMPLE)
        first.write_bytes(b"already here")
        _, results = main(URL)
        self.assertTrue(results[0]["path"].endswith("_2.mp4"))
        self.assertEqual(first.read_bytes(), b"already here")
        _, results = main(URL, "--quality", "best", "--out", str(self.dir / "other"))
        self.assertEqual(self.parse.call_args.args[1], "best")
        self.assertEqual(Path(results[0]["path"]).parent.name, "other")


class TestFiles(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.dest = self.dir / "中文 文件.mp4"

    @patch("requests.get")
    def test_bad_response_leaves_no_file(self, get):
        for bad in (response(b""), response(length=9999), response(mime="text/html"),
                    response(b"error page"), response(status=403)):
            get.return_value = bad
            with self.assertRaises(RuntimeError):
                downloader.download("url", self.dest, progress=False)
            self.assertEqual(list(self.dir.iterdir()), [])

    @patch("requests.get")
    def test_retry_backup(self, get):
        get.side_effect = [response(status=503), response()]
        downloader.download("primary", self.dest, progress=False, backup_urls=["primary", "backup"])
        self.assertEqual(self.dest.read_bytes(), SAMPLE)
        self.assertEqual([call.args[0] for call in get.call_args_list], ["primary", "backup"])

    @patch("requests.get")
    @patch.object(downloader, "find_ffmpeg", return_value=None)
    def test_missing_merger_fails_before_download(self, find, get):
        with self.assertRaisesRegex(RuntimeError, "FFmpeg"):
            downloader.download("v", self.dest, audio_urls=["a"])
        get.assert_not_called()

    @patch("requests.get")
    @patch.object(downloader, "find_ffmpeg", return_value="ffmpeg")
    def test_failed_merge_cleans_both_tracks(self, find, get):
        get.return_value = response()
        with patch.object(downloader, "_merge", side_effect=RuntimeError("合并失败")):
            with self.assertRaisesRegex(RuntimeError, "合并失败"):
                downloader.download("v", self.dest, audio_urls=["a"], progress=False)
        self.assertEqual(list(self.dir.iterdir()), [])

    @patch("requests.get")
    def test_real_ffmpeg_two_tracks(self, get):
        ffmpeg = downloader.find_ffmpeg()
        if not ffmpeg:
            self.skipTest("本机没有 FFmpeg")
        video, audio = self.dir / "v.mp4", self.dir / "a.m4a"
        command = [ffmpeg, "-nostdin", "-loglevel", "error"]
        subprocess.run([*command, "-f", "lavfi", "-i", "color=s=64x64:d=0.3",
                        "-c:v", "mpeg4", str(video)], check=True)
        subprocess.run([*command, "-f", "lavfi", "-i", "anullsrc=d=0.3",
                        "-c:a", "aac", str(audio)], check=True)
        get.side_effect = [response(video.read_bytes()), response(audio.read_bytes(), mime="audio/mp4")]
        path, size = downloader.download("v", self.dest, audio_urls=["a"], progress=False)
        self.assertEqual(size, path.stat().st_size)
        subprocess.run([*command, "-i", str(path), "-map", "0:v:0", "-map", "0:a:0",
                        "-f", "null", "-"], check=True)


class TestExistingPlatforms(unittest.TestCase):
    def test_douyin_portrait_and_fallback(self):
        detail = {"video": {"bit_rate": [
            {"bit_rate": 10, "play_addr": {"url_list": ["a"], "width": 720, "height": 1280}},
            {"bit_rate": 20, "play_addr": {"url_list": ["b"]}, "is_h265": 1},
        ]}}
        self.assertEqual(douyin._pick_play_url(detail, "720")["url"], "a")
        self.assertEqual(douyin._pick_play_url(detail, "h264")["url"], "a")
        self.assertEqual(douyin._pick_play_url(detail, "1080")["url"], "b")

    def test_kuaishou_uses_requested_photo(self):
        photos = {f"VisionVideoDetailPhoto:{key}": {"__typename": "VisionVideoDetailPhoto",
                                                  "photoUrl": key} for key in ("first", "second")}
        _, options = kuaishou._collect_photo(photos, "second")
        self.assertEqual(options[0]["url"], "second")


if __name__ == "__main__":
    unittest.main()
