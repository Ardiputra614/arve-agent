"""Notifikasi HP (Firebase): isi file, penyimpanan kunci, perangkat, pengiriman, dan API pemasangan.
Google tidak pernah dihubungi: `_http` diganti, dan panel sungguhan diberi proxy mati."""
import base64
import json
import os
import pathlib
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from test_panel_auth import PW, Panel  # noqa: E402
from test_arve import A  # noqa: E402
from arve import db as DB  # noqa: E402
from arve import push as P  # noqa: E402

PROJECT = "arve-uji-123"
DEVICE = "d" * 30 + ":APA91b-uji_token"


def make_key(folder):
    key = folder / "uji.pem"
    subprocess.run(["openssl", "genpkey", "-algorithm", "RSA", "-pkeyopt", "rsa_keygen_bits:2048", "-out", str(key)],
                   check=True, capture_output=True)
    return key.read_text()


def service(key, **kw):
    return json.dumps({"type": "service_account", "project_id": PROJECT, "private_key": key,
                       "client_email": f"firebase-adminsdk@{PROJECT}.iam.gserviceaccount.com",
                       "token_uri": "https://jahat.example/token", **kw})


def google_services(package=P.APP_PACKAGE, project=PROJECT):
    return json.dumps({"project_info": {"project_id": project, "project_number": "123456789012"},
                       "client": [{"client_info": {"mobilesdk_app_id": "1:123456789012:android:0a1b2c3d",
                                                   "android_client_info": {"package_name": package}},
                                   "api_key": [{"current_key": "AIza" + "x" * 35}]}]})


class FakeGoogle:
    def __init__(self):
        self.calls, self.reply = [], {}

    def __call__(self, url, data, headers, timeout=15):
        self.calls.append((url, data, headers))
        if url == P.TOKEN_URL:
            return 200, {"access_token": "akses-uji", "expires_in": 3600}
        token = json.loads(data)["message"]["token"]
        return self.reply.get(token, (200, {"name": "ok"}))


