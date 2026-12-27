import sys
import os
import unittest

APP_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        "assets", "market-ticker")
sys.path.insert(0, APP_PATH if os.path.isdir(APP_PATH) else APP_PATH + ".zip")

from market_ticker.card import CardRenderer, flatten_to_key, price_text


class _Settings:
    def __init__(self, **extra):
        self._data = {"theme": "dark", "up_color": "red"}
        self._data.update(extra)

    def get(self, key, default=None):
        return self._data.get(key, default)


class TestCardRenderer(unittest.TestCase):
    def _render(self, quotes=None, network=None, dpr=1.0):
        renderer = CardRenderer(_Settings(), dpr=dpr)
        return renderer.render(quotes or [], network or {}, "10:00")

    def test_returns_rgba_with_transparent_corners(self):
        image = self._render([{"label": "ETH/USDT", "status": "ok", "price": 1578.11,
                               "change_pct": 0.53, "currency": "USDT"}])
        self.assertEqual(image.mode, "RGBA")
        # 圆角之外必须是透明的，否则贴到桌面上会出现方形色块
        self.assertEqual(image.getpixel((0, 0))[3], 0)
        self.assertEqual(image.getpixel((image.width - 1, image.height - 1))[3], 0)

    def test_card_body_is_opaque(self):
        image = self._render([{"label": "ETH/USDT", "status": "ok", "price": 1578.11,
                               "change_pct": 0.53, "currency": "USDT"}])
        w, h = image.size
        self.assertEqual(image.getpixel((w // 2, h // 2))[3], 255)

    def test_draws_text(self):
        image = self._render([{"label": "ETH/USDT", "status": "ok", "price": 1578.11,
                               "change_pct": 0.53, "currency": "USDT"}])
        # 卡片底色是深灰，文字是浅色，所以一定要能找到明显更亮的像素
        histogram = image.convert("L").histogram()
        bright = sum(count for level, count in enumerate(histogram) if level > 200)
        self.assertGreater(bright, 20)

    def test_unsupported_footnote(self):
        network = {"classes": {"crypto": {"label": "加密货币", "status": "unsupported"}}}
        image = self._render([{"label": "ETH/USDT", "status": "unsupported"}], network)
        self.assertEqual(image.mode, "RGBA")

    def test_high_dpi_scales_up(self):
        small = self._render(dpr=1.0)
        big = self._render(dpr=2.0)
        self.assertGreater(big.width, small.width)
        self.assertGreater(big.height, small.height)

    def test_empty_watchlist(self):
        image = self._render()
        self.assertEqual(image.mode, "RGBA")
        self.assertGreater(image.width, 0)


class TestPriceText(unittest.TestCase):
    def test_usd_prefix(self):
        self.assertEqual(price_text({"price": 3636.7612, "currency": "USD"}), "$3,636.76")

    def test_cny_small_number(self):
        self.assertEqual(price_text({"price": 3.978, "currency": "CNY"}), "3.978")

    def test_missing_price(self):
        self.assertEqual(price_text({"currency": "USDT"}), "—")


class TestFlattenToKey(unittest.TestCase):
    def test_corner_becomes_key_color(self):
        from PIL import Image

        image = Image.new("RGBA", (10, 10), (255, 0, 0, 0))
        flat = flatten_to_key(image, (255, 0, 254))
        self.assertEqual(flat.mode, "RGB")
        self.assertEqual(flat.getpixel((0, 0)), (255, 0, 254))


if __name__ == "__main__":
    unittest.main()
