"""离线回归测试。所有设置和进程标记写入临时目录。"""
import json
import os
import queue
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import Mock, patch

SKILL = Path(__file__).resolve().parents[1]
APP_PATH = SKILL / "assets/market-ticker"
if not APP_PATH.is_dir():
    APP_PATH = APP_PATH.with_suffix(".zip")
sys.path.insert(0, str(APP_PATH))
from market_ticker import catalog, daemon, mcp_server, overlay, render, settings, util
from market_ticker.engine import Engine
from market_ticker.providers import PROVIDERS, Quote, providers_for
from market_ticker.util import FetchError, NetKind

ETH = "crypto.eth.usdt"
GOLD = "gold.hf.xau"


class TickerTests(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.home = Path(self.stack.enter_context(tempfile.TemporaryDirectory()))
        self.stack.enter_context(patch.dict(os.environ, MARKET_TICKER_HOME=str(self.home)))
        self.settings = settings.Settings()
        self.engine = Engine(self.settings)
        self.addCleanup(self.engine.close)

    def test_usdt_is_not_the_first_pair_with_that_quote_currency(self):
        self.assertEqual(catalog.resolve("USDT")["id"], "crypto.usdt.peg")
        self.assertEqual(catalog.search("USDT", limit=1)[0]["id"], "crypto.usdt.peg")
        self.assertEqual(catalog.resolve("ETHUSDT")["id"], ETH)
        self.assertIsNone(catalog.resolve("STOP"))
        self.assertEqual(providers_for(catalog.resolve("USDT"), {}), ["coingecko"])

    def test_no_usd_fallback_for_unreachable_contracts(self):
        for market in ("spot", "perp"):
            self.settings.set("market_type", market)
            for source in ("binance", "okx", "bybit"):
                provider = PROVIDERS[f"{source}_{market}"]
                self.stack.enter_context(patch.object(
                    provider, "fetch_batch", side_effect=FetchError(NetKind.UNREACHABLE, "超时")
                ))
            cg = self.stack.enter_context(patch.object(PROVIDERS["coingecko"], "fetch_batch"))
            quote = self.engine.get_quotes([ETH], force=True)[0]
            self.assertEqual(quote.status, "unsupported")
            self.assertIsNone(quote.price)
            self.assertEqual(len(quote.attempts), 3)
            cg.assert_not_called()

    def test_cooldown_keeps_backup_and_other_assets(self):
        self.engine._mark_provider("binance_perp", NetKind.BLOCKED, "403")
        with patch.object(PROVIDERS["okx_perp"], "fetch_batch",
                          return_value={ETH: Quote(12, source="okx_perp")}), \
             patch.object(PROVIDERS["sina"], "fetch_batch",
                          return_value={GOLD: Quote(34, source="sina")}):
            quotes = self.engine.get_quotes([ETH, GOLD])
        self.assertEqual([q.source for q in quotes], ["okx_perp", "sina"])
        self.assertEqual(quotes[0].attempts[0]["status"], NetKind.BLOCKED)

    def test_cache_honors_refresh_and_market_change(self):
        with patch.object(PROVIDERS["binance_perp"], "fetch_batch",
                          return_value={ETH: Quote(12)}) as perp, \
             patch.object(PROVIDERS["binance_spot"], "fetch_batch",
                          return_value={ETH: Quote(34)}):
            self.engine.get_quotes([ETH])
            self.engine.get_quotes([ETH])
            self.assertEqual(perp.call_count, 1)
            self.engine.get_quotes([ETH], force=True)
            self.assertEqual(perp.call_count, 2)
            self.settings.set("market_type", "spot")
            self.assertEqual(self.engine.get_quotes([ETH])[0].price, 34)

    def test_network_report_distinguishes_unknown_bad_data_and_unreachable(self):
        report = self.engine.network_report()
        summary = render.class_support_summary(report)
        self.assertIn("尚未探测", summary)
        self.assertNotIn("不支持", summary)
        self.engine._mark_provider("coingecko", NetKind.OK, "")
        self.engine._mark_provider("binance_spot", NetKind.OK, "")
        for key in ("binance_perp", "bybit_perp", "okx_perp"):
            self.engine._mark_provider(key, NetKind.UNREACHABLE, "超时")
        self.assertEqual(self.engine.network_report()["classes"]["crypto"]["status"], "unsupported")
        self.engine._mark_provider("okx_perp", NetKind.BAD_DATA, "解析失败")
        self.assertEqual(self.engine.network_report()["classes"]["crypto"]["status"], "error")

    def test_short_names_arrive_at_mcp_as_catalog_ids(self):
        backend = Mock()
        backend.quotes.return_value = ([], {})
        mcp_server.tool_ticker_quotes(backend, {"ids": ["ETH", "伦敦金", "ETH/USDT"]})
        backend.quotes.assert_called_once_with([ETH, GOLD], force=False)
        result = mcp_server.tool_ticker_quotes(backend, {"ids": ["不存在的标的"]})
        self.assertTrue(result["isError"])

    def test_proxy_is_not_echoed_or_reused_after_switching_to_auto(self):
        url = "https://example.invalid/"
        proxy = "http://example.invalid:9090"
        custom = {"proxy": proxy, "proxy_mode": "custom"}
        backend = Mock()
        backend.get_settings.return_value = backend.update_settings.return_value = custom
        for args in ({}, custom):
            reply = mcp_server.tool_ticker_settings(backend, args)["content"][0]["text"]
            self.assertNotIn(proxy, reply)
            self.assertIn("已配置", reply)
        backend.update_settings.assert_called_once_with(custom)
        with patch.dict(util._ROUTE_CACHE, clear=True):
            util.remember_route(url, proxy)
            self.assertNotIn(proxy, util.route_of(url))
            self.assertEqual(util.proxy_candidates(url, custom), [proxy])
            self.assertEqual(util.proxy_candidates(url, {"proxy_mode": "auto"}), [None, ""])

    def test_mcp_reads_real_settings_response_and_stopped_overlay(self):
        backend = mcp_server.Backend()
        service = daemon.Daemon()
        self.addCleanup(service.engine.close)
        with patch.object(service, "_open_settings_window", return_value={"opened": True}), \
             patch.object(backend, "_request", side_effect=lambda p, method="GET", body=None:
                          service.handle(method, p, {}, body or {})):
            result = mcp_server.tool_ticker_overlay(backend, {"action": "settings"})
            self.assertIn("已经打开", result["content"][0]["text"])
            result = mcp_server.tool_ticker_overlay(backend, {"action": "status"})
            self.assertIn("没有运行", result["content"][0]["text"])
            settings.write_overlay_state(os.getpid())
            self.assertTrue(backend.overlay("status")["running"])
        with patch.object(backend, "_request", return_value=None):
            backend.overlay("hide")
            self.assertFalse(backend.overlay("status")["overlay_visible"])
            self.assertTrue(backend.overlay("show")["overlay_visible"])
            self.assertTrue(mcp_server.tool_ticker_overlay(backend, {"action": "settings"})["isError"])

    def test_daemon_health_check_never_signals_process(self):
        (self.home / "daemon.json").write_text('{"pid":110,"port":8756,"alive":true}', encoding="utf8")
        with patch.object(daemon, "build_opener") as opener, patch("os.kill") as kill:
            response = opener.return_value.open.return_value.__enter__.return_value
            response.read.return_value = b'{"ok":true,"name":"market-ticker","pid":110}'
            self.assertTrue(daemon.is_running())
            response.read.return_value = b'{"ok":true,"name":"market-ticker","pid":111}'
            self.assertFalse(daemon.is_running())
            kill.assert_not_called()

    def test_no_other_installation_is_detected_in_empty_home(self):
        out = subprocess.run([sys.executable, SKILL / "scripts/selfcheck.py"], capture_output=True,
                             env=dict(os.environ, PYTHONUTF8="1"), encoding="utf8")
        self.assertIn("后台服务未响应", out.stdout)
        self.assertNotIn("后台服务在跑", out.stdout)

    def test_install_from_nested_zip_preserves_settings_and_python_path(self):
        extracted = self.home / "中文 path" / "market-ticker"
        assets = extracted / "assets"
        assets.mkdir(parents=True)
        shutil.copyfile(SKILL / "assets/mcp.json", assets / "mcp.json")
        script = extracted / "scripts/install_app.py"
        script.parent.mkdir()
        shutil.copyfile(SKILL / "scripts/install_app.py", script)
        archive_path = assets / "market-ticker.zip"
        if APP_PATH.is_file():
            shutil.copyfile(APP_PATH, archive_path)
        else:
            with zipfile.ZipFile(archive_path, "w") as archive:
                for path in (APP_PATH / "market_ticker").glob("*.py"):
                    archive.write(path, "market_ticker/" + path.name)
        self.settings.set_watchlist([ETH, GOLD])
        saved = self.settings.path.read_bytes()
        for _ in range(2):
            subprocess.run([sys.executable, script, "--no-launch"], check=True, capture_output=True,
                           env=dict(os.environ, PYTHONUTF8="1"))
        app = self.home / "app"
        self.assertTrue((app / "market_ticker/__main__.py").is_file())
        self.assertFalse((app / "market_ticker/market_ticker").exists())
        self.assertEqual(self.settings.path.read_bytes(), saved)
        conf = json.loads((self.home / "adapters/mcp.json").read_bytes())
        server = conf["mcpServers"]["market-ticker"]
        self.assertEqual(server["command"], sys.executable)
        self.assertEqual(Path(server["env"]["PYTHONPATH"]), app.resolve())

    def test_cli_watchlist_and_example(self):
        sample = json.loads((SKILL / "settings.example.json").read_bytes())
        self.assertEqual(sample["watchlist"], [ETH, GOLD])
        env = dict(os.environ, PYTHONPATH=str(APP_PATH))
        for value in ("ETH,伦敦金,ETH", json.dumps([ETH, GOLD])):
            subprocess.run([sys.executable, "-m", "market_ticker", "config", "watchlist", value],
                           env=env, capture_output=True, check=True)
            self.assertEqual(settings.Settings().watchlist(), [ETH, GOLD])

    @unittest.skipUnless(os.name == "nt", "只在 Windows 验证原生挂件")
    def test_refresh_timestamp_throttles_timer_and_manual_refresh_bypasses_cache(self):
        from market_ticker.win_overlay import WinOverlay
        widget = object.__new__(WinOverlay)
        widget._data_queue = queue.Queue()
        widget._data_queue.put({"data": {"quotes": []}})
        widget._render = Mock()
        widget._last_update = 0
        widget._on_data()
        self.assertGreater(widget._last_update, 0)
        widget.settings = self.settings
        widget._apply_settings = Mock()
        widget._mode = "desktop"
        widget._force_refresh = False
        with patch("threading.Thread") as thread:
            widget._on_timer()
            thread.assert_not_called()
        widget.client = Mock()
        widget.hwnd = 0
        with patch("market_ticker.win_overlay.user32"):
            widget._fetch(force=True)
        widget.client.request.assert_called_once_with("/api/quotes?force=1")

    def test_real_listbox_selects_gold_after_category_headings(self):
        try:
            import tkinter as tk
        except ImportError:
            self.skipTest("缺少 Tk")
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest("没有图形桌面")
        root.withdraw()
        self.addCleanup(root.destroy)
        self.settings.set_watchlist([ETH])
        original = tk.Toplevel.__init__

        def hidden(win, parent):
            original(win, parent)
            win.withdraw()

        with patch.object(tk.Toplevel, "__init__", hidden), patch.object(tk.Toplevel, "lift"), \
             patch.object(tk.Toplevel, "focus_force"):
            win = overlay.open_settings_window(root, self.settings, Mock(request=Mock(return_value=None)))
        widgets = [child for frame in win.winfo_children() for child in frame.winfo_children()]
        box = next(child for child in widgets if isinstance(child, tk.Listbox))
        root.update_idletasks()
        box.winfo_id()  # 隐藏窗口也要创建底层控件，才能接收 Tk 事件。
        row = next(idx for idx, s in enumerate(box.get(0, "end")) if "伦敦金" in s)
        box.selection_set(row)
        box.event_generate("<<ListboxSelect>>")
        root.update()
        self.assertIn("●", box.get(row))
        save = next(w for w in widgets if w.winfo_class() == "TButton" and w.cget("text") == "保存")
        save.invoke()
        self.assertEqual(self.settings.watchlist(), [ETH, GOLD])


if __name__ == "__main__":
    unittest.main()