@unittest.skipUnless(shutil.which("openssl"), "butuh openssl")
class TestPush(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = pathlib.Path(tempfile.mkdtemp())
        cls.key = make_key(cls.tmp)

    def setUp(self):
        self.home = pathlib.Path(tempfile.mkdtemp())
        self.db = self.home / "arve.db"
        self.google = FakeGoogle()
        p = mock.patch.object(P, "_http", self.google)
        p.start()
        self.addCleanup(p.stop)

    def setup_push(self):
        return P.setup(self.home, self.db, service(self.key), google_services())

    def device(self, token=DEVICE):
        raw, _ = DB.token_create(self.db, "hp")
        tid = DB.token_check(self.db, raw)["id"]
        P.register(self.db, token, tid, "hp")
        return tid

    def test_wrong_files_are_rejected(self):
        for text in ("", "bukan json", "[]", json.dumps({"type": "authorized_user"}),
                     service("bukan kunci"), service(self.key, project_id="../x"),
                     service(self.key, client_email="a@jahat.example")):
            with self.assertRaises(P.PushError):
                P.parse_service_account(text)
        for text in ("{}", google_services(package="com.lain"), google_services(project="project-lain")):
            with self.assertRaises(P.PushError):
                P.parse_app_config(text, PROJECT)
        with self.assertRaises(P.PushError):
            P.setup(self.home, self.db, service("-----BEGIN PRIVATE KEY-----\nrusak\n"),
                                     google_services())
        self.assertIsNone(P.load(self.home))
        self.assertFalse(list((self.home / "push").glob("*")))

    def test_documents_in_any_order(self):
        a, b = service(self.key), google_services()
        for text in (a + "\n" + b, b + "\n\n" + a):
            s, g = P.split_documents(text)
            self.assertEqual((json.loads(s)["type"], "project_info" in json.loads(g)), ("service_account", True))
        for text in (a, a + a, a + "sampah"):
            with self.assertRaises(P.PushError):
                P.split_documents(text)

    def test_key_is_private_and_never_returned(self):
        self.assertEqual(self.setup_push(), (PROJECT, ""))
        d = self.home / "push"
        self.assertEqual(stat.S_IMODE(d.stat().st_mode), 0o700)
        for f in d.iterdir():
            self.assertEqual(stat.S_IMODE(f.stat().st_mode), 0o600, f.name)
        self.assertEqual(sorted(f.name for f in d.iterdir()), ["config.json", "key.pem"])
        st = json.dumps(P.status(self.home, self.db))
        self.assertNotIn("PRIVATE", st)
        self.assertNotIn("gserviceaccount", st)
        self.assertEqual(self.google.calls[0][0], "https://oauth2.googleapis.com/token")     # bukan token_uri dari file
        with self.assertRaises(PermissionError):
            A.check_path(str(A.HOME / "push" / "key.pem"))

    def test_signature_is_valid_rs256(self):
        self.setup_push()
        jwt = dict(x.split("=", 1) for x in self.google.calls[0][1].decode().split("&"))["assertion"]
        head, claim, sig = jwt.split(".")
        pad = lambda s: base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))
        self.assertEqual(json.loads(pad(claim))["scope"], P.SCOPE)
        pub = self.tmp / "pub.pem"
        subprocess.run(["openssl", "pkey", "-in", str(self.tmp / "uji.pem"), "-pubout", "-out", str(pub)], check=True)
        (self.tmp / "sig").write_bytes(pad(sig))
        r = subprocess.run(["openssl", "dgst", "-sha256", "-verify", str(pub), "-signature", str(self.tmp / "sig")],
                           input=f"{head}.{claim}".encode(), capture_output=True)
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_send_and_cleanup_of_devices(self):
        self.setup_push()
        mine = self.device()
        other = "e" * 40
        self.device(other)
        self.google.reply[other] = (404, {"error": {"status": "NOT_FOUND",
                                                    "details": [{"errorCode": "UNREGISTERED"}]}})
        r = P.send(self.home, self.db, "ARVE Agent", "Halo", {"kind": "test", "id": 3})
        self.assertEqual((r["sent"], r["failed"]), (1, 1))
        url, data, headers = self.google.calls[-2]
        msg = json.loads(data)["message"]
        self.assertEqual(url, f"https://fcm.googleapis.com/v1/projects/{PROJECT}/messages:send")
        self.assertEqual(headers["Authorization"], "Bearer akses-uji")
        self.assertEqual((msg["notification"]["body"], msg["data"], msg["android"]["notification"]["channel_id"]),
                         ("Halo", {"kind": "test", "id": "3"}, "arve"))
        self.assertEqual(P.devices(self.db), [DEVICE])                      # yang sudah tidak terdaftar dibuang
        DB.token_revoke(self.db, token_id=mine)                             # logout/cabut → tidak dapat notifikasi
        self.assertEqual(P.devices(self.db), [])

    def test_refresh_keeps_the_device_and_bad_tokens_are_refused(self):
        old = self.device()
        raw, _ = DB.token_create(self.db, "hp")
        new = DB.token_check(self.db, raw)["id"]
        P.rebind(self.db, old, new)
        DB.token_revoke(self.db, token_id=old)
        self.assertEqual(P.devices(self.db), [DEVICE])
        for bad in ("", "pendek", "x" * 30 + " spasi", None):
            with self.assertRaises(P.PushError):
                P.register(self.db, bad, new)
        for i in range(P.MAX_DEVICES + 3):
            self.device(f"perangkat-nomor-{i:02d}-" + "z" * 20)
        self.assertEqual(len(P.devices(self.db)), P.MAX_DEVICES)

    def test_notify_is_silent_without_setup_and_generic_with_it(self):
        self.assertIsNone(P.notify(self.home, self.db, "ARVE Agent", "Halo"))
        self.assertEqual(self.google.calls, [])
        self.setup_push()
        self.device()
        with mock.patch.object(A, "HOME", self.home), mock.patch.object(A, "db_path", lambda: self.db), \
                mock.patch.object(A, "NOTICES", []):
            aid = A.approval_create("ceo", "run_shell", json.dumps({"command": "rm rahasia-toko"}), "alasan rahasia")
            for _ in range(100):
                if len(self.google.calls) >= 2 and "messages:send" in self.google.calls[-1][0]:
                    break
                time.sleep(0.05)
        body = self.google.calls[-1][1].decode()
        self.assertIn(f"(#{aid})", body)
        for secret in ("rahasia", "run_shell", "ceo"):
            self.assertNotIn(secret, body)

    def test_remove(self):
        self.setup_push()
        self.device()
        self.assertTrue(P.remove(self.home, self.db))
        self.assertIsNone(P.load(self.home))
        self.assertEqual(P.devices(self.db), [])


