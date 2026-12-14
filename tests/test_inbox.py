"""Penerima laporan dari projek (arve/inbox.py): token per projek, tanda tangan, batas, validasi, API."""
import json
import os
import pathlib
import subprocess
import sys
import time
import unittest
import urllib.error
import urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from test_arve import A, TMP, free_port, workdir  # noqa: E402
from arve import inbox as INBOX  # noqa: E402

TODAY = time.strftime("%Y-%m-%d")


def payload(**kw):
    p = {"kind": "daily_summary", "period": {"start": TODAY, "end": TODAY}, "currency": "IDR",
         "data": {"transactions": 12, "net": 1250000, "top_products": [{"name": "Kopi", "qty": 30}]}}
    p.update(kw)
    return json.dumps(p).encode()


class TestInboxModule(unittest.TestCase):
    def setUp(self):
        self.db = TMP / f"inbox-{time.time_ns()}.db"

    def test_token_lifecycle(self):
        src, raw = INBOX.source_create(self.db, "arvepos", "ARVEPoS")
        self.assertTrue(raw.startswith("arvr_"))
        self.assertNotIn("token_hash", src)
        self.assertEqual(INBOX.check_token(self.db, raw)["name"], "arvepos")
        self.assertIsNone(INBOX.check_token(self.db, "arve_" + raw[5:]))         # token API tidak berlaku
        with self.assertRaises(ValueError):
            INBOX.source_create(self.db, "arvepos")
        with self.assertRaises(ValueError):
            INBOX.source_create(self.db, "Bad Name!")
        _, raw2 = INBOX.source_rotate(self.db, "arvepos")
        self.assertIsNone(INBOX.check_token(self.db, raw))                     # token lama mati
        self.assertIsNotNone(INBOX.check_token(self.db, raw2))
        INBOX.source_revoke(self.db, "arvepos")
        self.assertIsNone(INBOX.check_token(self.db, raw2))
        self.assertFalse(INBOX.any_active(self.db))
        _, raw3 = INBOX.source_create(self.db, "arvepos")                       # diaktifkan lagi
        self.assertIsNotNone(INBOX.check_token(self.db, raw3))
        self.assertTrue(INBOX.source_delete(self.db, "arvepos"))
        self.assertEqual(INBOX.sources(self.db), [])

    def test_ingest_store_replace_and_query(self):
        _, raw = INBOX.source_create(self.db, "lirasa")
        r1 = INBOX.ingest(self.db, raw, payload())
        r2 = INBOX.ingest(self.db, raw, payload(data={"transactions": 13}))
        self.assertEqual(r1["id"], r2["id"])
        self.assertTrue(r2["replaced"])
        self.assertNotIn("data", r2)                                           # pengirim tidak menerima data
        items = INBOX.query(self.db, "lirasa", with_data=True)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["report"]["data"], {"transactions": 13})
        INBOX.ingest(self.db, raw, payload(kind="monthly", period={"start": "2026-11-01", "end": "2026-11-30"}))
        self.assertEqual(len(INBOX.query(self.db, "lirasa", kind="monthly")), 1)
        self.assertEqual(len(INBOX.query(self.db, "lirasa", start="2026-12-01")), 1)
        self.assertEqual(INBOX.sources(self.db)[0]["received"], 3)

    def test_validation(self):
        bad = [(b"bukan json", 400), (b"[1]", 400), (payload(kind="Bad Kind"), 422),
               (payload(period={"start": "2026-13-01"}), 422), (payload(data=[1]), 422),
               (payload(period={"start": "2026-12-10", "end": "2026-12-01"}), 422),
               (payload(period={"start": "2099-01-01"}), 422),
               (payload(data={"rows": [{"customer_name": "Budi", "net": 1}]}), 422),
               (payload(data={"Phone": "0812"}), 422)]
        for body, code in bad:
            with self.subTest(body=body[:60]):
                with self.assertRaises(INBOX.IngestError) as e:
                    INBOX.parse(body)
                self.assertEqual(e.exception.code, code)
        with self.assertRaises(INBOX.IngestError) as e:
            INBOX.parse(b"{" + b" " * (INBOX.max_bytes() + 1) + b"}")
        self.assertEqual(e.exception.code, 413)
        kind, d0, d1, keep = INBOX.parse(payload(date=TODAY, period=None, extra="dibuang"))
        self.assertEqual((kind, d0, d1), ("daily_summary", TODAY, TODAY))
        self.assertNotIn("extra", keep)

    def test_signature(self):
        tok, body, ts = "arvr_x", b'{"a":1}', int(time.time())
        sig = INBOX.signature(tok, ts, body)
        self.assertTrue(INBOX.check_signature(tok, body, str(ts), sig))
        self.assertFalse(INBOX.check_signature(tok, body, "", ""))             # opsional
        for t, s in ((str(ts), sig.replace("a", "b", 1) if "a" in sig else sig[:-1] + "0"),
                     (str(ts - 900), INBOX.signature(tok, ts - 900, body)), ("x", sig)):
            with self.assertRaises(INBOX.IngestError):
                INBOX.check_signature(tok, body, t, s)
        os.environ["ARVE_REPORT_REQUIRE_SIGNATURE"] = "1"
        try:
            with self.assertRaises(INBOX.IngestError):
                INBOX.check_signature(tok, body, "", "")
        finally:
            del os.environ["ARVE_REPORT_REQUIRE_SIGNATURE"]

    def test_rate_limit(self):
        os.environ["ARVE_REPORT_RATE"] = "3"
        try:
            sid = time.time_ns()
            for _ in range(3):
                INBOX.take_slot(sid)
            with self.assertRaises(INBOX.IngestError) as e:
                INBOX.take_slot(sid)
            self.assertEqual(e.exception.code, 429)
            self.assertGreater(e.exception.retry_after, 0)
            INBOX.take_slot(sid, now=time.time() + 3700)                       # jendela satu jam lewat
        finally:
            del os.environ["ARVE_REPORT_RATE"]

    def test_schema_version_unchanged(self):
        INBOX.source_create(self.db, "x1")
        self.assertEqual(A.DB.version(self.db), len(A.DB.MIGRATIONS))          # rollback tetap aman

    def test_ingest_url(self):
        self.assertEqual(INBOX.ingest_url({"ARVE_PANEL_HOSTNAMES": "localhost, agent.contoh.com"}),
                         "https://agent.contoh.com/api/v1/reports/ingest")
        self.assertEqual(INBOX.ingest_url({"ARVE_PANEL_PORT": "9000"}), "http://127.0.0.1:9000/api/v1/reports/ingest")


