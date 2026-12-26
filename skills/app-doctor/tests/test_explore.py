"""explore.py 的离线测试：用一个本地假服务验证它能找出漏鉴权和崩溃。"""
import json
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "explore.py"

API_DOC = """| 方法 | 路径 | 作用 | 需要登录 |
| --- | --- | --- | --- |
| GET | /api/leak | 故意不校验登录 | 是 |
| POST | /api/boom | 空参数会崩 | 是 |
| POST | /api/dup | 每次都造新数据 | 是 |
"""


class Handler(BaseHTTPRequestHandler):
    counter = 0

    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def _send(self, code, payload):
        body = json.dumps(payload).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _authed(self):
        return self.headers.get("Authorization", "").startswith("Bearer good")

    def do_GET(self):
        if self.path == "/api/leak":
            # 故意漏掉登录校验
            self._send(200, [{"id": 1, "title": "别人的数据"}])
        else:
            self._send(404, {"message": "没这接口"})

    def do_POST(self):
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b"{}"
        try:
            body = json.loads(raw or b"{}")
        except json.JSONDecodeError:
            body = {}
        if self.path == "/api/boom":
            if not body:
                self._send(500, {"message": "Internal Server Error"})
            else:
                self._send(201, {"id": 1})
        elif self.path == "/api/dup":
            Handler.counter += 1
            self._send(201, {"id": Handler.counter})
        else:
            self._send(404, {"message": "没这接口"})


class TestExplore(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def test_finds_missing_auth_and_crash(self):
        with tempfile.TemporaryDirectory() as tmp:
            doc = Path(tmp) / "api.md"
            doc.write_text(API_DOC, encoding="utf-8")
            result = subprocess.run(
                [sys.executable, str(SCRIPT), "--base", f"http://127.0.0.1:{self.port}",
                 "--api-doc", str(doc), "--json"],
                capture_output=True, text=True, encoding="utf-8")
            payload = json.loads(result.stdout)
            titles = [f["title"] for f in payload["findings"]]

            self.assertIn("没登录就能访问这个接口", titles, titles)
            self.assertIn("空参数导致服务端报错", titles, titles)
            self.assertIn("同一个请求发两次会造出两条数据", titles, titles)
            self.assertGreaterEqual(payload["p0"], 1)
            self.assertGreater(payload["probes"], 5)

    def test_missing_api_doc_returns_error_code(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = subprocess.run(
                [sys.executable, str(SCRIPT), "--base", "http://127.0.0.1:1",
                 "--api-doc", str(Path(tmp) / "nope.md")],
                capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(result.returncode, 2)
            self.assertIn("接口清单", result.stdout)


if __name__ == "__main__":
    unittest.main()
