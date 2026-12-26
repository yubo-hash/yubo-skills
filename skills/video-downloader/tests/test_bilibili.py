"""用固定的响应样本验证分 P、画质、权限和错误处理，不访问 B 站。"""

from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import bilibili
import downloader
import resolve


BV = "BV1WF411b7EW"
LINK = f"https://www.bilibili.com/video/{BV}"


class TestLinks(unittest.TestCase):
    def test_plain_ids_and_mobile(self):
        for source, expected in [(BV, BV), ("av297003804", "av297003804"),
                                 (f"https://m.bilibili.com/video/{BV}/", BV)]:
            with self.subTest(source=source):
                item, = resolve.resolve(source)
                self.assertEqual((item["platform"], item["video_id"], item["page"]),
                                 ("bilibili", expected, 1))

    def test_share_and_deduplication(self):
        url = LINK + "/?spm_id_from=123&p=2"
        item, = resolve.resolve(f"【课程】{url}。{url}")
        self.assertEqual(item["video_id"], BV)
        self.assertEqual(item["page"], 2)

    def test_short_link(self):
        session = Mock()
        session.get.return_value = Mock(status_code=302, headers={"Location": LINK + "?p=3"})
        item, = resolve.resolve("看看这个 https://b23.tv/aBc123！", session=session)
        self.assertEqual((item["video_id"], item["page"]), (BV, 3))
        self.assertEqual(session.get.call_count, 1)

    def test_external_redirect_is_not_followed(self):
        session = Mock()
        session.get.return_value = Mock(status_code=302, headers={"Location": "https://example.org/"})
        item, = resolve.resolve("https://b23.tv/example", session=session)
        self.assertIn("error", item)
        self.assertEqual(session.get.call_count, 1)

    def test_invalid_inputs(self):
        for url in (LINK + "?p=-1", LINK + "?p=0", LINK + "?p=abc", LINK + "?p=2&p=3",
                    LINK + "?p=", LINK + "/extra", "https://www.bilibili.com/video/BV123",
                    "https://www.bilibili.com/bangumi/play/ep123", "https://live.bilibili.com/123",
                    "https://b23.tv.example.org/abc"):
            with self.subTest(url=url):
                self.assertIn("error", resolve.resolve(url)[0])


def track(name, height, codec, rate):
    return {"baseUrl": f"https://media.example/{name}", "height": height, "codecs": codec,
            "bandwidth": rate, "backup_url": [f"https://backup.example/{name}"]}


class TestBilibili(unittest.TestCase):
    def setUp(self):
        self.view = {
            "title": "课程", "bvid": BV, "owner": {"name": "老师"}, "rights": {"download": 1},
            "pages": [{"cid": 11, "page": 1, "part": "引言"},
                      {"cid": 22, "page": 2, "part": "习题", "duration": 12}],
        }
        self.dash = {
            "video": [track("v1", 1080, "hev1", 2400), track("v2", 720, "avc1", 1200),
                      track("v3", 480, "avc1", 800)],
            "audio": [track("a1", 0, "mp4a", 600), track("a2", 0, "mp4a", 900)],
        }
        self.play = {"dash": self.dash}
        self.api = patch.object(bilibili, "_data", side_effect=[self.view, self.play])
        self.fetch = self.api.start()
        self.addCleanup(self.api.stop)

    def test_av_selects_requested_part(self):
        info = bilibili.parse("av297003804", page=2)
        self.assertEqual(self.fetch.call_args_list[0].args[1], {"aid": "297003804"})
        self.assertEqual(self.fetch.call_args.args[1]["cid"], 22)
        self.assertEqual(self.fetch.call_args.args[1]["bvid"], BV)
        self.assertEqual(info["duration"], 12000)
        self.assertIn("P2 习题", info["title"])
        self.assertEqual(info["quality"], "1080p")
        self.assertEqual(info["audio_urls"], ["https://media.example/a2", "https://backup.example/a2"])
        self.assertTrue(downloader.build_filename(info).endswith(f"_{BV}_P2.mp4"))

    def test_quality(self):
        for quality, expected in [("720", "720p"), ("h264", "720p"), ("best", "1080p")]:
            self.fetch.side_effect = [self.view, self.play]
            self.assertEqual(bilibili.parse(BV, quality=quality)["quality"], expected)

    def test_only_returns_available_quality(self):
        self.dash["video"] = [track("v", 480, "avc1", 800)]
        self.assertEqual(bilibili.parse(BV, quality="1080")["quality"], "480p")

    def test_out_of_bounds_does_not_fall_back_to_first(self):
        with self.assertRaisesRegex(bilibili.BilibiliError, "共 2 P"):
            bilibili.parse(BV, page=3)
        self.assertEqual(self.fetch.call_count, 1)

    def test_restricted_content_stops_at_metadata(self):
        for rights in ({"download": 0}, {"download": 1, "pay": 1}, {"download": 1, "ugc_pay": 1}):
            self.fetch.reset_mock()
            self.fetch.side_effect = [{**self.view, "rights": rights}]
            with self.assertRaises(bilibili.BilibiliError):
                bilibili.parse(BV)
            self.assertEqual(self.fetch.call_count, 1)

    def test_no_silent_or_preview_file(self):
        for invalid in ({"dash": {"video": self.dash["video"]}},
                        {"dash": self.dash, "is_preview": 1}, {"dash": self.dash, "is_drm": True}):
            self.fetch.side_effect = [self.view, invalid]
            with self.assertRaises(bilibili.BilibiliError):
                bilibili.parse(BV)


if __name__ == "__main__":
    unittest.main()
