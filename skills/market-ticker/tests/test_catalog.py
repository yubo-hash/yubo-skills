"""标注目录的检索与解析。"""
import os
import sys
import unittest

APP_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        "assets", "market-ticker")
sys.path.insert(0, APP_PATH if os.path.isdir(APP_PATH) else APP_PATH + ".zip")

from market_ticker import catalog  # noqa: E402


class TestCatalog(unittest.TestCase):
    def test_ids_unique(self):
        ids = [item["id"] for item in catalog.CATALOG]
        self.assertEqual(len(ids), len(set(ids)))

    def test_classes_known(self):
        for item in catalog.CATALOG:
            self.assertIn(item["cls"], catalog.CLASS_ORDER)
            self.assertTrue(item["label"])

    def test_resolve_crypto_pair(self):
        item = catalog.resolve("ETH")
        self.assertIsNotNone(item)
        self.assertEqual(item["id"], "crypto.eth.usdt")

    def test_resolve_with_slash(self):
        item = catalog.resolve("ETH/USDT")
        self.assertIsNotNone(item)
        self.assertEqual(item["id"], "crypto.eth.usdt")

    def test_resolve_chinese_alias(self):
        item = catalog.resolve("以太坊")
        self.assertIsNotNone(item)
        self.assertEqual(item["cls"], "crypto")

    def test_resolve_stock_alias(self):
        item = catalog.resolve("茅台")
        self.assertIsNotNone(item)
        self.assertEqual(item["id"], "stock.sh600519")

    def test_resolve_code(self):
        item = catalog.resolve("600519")
        self.assertIsNotNone(item)
        self.assertEqual(item["id"], "stock.sh600519")

    def test_resolve_index(self):
        item = catalog.resolve("上证指数")
        self.assertEqual(item["id"], "index.sh000001")

    def test_resolve_gold(self):
        item = catalog.resolve("黄金")
        self.assertIsNotNone(item)
        self.assertEqual(item["cls"], "gold")

    def test_resolve_fund(self):
        item = catalog.resolve("沪深300ETF")
        self.assertIsNotNone(item)
        self.assertEqual(item["cls"], "fund")

    def test_resolve_unknown(self):
        self.assertIsNone(catalog.resolve("完全不存在的东西xyz"))

    def test_search_filter_class(self):
        items = catalog.search("", "fund", 50)
        self.assertTrue(items)
        for item in items:
            self.assertEqual(item["cls"], "fund")

    def test_etf_has_market_prefix(self):
        """场内基金要带交易所前缀，腾讯/新浪才认。"""
        for item in catalog.by_class("fund"):
            if item.get("kind") == "etf":
                self.assertTrue(item["qcode"][:2] in ("sh", "sz"), item)


if __name__ == "__main__":
    unittest.main()
