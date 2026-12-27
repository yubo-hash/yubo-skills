import sys
import os
import unittest

APP_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        "assets", "market-ticker")
sys.path.insert(0, APP_PATH if os.path.isdir(APP_PATH) else APP_PATH + ".zip")

from market_ticker.overlay import ANCHOR_LABELS, TRANSPARENT_RGB


class TestSettingsDialogContract(unittest.TestCase):
    def test_anchor_options(self):
        values = [v for v, _label in ANCHOR_LABELS]
        for expected in ("top-left", "top-right", "bottom-left", "bottom-right", "free"):
            self.assertIn(expected, values)

    def test_every_anchor_has_a_label(self):
        for value, label in ANCHOR_LABELS:
            self.assertTrue(value)
            self.assertTrue(label)


@unittest.skipUnless(os.name == "nt", "原生分层窗口只在 Windows 上存在")
class TestNativeOverlayHelpers(unittest.TestCase):
    def test_bgra_premultiplied_byte_order(self):
        from PIL import Image

        from market_ticker.win_overlay import to_bgra_premultiplied

        image = Image.new("RGBA", (1, 1), (255, 0, 0, 128))
        data = to_bgra_premultiplied(image)
        # UpdateLayeredWindow 要 BGRA，且颜色要按 alpha 预乘
        b, g, r, a = data
        self.assertEqual((b, g, r, a), (0, 0, 128, 128))

    def test_opaque_pixel_is_unchanged(self):
        from PIL import Image

        from market_ticker.win_overlay import to_bgra_premultiplied

        image = Image.new("RGBA", (1, 1), (10, 20, 30, 255))
        self.assertEqual(tuple(to_bgra_premultiplied(image)), (30, 20, 10, 255))


if __name__ == "__main__":
    unittest.main()
