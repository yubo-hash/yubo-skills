"""
离线单元测试：只验证链接解析逻辑，不触网。

运行：python -m unittest discover -s tests -v
（若放在技能目录内，用 .venv/Scripts/python.exe）
"""

import os
import sys
import unittest
from unittest.mock import Mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))

import resolve  # noqa: E402


class TestExtractUrls(unittest.TestCase):
    def test_plain_link(self):
        self.assertEqual(resolve.extract_urls("https://v.douyin.com/abc123/"),
                         ["https://v.douyin.com/abc123/"])

    def test_share_text_with_chinese(self):
        text = ("7.86 复制打开抖音，看看【某人的作品】这个视频真好看 "
                "https://v.douyin.com/iLYNG8vA/ 复制此链接，打开Dou音搜索，直接观看视频！")
        urls = resolve.extract_urls(text)
        self.assertEqual(len(urls), 1)
        self.assertIn("v.douyin.com/iLYNG8vA", urls[0])

    def test_multiple_links(self):
        text = "第一个 https://v.douyin.com/aaa/ 第二个 https://v.kuaishou.com/bbb"
        urls = resolve.extract_urls(text)
        self.assertEqual(len(urls), 2)

    def test_trailing_punctuation_stripped(self):
        urls = resolve.extract_urls("看这个 https://v.douyin.com/xyz/。")
        self.assertEqual(urls[0], "https://v.douyin.com/xyz/")


class TestPlatformDetection(unittest.TestCase):
    def test_douyin(self):
        self.assertEqual(resolve.platform_of("https://www.douyin.com/video/123"), "douyin")
        self.assertEqual(resolve.platform_of("https://v.douyin.com/abc"), "douyin")

    def test_kuaishou(self):
        self.assertEqual(resolve.platform_of("https://www.kuaishou.com/short-video/abc"), "kuaishou")
        self.assertEqual(resolve.platform_of("https://v.kuaishou.com/abc"), "kuaishou")

    def test_unsupported(self):
        self.assertIsNone(resolve.platform_of("https://www.ixigua.com/123"))
        self.assertIsNone(resolve.platform_of("https://www.bilibili.com.example.com/video/BV1xx"))
        self.assertIsNone(resolve.platform_of("https://example.com/x"))


class TestDouyinId(unittest.TestCase):
    def test_video(self):
        self.assertEqual(resolve.extract_douyin_id("https://www.douyin.com/video/7315711007567924489"),
                         "7315711007567924489")

    def test_note(self):
        self.assertEqual(resolve.extract_douyin_id("https://www.douyin.com/note/7315711007567924489"),
                         "7315711007567924489")

    def test_modal_id(self):
        self.assertEqual(resolve.extract_douyin_id("https://www.douyin.com/jingxuan?modal_id=7584665891071282432"),
                         "7584665891071282432")

    def test_share_page(self):
        self.assertEqual(resolve.extract_douyin_id("https://www.iesdouyin.com/share/video/7315711007567924489/"),
                         "7315711007567924489")


class TestKuaishouId(unittest.TestCase):
    def test_short_video(self):
        self.assertEqual(resolve.extract_kuaishou_id("https://www.kuaishou.com/short-video/3xwzr5dveyqc5fa"),
                         "3xwzr5dveyqc5fa")

    def test_photo_id_query(self):
        self.assertEqual(resolve.extract_kuaishou_id("https://www.kuaishou.com/x?photoId=3xwzr5dveyqc5fa"),
                         "3xwzr5dveyqc5fa")

    def test_author_id(self):
        self.assertEqual(
            resolve.kuaishou_author_id("https://www.kuaishou.com/short-video/abc?authorId=3xv7d3j7hqqpksi"),
            "3xv7d3j7hqqpksi")

    def test_author_id_missing(self):
        self.assertIsNone(resolve.kuaishou_author_id("https://www.kuaishou.com/short-video/abc"))


class TestResolve(unittest.TestCase):
    def test_douyin_share_text(self):
        text = ("看看这个作品 https://v.douyin.com/iLYNG8vA/ 复制此链接打开Dou音搜索")
        session = Mock()
        session.get.return_value = Mock(
            status_code=302, headers={"Location": "https://www.iesdouyin.com/share/video/7315711007567924489/"})
        items = resolve.resolve(text, session=session)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["platform"], "douyin")
        self.assertEqual(items[0]["aweme_id"], "7315711007567924489")

    def test_unsupported_platform_reported(self):
        items = resolve.resolve("https://www.ixigua.com/12345")
        self.assertEqual(items[0]["platform"], None)
        self.assertIn("不支持", items[0]["error"])

    def test_kuaishou_keeps_page_url(self):
        items = resolve.resolve("https://www.kuaishou.com/short-video/abc?authorId=xyz")
        self.assertEqual(items[0]["platform"], "kuaishou")
        self.assertEqual(items[0]["photo_id"], "abc")
        self.assertEqual(items[0]["author_id"], "xyz")
        self.assertIn("authorId=xyz", items[0]["page_url"])


if __name__ == "__main__":
    unittest.main()