class TestInboxApi(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.home = TMP / "home-inbox"
        (cls.home / ".arve").mkdir(parents=True)
        cls.port = free_port()
        (cls.home / ".arve" / ".env").write_text(
            f"ARVE_PANEL_PASSWORD=rahasia123\nARVE_PANEL_PORT={cls.port}\nARVE_UPDATE_CHECK=0\nARVE_REPORT_RATE=5\n")
        env = {**os.environ, "HOME": str(cls.home)}
        cls.proc = subprocess.Popen([sys.executable, str(pathlib.Path(A.__file__)), "--panel", "-p", "ollama",
                                     "--base-url", "http://127.0.0.1:9/v1"], cwd=workdir("inbox"), env=env,
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        cls.base = f"http://127.0.0.1:{cls.port}"
        for _ in range(100):
            try:
                urllib.request.urlopen(cls.base + "/api/v1/health", timeout=1).close()
                break
            except OSError:
                time.sleep(0.1)
        code, body = cls.req("POST", "/api/v1/auth/login", {"password": "rahasia123"})
        assert code == 200, body
        cls.tok = body["token"]

    @classmethod
    def tearDownClass(cls):
        cls.proc.kill()
        cls.proc.wait()

    @classmethod
    def req(cls, method, path, body=None, tok=None, headers=None, raw=None):
        h = {"Content-Type": "application/json", **(headers or {})}
        if tok:
            h["Authorization"] = "Bearer " + tok
        data = raw if raw is not None else (None if body is None else json.dumps(body).encode())
        r = urllib.request.Request(cls.base + path, data, h, method=method)
        try:
            with urllib.request.urlopen(r, timeout=15) as x:
                return x.status, json.loads(x.read() or b"{}")
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read() or b"{}")

    def test_full_flow(self):
        code, b = self.req("POST", "/api/v1/report-sources", {"name": "arvepos", "title": "ARVEPoS"}, self.tok)
        self.assertEqual(code, 201, b)
        rt = b["token"]
        self.assertTrue(b["ingest_url"].endswith("/api/v1/reports/ingest"))
        # tanpa token / token API / token salah ditolak
        self.assertEqual(self.req("POST", "/api/v1/reports/ingest", raw=payload())[0], 401)
        self.assertEqual(self.req("POST", "/api/v1/reports/ingest", raw=payload(), tok=self.tok)[0], 401)
        self.assertEqual(self.req("GET", "/api/v1/reports/ingest", tok=rt)[0], 405)
        # token laporan tidak membuka API lain
        for p in ("/api/v1/me", "/api/v1/report-inbox", "/api/v1/report-sources", "/api/v1/tasks"):
            self.assertEqual(self.req("GET", p, tok=rt)[0], 401, p)
        code, b = self.req("POST", "/api/v1/reports/ingest", raw=payload(), tok=rt)
        self.assertEqual(code, 202, b)
        self.assertEqual(set(b), {"ok", "id", "replaced", "signed"})
        ts = int(time.time())
        body = payload(kind="weekly", period={"start": "2026-12-01", "end": "2026-12-07"})
        code, b = self.req("POST", "/api/v1/reports/ingest", raw=body, tok=rt, headers={
            "X-Arve-Timestamp": str(ts), "X-Arve-Signature": INBOX.signature(rt, ts, body)})
        self.assertEqual((code, b.get("signed")), (202, True))
        code, b = self.req("POST", "/api/v1/reports/ingest", raw=body, tok=rt, headers={
            "X-Arve-Timestamp": str(ts), "X-Arve-Signature": "sha256=00"})
        self.assertEqual(code, 401)
        self.assertEqual(self.req("POST", "/api/v1/reports/ingest", raw=payload(data={"email": "a@b.c"}), tok=rt)[0], 422)
        big = b'{"kind":"x","date":"' + TODAY.encode() + b'","data":{"p":"' + b"a" * 300_000 + b'"}}'
        self.assertEqual(self.req("POST", "/api/v1/reports/ingest", raw=big, tok=rt)[0], 413)
        # batas per jam (5): 4 kiriman sudah dihitung
        codes = [self.req("POST", "/api/v1/reports/ingest", raw=payload(), tok=rt)[0] for _ in range(3)]
        self.assertEqual(codes[-1], 429)
        # pemilik membaca
        code, b = self.req("GET", "/api/v1/report-inbox?source=arvepos", tok=self.tok)
        self.assertEqual(code, 200)
        self.assertEqual({x["kind"] for x in b["items"]}, {"daily_summary", "weekly"})
        rid = b["items"][0]["id"]
        code, b = self.req("GET", f"/api/v1/report-inbox/{rid}", tok=self.tok)
        self.assertEqual(code, 200)
        self.assertIn("data", b["report"])
        code, b = self.req("GET", "/api/v1/report-sources", tok=self.tok)
        self.assertNotIn("token_hash", json.dumps(b))
        # ganti token, lalu cabut
        code, b = self.req("POST", "/api/v1/report-sources/arvepos/rotate", {}, self.tok)
        self.assertEqual(code, 200)
        self.assertEqual(self.req("POST", "/api/v1/reports/ingest", raw=payload(), tok=rt)[0], 401)
        code, _ = self.req("DELETE", "/api/v1/report-sources/arvepos", tok=self.tok)
        self.assertEqual(code, 200)
        self.assertEqual(self.req("POST", "/api/v1/reports/ingest", raw=payload(), tok=b["token"])[0], 401)
        self.assertEqual(len(self.req("GET", "/api/v1/report-inbox", tok=self.tok)[1]["items"]), 2)   # data lama tetap
        self.assertEqual(self.req("DELETE", "/api/v1/report-sources/arvepos?purge=1", tok=self.tok)[0], 200)
        self.assertEqual(self.req("GET", "/api/v1/report-inbox", tok=self.tok)[1]["items"], [])


class TestInboxTool(unittest.TestCase):
    def test_tool_only_when_sources_exist(self):
        db = TMP / f"tool-{time.time_ns()}.db"
        orig = A.db_path
        A.db_path = lambda: db
        try:
            names = lambda: {t["function"]["name"] for t in A.tool_schemas()}
            self.assertNotIn("project_reports", names())
            _, raw = INBOX.source_create(db, "arvepos")
            self.assertIn("project_reports", names())
            INBOX.ingest(db, raw, payload())
            out = A.t_project_reports()
            self.assertIn("arvepos", out)
            out = A.t_project_reports(source="arvepos", kind="daily_summary")
            self.assertIn("1250000", out)
            self.assertTrue(out.startswith("[laporan yang dikirim projek"))
            self.assertIn("GAGAL", A.t_project_reports(source="arvepos", start="kemarin"))
            text = A.reports_command(["add", "lirasa", "Lirasa"])
            self.assertIn("ARVE_AGENT_REPORT_TOKEN=arvr_", text)
            self.assertIn("lirasa", A.reports_command(["list"]))
            self.assertIn("dicabut", A.reports_command(["revoke", "lirasa"]))
        finally:
            A.db_path = orig


if __name__ == "__main__":
    unittest.main()