@unittest.skipUnless(shutil.which("openssl"), "butuh openssl")
class TestPushApi(unittest.TestCase):
    """Panel sungguhan. HTTPS diarahkan ke proxy mati, jadi kunci disimpan dengan peringatan 'belum teruji'."""
    @classmethod
    def setUpClass(cls):
        cls.tmp = pathlib.Path(tempfile.mkdtemp())
        cls.key = make_key(cls.tmp)
        dead = {"HTTPS_PROXY": "http://127.0.0.1:9", "https_proxy": "http://127.0.0.1:9", "NO_PROXY": "127.0.0.1",
                "no_proxy": "127.0.0.1"}
        with mock.patch.dict(os.environ, dead):
            cls.p = Panel()

    @classmethod
    def tearDownClass(cls):
        cls.p.stop()

    def files(self):
        return {"service_account": service(self.key), "google_services": google_services()}

    def test_setup_needs_password_again_and_never_returns_the_key(self):
        auth = self.p.token()
        code, st = self.p.req("GET", "/api/v1/push/config", headers=auth)
        self.assertEqual((code, st["enabled"], st["app"]), (200, False, None))
        self.assertEqual(self.p.req("POST", "/api/v1/push/devices", {"token": DEVICE}, auth)[0], 409)
        self.assertEqual(self.p.req("POST", "/api/v1/push/setup", self.files())[0], 401)     # tanpa login
        for extra in ({}, {"password": "salah"}):                  # login saja tidak cukup; 403, bukan 401
            self.assertEqual(self.p.req("POST", "/api/v1/push/setup", {**self.files(), **extra}, auth)[0], 403)
        self.assertIsNone(P.load(self.p.home / ".arve"))
        code, r = self.p.req("POST", "/api/v1/push/setup", {**self.files(), "password": PW},
                             {**auth, "X-Forwarded-Proto": "http"})
        self.assertEqual(code, 403)
        code, r = self.p.req("POST", "/api/v1/push/setup", {**self.files(), "password": PW}, auth)
        self.assertEqual((code, r["enabled"], r["project_id"]), (200, True, PROJECT), r)
        self.assertIn("belum bisa diuji", r["warning"])
        self.assertEqual(self.p.req("POST", "/api/v1/push/devices", {"token": DEVICE, "name": "HP"}, auth)[0], 200)
        code, st = self.p.req("GET", "/api/v1/push/config", headers=auth)
        self.assertEqual((st["devices"], st["app"]["sender_id"]), (1, "123456789012"))
        self.assertNotIn("PRIVATE", json.dumps([r, st]))
        audit = json.dumps(self.p.req("GET", "/api/v1/audit?limit=50", headers=auth)[1])
        self.assertIn("push.setup", audit)
        self.assertNotIn("PRIVATE", audit)
        new = self.p.req("POST", "/api/v1/auth/refresh", {}, auth)[1]["token"]
        auth = {"Authorization": "Bearer " + new}
        self.assertEqual(self.p.req("GET", "/api/v1/push/config", headers=auth)[1]["devices"], 1)
        self.assertEqual(self.p.req("POST", "/api/v1/push/test", {}, auth)[0], 409)          # Google tidak terjangkau
        self.assertEqual(self.p.req("DELETE", "/api/v1/push/setup", {}, auth)[0], 403)
        code, r = self.p.req("DELETE", "/api/v1/push/setup", {"password": PW}, auth)
        self.assertEqual((code, r["enabled"]), (200, False))

    def test_command_line(self):
        home = pathlib.Path(tempfile.mkdtemp())
        a, b = home / "kunci.json", home / "google-services.json"
        a.write_text(service(self.key))
        b.write_text(google_services())
        env = {**{k: v for k, v in os.environ.items() if not k.startswith("ARVE_")}, "HOME": str(home),
               "HTTPS_PROXY": "http://127.0.0.1:9", "https_proxy": "http://127.0.0.1:9"}

        def run(*args, **kw):
            return subprocess.run([sys.executable, A.__file__, "--push", *args], env=env, capture_output=True,
                                  text=True, timeout=60, **kw)

        r = run("setup", str(a), str(b))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("aktif", run("status").stdout)
        self.assertEqual(run("off").returncode, 0)
        r = run("setup", "-", input=b.read_text() + "\n" + a.read_text())       # cara `arve push setup` sebagai root
        self.assertEqual(r.returncode, 0, r.stderr)
        r = run("test")
        self.assertNotEqual(r.returncode, 0)
        self.assertNotIn("PRIVATE", r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
