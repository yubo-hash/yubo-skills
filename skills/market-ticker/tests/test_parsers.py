"""各家行情接口的解析规则。"""
import os
import sys
import unittest

APP_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        "assets", "market-ticker")
sys.path.insert(0, APP_PATH if os.path.isdir(APP_PATH) else APP_PATH + ".zip")

from market_ticker import catalog, providers  # noqa: E402
from market_ticker.util import NetKind, to_float  # noqa: E402


class TestSina(unittest.TestCase):
    def test_parse_stock(self):
        text = (
            'var hq_str_sh600519="贵州茅台,1518.750,1526.750,1531.490,1537.700,'
            '1518.000,1531.300,1531.490,1531.490,2068055";'
        )
        rows = providers._sina_rows(text)
        item = catalog.BY_ID["stock.sh600519"]
        quote = providers._sina_quote(rows["SH600519"], item)
        self.assertAlmostEqual(quote.price, 1531.49, places=2)
        self.assertAlmostEqual(quote.change_pct, (1531.49 - 1526.75) / 1526.75 * 100, places=3)
        self.assertEqual(quote.currency, "CNY")

    def test_parse_index(self):
        text = 'var hq_str_sh000001="上证指数,3577.8310,3583.7241,3557.7365,3600.3928,3555.5924";'
        rows = providers._sina_rows(text)
        quote = providers._sina_quote(rows["SH000001"], catalog.BY_ID["index.sh000001"])
        self.assertAlmostEqual(quote.price, 3557.7365, places=4)

    def test_parse_overseas_gold(self):
        text = (
            'var hq_str_hf_XAU="3636.76,3624.210,3636.76,3636.96,3662.64,3606.47,'
            '02:45:00,3624.21,3624.00,0,0,0,2026-12-25,伦敦金（现货黄金）";'
        )
        rows = providers._sina_rows(text)
        quote = providers._sina_quote(rows["HF_XAU"], catalog.BY_ID["gold.hf.xau"])
        self.assertAlmostEqual(quote.price, 3636.76, places=2)
        self.assertAlmostEqual(quote.change_pct, (3636.76 - 3624.21) / 3624.21 * 100, places=3)
        self.assertEqual(quote.currency, "USD")

    def test_parse_shanghai_gold(self):
        text = (
            'var hq_str_gds_AU9999="785.50,0,782.00,785.50,785.50,779.50,02:30:00,'
            '782.25,783.00,6880,74.00,101.00,2026-12-26,沪金99";'
        )
        rows = providers._sina_rows(text)
        quote = providers._sina_quote(rows["GDS_AU9999"], catalog.BY_ID["gold.gds.au9999"])
        self.assertAlmostEqual(quote.price, 785.50, places=2)
        self.assertAlmostEqual(quote.change_pct, (785.50 - 782.00) / 782.00 * 100, places=3)


class TestTencent(unittest.TestCase):
    def test_parse_stock(self):
        text = (
            'v_sh600519="1~贵州茅台~600519~1531.49~1526.75~1518.75~2068055~'
            '3166580645~0~0~0~0~0~0~0~0~0~0~0~0~0~0~0~0~0~0~0~0~0~0~0~0~0~'
            '0~0~0~0~2026-12-25~15:00:03~0";'
        )
        rows = providers._tencent_rows(text)
        quote = providers._tencent_quote(rows["SH600519"], catalog.BY_ID["stock.sh600519"])
        self.assertAlmostEqual(quote.price, 1531.49, places=2)

    def test_parse_overseas(self):
        text = (
            'v_hf_XAU="3636.76,0.35,3636.76,3636.96,3662.64,3606.47,02:45:00,'
            '3624.21,3624.00,0,0,0,2026-12-25,伦敦金（现货黄金）";'
        )
        rows = providers._tencent_rows(text)
        fields = rows["HF_XAU"]
        self.assertEqual(to_float(fields[0]), 3636.76)
        self.assertEqual(to_float(fields[1]), 0.35)


class TestEastmoney(unittest.TestCase):
    def test_scale_by_decimal_places(self):
        """f1 是小数位数，价格要除以 10^f1（ETF 三位、股票两位）。"""
        for f1, f2, expected in ((2, 153149, 1531.49), (3, 3978, 3.978), (3, 7407, 7.407)):
            scale = 10 ** f1
            self.assertAlmostEqual(to_float(f2) / scale, expected, places=3)

    def test_pct_scale(self):
        self.assertAlmostEqual(to_float(-72) / 100, -0.72, places=4)


class TestProviderOrder(unittest.TestCase):
    def test_crypto_uses_market_type(self):
        settings = {"market_type": "perp"}
        chain = providers.providers_for(catalog.BY_ID["crypto.eth.usdt"], settings)
        self.assertIn("binance_perp", chain)
        self.assertNotIn("binance_spot", chain)

        settings = {"market_type": "spot"}
        chain = providers.providers_for(catalog.BY_ID["crypto.eth.usdt"], settings)
        self.assertIn("binance_spot", chain)
        self.assertNotIn("binance_perp", chain)

    def test_a_share_chain_starts_with_reliable_source(self):
        chain = providers.providers_for(catalog.BY_ID["index.sh000001"], {})
        self.assertEqual(chain[0], "tencent")

    def test_otc_fund_uses_fund_api(self):
        chain = providers.providers_for(catalog.BY_ID["fund.otc.110022"], {})
        self.assertEqual(chain[0], "fundmobapi")


if __name__ == "__main__":
    unittest.main()
