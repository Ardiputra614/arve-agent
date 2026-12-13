"""Laporan bisnis baca-saja (arve/business.py) dengan server tiruan."""
import http.server
import json
import pathlib
import sys
import threading
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from test_arve import A, free_port  # noqa: E402
from arve import business as BIZ  # noqa: E402


class Srv:
    def __init__(self):
        self.calls = []
        me = self

        class H(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                me.calls.append((self.path, self.headers.get("Authorization")))
                if self.path.startswith("/api/agent/v1/reports/stock"):
                    self.send_response(404)
                    self.end_headers()
                    return
                if self.path.startswith("/api/agent/v1/reports/outlets"):
                    self.send_response(302)
                    self.send_header("Location", "http://169.254.169.254/")
                    self.end_headers()
                    return
                body = json.dumps({"total": 1250000, "rows": [{"day": "2026-12-01", "amount": 1250000}]}).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        self.port = free_port()
        self.srv = http.server.ThreadingHTTPServer(("127.0.0.1", self.port), H)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.port}/api/agent/v1"


class TestBusiness(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s = Srv()
        cls.env = {"ARVEPOS_REPORT_URL": cls.s.url, "ARVEPOS_REPORT_TOKEN": "tok-baca"}

    @classmethod
    def tearDownClass(cls):
        cls.s.srv.shutdown()
        cls.s.srv.server_close()

    def test_fetch_sends_dates_and_token(self):
        d = BIZ.fetch(self.env, "arvepos", "sales", "2026-12-01", "2026-12-07", outlet="Pusat")
        self.assertEqual(d["total"], 1250000)
        path, auth = self.s.calls[-1]
        self.assertEqual(path, "/api/agent/v1/reports/sales?start=2026-12-01&end=2026-12-07&outlet=Pusat")
        self.assertEqual(auth, "Bearer tok-baca")

    def test_validation(self):
        for args, msg in ((("tokopedia", "sales"), "tidak dikenal"), (("arvepos", "hapus"), "tersedia"),
                          (("arvemart", "sales"), "belum disambungkan"),
                          (("arvepos", "sales", "01-12-2026"), "YYYY-MM-DD"),
                          (("arvepos", "sales", "2026-12-07", "2026-12-01"), "sebelum"),
                          (("arvepos", "sales", "2024-01-01", "2026-01-01"), "maksimal")):
            with self.assertRaises(BIZ.ReportError) as e:
                BIZ.fetch(self.env, *args)
            self.assertIn(msg, str(e.exception), args)

    def test_errors_and_no_redirect(self):
        with self.assertRaises(BIZ.ReportError) as e:
            BIZ.fetch(self.env, "arvepos", "stock")
        self.assertIn("endpoint laporan belum ada", str(e.exception))
        with self.assertRaises(BIZ.ReportError) as e:
            BIZ.fetch(self.env, "arvepos", "outlets")
        self.assertIn("302", str(e.exception))

    def test_http_only_for_localhost(self):
        with self.assertRaises(BIZ.ReportError) as e:
            BIZ.fetch({"ARVEPOS_REPORT_URL": "http://pos.contoh.com/api"}, "arvepos", "sales")
        self.assertIn("https", str(e.exception))
        with self.assertRaises(BIZ.ReportError):
            BIZ.fetch({"ARVEPOS_REPORT_URL": "https://u:p@pos.contoh.com/api"}, "arvepos", "sales")

    def test_agent_tool_hidden_until_configured(self):
        names = lambda: [t["function"]["name"] for t in A.tool_schemas()]
        old = {k: A.os.environ.pop(k, None) for k in ("ARVEPOS_REPORT_URL", "ARVEPOS_REPORT_TOKEN")}
        try:
            self.assertNotIn("business_report", names())
            A.os.environ.update(self.env)
            self.assertIn("business_report", names())
            out = A.t_business_report("arvepos", "revenue")
            self.assertTrue(out.startswith("[data laporan"))
            self.assertIn("1250000", out)
            self.assertIn("GAGAL", A.t_business_report("arvemart", "sales"))
        finally:
            for k, v in old.items():
                A.os.environ.pop(k, None)
                if v is not None:
                    A.os.environ[k] = v


if __name__ == "__main__":
    unittest.main()
