"""arve-router (Rust): daftar penyedianya sama dengan agent, combo lewat router, login Google, dan tombol Tes."""
import json
import os
import pathlib
import re
import subprocess
import sys
import time
import unittest
import urllib.error
import urllib.request
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from test_arve import A, TMP, Mock, chat_reply, free_port, workdir  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
BINARY = ROOT / "router" / "target" / "release" / "arve-router"
MSGS = [{"role": "system", "content": "s"}, {"role": "user", "content": "halo"}]


def header(headers, name):
    """Nama header HTTP tidak peka huruf besar/kecil."""
    return next((v for k, v in headers.items() if k.lower() == name.lower()), None)


class Base(unittest.TestCase):
    def setUp(self):
        for path in (A.COMBO_FILE, A.STATE_FILE, A.GEMINI_FILE, A.HOME / ".env"):
            old = path.read_text() if path.exists() else None
            self.addCleanup(lambda p=path, o=old: p.write_text(o) if o is not None else p.unlink(missing_ok=True))
            path.unlink(missing_ok=True)
        A.HOME.mkdir(parents=True, exist_ok=True)
        A.COMBO._FAILED.clear()
        self.patch(mock.patch.dict(os.environ, {"ARVE_LLM_STREAM": "0"}))

    def patch(self, p):
        p.start()
        self.addCleanup(p.stop)

    def server(self, fn):
        srv = Mock(fn)
        self.addCleanup(srv.close)
        return srv

    def combo(self, members):
        llm = A.LLM("http://127.0.0.1:1/v1", "k", "x", "openrouter")
        self.assertTrue(A.combo_command(llm, f"simpan kerja {members}").startswith("✅"))
        A.combo_command(llm, "kerja")
        return llm


class TestRouterTable(Base):
    def test_router_knows_the_same_providers_as_the_agent(self):
        source = (ROOT / "router" / "src" / "main.rs").read_text()
        table = source.split("const PROVIDERS", 1)[1].split("];", 1)[0]
        rows = {n: (b, e, d) for n, b, e, d in re.findall(r'\("(\w+)", "([^"]*)", "([^"]*)", "([^"]*)"\)', table)}
        mine = {n: (b, e or "", d) for n, (b, e, d) in A.PROVIDERS.items() if n not in ("chatgpt", "combo")}
        self.assertEqual(rows, mine)


class TestThroughRouter(Base):
    def setUp(self):
        super().setUp()
        self.answer = chat_reply({"role": "assistant", "content": "dari router"})
        self.router = self.server(lambda *x: self.answer)
        self.patch(mock.patch.object(A.ROUTER, "alive", lambda: True))
        self.patch(mock.patch.object(A.ROUTER, "URL", self.router.url + "/v1"))
        self.patch(mock.patch.dict(os.environ, {"ARVE_ROUTER_KEY": "kunci-router", "DEEPSEEK_API_KEY": "d",
                                                "GROQ_API_KEY": "g"}))

    def test_request_goes_to_router_and_usage_names_the_model_that_answered(self):
        llm = self.combo("deepseek, groq:llama")
        status, headers, body = self.answer
        self.answer = (status, {**(headers or {}), "X-Arve-Router-Model": "groq:llama",
                                "X-Arve-Router-Note": "dijawab groq:llama, karena deepseek gagal: HTTP 429"}, body)
        with mock.patch.object(A, "add_usage") as used:
            msg, usage = llm.chat(list(MSGS), tools=[])
        self.assertEqual(msg["content"], "dari router")
        self.assertIn("karena deepseek gagal: HTTP 429", usage["combo_note"])
        self.assertEqual(used.call_args[0][3:5], ("groq", "llama"))
        _, _, sent_headers, sent = self.router.calls[0]
        self.assertEqual((sent["model"], header(sent_headers, "Authorization")), ("kerja", "Bearer kunci-router"))

    def test_cache_marks_are_sent_when_a_member_understands_them(self):
        with mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "a"}):
            self.combo("deepseek, anthropic").chat(list(MSGS), tools=[])
        self.assertIn("cache_control", json.dumps(self.router.calls[0][3]))

    def test_all_failed_is_reported_once(self):
        llm = self.combo("deepseek, groq")
        self.answer = (424, {}, {"error": {"message": "Semua model di combo 'kerja' gagal:\n- deepseek: HTTP 402"}})
        with self.assertRaises(RuntimeError) as e:
            llm.chat(list(MSGS), tools=[])
        self.assertTrue(str(e.exception).startswith("Semua model di combo 'kerja' gagal"), str(e.exception))
        self.assertEqual(len(self.router.calls), 1)

    def test_9router_as_custom_provider_is_still_called_directly(self):
        nine = self.server(lambda *x: chat_reply({"role": "assistant", "content": "dari 9router"}))
        msg, _ = A.LLM(nine.url + "/v1", "k9", "kr/model", "custom").chat(list(MSGS), tools=[])
        self.assertEqual((msg["content"], len(nine.calls), self.router.calls), ("dari 9router", 1, []))

    def test_chatgpt_login_never_goes_through_the_router(self):
        llm = self.combo("chatgpt:x, deepseek")
        self.assertIsNone(llm._router_chat(A.combos()["kerja"], list(MSGS), [], True, None, None))
        self.assertEqual(self.router.calls, [])


class TestGoogleLogin(Base):
    def setUp(self):
        super().setUp()
        A.GEMINI_FILE.write_text(json.dumps({"refresh_token": "r", "access_token": "tok", "project_id": "proj",
                                             "expires_at": time.time() + 3000}))
        os.environ.pop("GEMINI_API_KEY", None)

    def test_gemini_without_api_key_uses_the_google_login(self):
        srv = self.server(lambda *x: chat_reply({"role": "assistant", "content": "halo"}))
        self.patch(mock.patch.dict(A.PROVIDERS, {"gemini": (srv.url + "/v1", "GEMINI_API_KEY", "gemini-x")}))
        A.member_llm("gemini").chat(list(MSGS), tools=[])
        headers = srv.calls[0][2]
        self.assertEqual((header(headers, "Authorization"), header(headers, "x-goog-user-project")), ("Bearer tok", "proj"))

    def test_only_a_desktop_client_is_accepted(self):
        with self.assertRaises(ValueError):
            A.GEMINI.client_from('{"web": {}}')
        url = A.GEMINI.start({"client_id": "id"})["url"]
        self.assertTrue(url.startswith("https://accounts.google.com/"))
        self.assertIn("access_type=offline", url)


class TestPanel(Base):
    def api(self, path, body=None, q=None):
        llm = A.LLM("http://127.0.0.1:1/v1", "k", "x", "openrouter")
        return A.panel_api(llm, "GET" if body is None else "POST", path, q or {}, body or {})

    def test_combo_save_test_and_delete_from_dashboard(self):
        srv = self.server(lambda *x: chat_reply({"role": "assistant", "content": "OK"}))
        self.patch(mock.patch.dict(os.environ, {"ARVE_BASE_URL": srv.url + "/v1"}))
        code, out = self.api("/api/router/combo", {"action": "save", "name": "murah", "members": ["custom:m", "groq"]})
        self.assertEqual(code, 200, out)
        self.assertEqual(self.api("/api/router")[1]["combos"], {"murah": ["custom:m", "groq"]})
        self.assertTrue(self.api("/api/router/test", {"model": "custom:m"})[1]["ok"])
        self.assertFalse(self.api("/api/router/test", {"model": "groq"})[1]["ok"])
        out = A.combo_command(A.LLM("", "", "x", "openrouter"), "tes murah")
        self.assertIn("✅ custom:m", out)
        self.assertIn("❌ groq", out)
        self.assertEqual(self.api("/api/router/combo", {"action": "delete", "name": "murah"})[0], 200)
        bad = {"action": "save", "name": "murah", "members": ["custom:m, groq"]}
        self.assertEqual(self.api("/api/router/combo", bad)[0], 400)

    def test_the_app_reaches_the_same_router_routes(self):
        llm = A.LLM("http://127.0.0.1:1/v1", "k", "x", "openrouter")
        code, out = A.api_v1(llm, "POST", "/api/v1/router/combo", {}, {"action": "save", "name": "hp", "members": ["groq"]})
        self.assertEqual(code, 200, out)
        code, out = A.api_v1(llm, "GET", "/api/v1/router", {}, {})
        self.assertEqual((code, out["combos"]), (200, {"hp": ["groq"]}))

    def test_only_provider_keys_can_be_written_and_they_are_masked(self):
        self.patch(mock.patch.dict(os.environ, {}))
        self.assertEqual(self.api("/api/router/key", {"key": "ARVE_BASE_URL", "value": "http://x"})[0], 400)
        self.assertEqual(self.api("/api/router/key", {"key": "ARVE_ROUTER_KEY", "value": "x"})[0], 400)
        self.assertEqual(self.api("/api/router/key", {"key": "GROQ_API_KEY_2", "value": "rahasia-kedua-123"})[0], 200)
        self.assertEqual(os.environ["GROQ_API_KEY_2"], "rahasia-kedua-123")
        row = next(r for r in A.env_read() if r["key"] == "GROQ_API_KEY_2")
        self.assertNotIn("rahasia", row["value"])


class TestApiKeys(unittest.TestCase):
    def test_key_is_shown_once_stored_hashed_limited_and_revocable(self):
        path = TMP / "apikeys-tes.json"
        path.unlink(missing_ok=True)
        key = A.EXT.add(path, "cursor", daily_tokens=100, daily_requests=2)
        self.assertNotIn(key, path.read_text())
        self.assertEqual(A.EXT.find(path, key), "cursor")
        self.assertIsNone(A.EXT.find(path, key + "x"))
        self.assertIsNone(A.EXT.take(path, "cursor"))
        A.EXT.spend(path, "cursor", 100)
        self.assertIn("token", A.EXT.take(path, "cursor"))
        self.assertTrue(A.EXT.revoke(path, "cursor"))
        self.assertIsNone(A.EXT.find(path, key))

    def test_usage_is_read_from_json_and_stream(self):
        self.assertEqual(A.EXT.usage_of(b'{"usage":{"prompt_tokens":3,"completion_tokens":4}}'), (3, 4))
        sse = b'data: {"choices":[]}\n\ndata: {"usage":{"prompt_tokens":5,"completion_tokens":6}}\n\ndata: [DONE]\n\n'
        self.assertEqual(A.EXT.usage_of(sse), (5, 6))


@unittest.skipUnless(BINARY.exists(), "binary router belum dibuild (cargo build --release di router/)")
class TestExternalApi(unittest.TestCase):
    """Panel sungguhan + router sungguhan + penyedia tiruan."""

    @classmethod
    def setUpClass(cls):
        cls.provider = Mock(lambda *x: chat_reply({"role": "assistant", "content": "halo dari luar"}))
        cls.home = TMP / "home-external"
        data = cls.home / ".arve"
        data.mkdir(parents=True)
        cls.port = free_port()
        (data / ".env").write_text(
            f"ARVE_PANEL_PASSWORD=rahasia123\nARVE_PANEL_PORT={cls.port}\nARVE_UPDATE_CHECK=0\n"
            f"ARVE_EXTERNAL_API=1\nARVE_BASE_URL={cls.provider.url}/v1\nARVE_ROUTER_PORT={free_port()}\n"
            f"ARVE_ROUTER_BIN={BINARY}\n")
        (data / "combos.json").write_text('{"kerja": ["custom:m"]}')
        cls.key = A.EXT.add(data / "apikeys.json", "cursor")
        cls.proc = subprocess.Popen([sys.executable, str(pathlib.Path(A.__file__)), "--panel", "-p", "ollama",
                                     "--base-url", "http://127.0.0.1:9/v1"], cwd=workdir("external"),
                                    env={**os.environ, "HOME": str(cls.home)},
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        cls.base = f"http://127.0.0.1:{cls.port}"
        for _ in range(100):
            try:
                urllib.request.urlopen(cls.base + "/api/v1/health", timeout=1).close()
                break
            except OSError:
                time.sleep(0.1)

    @classmethod
    def tearDownClass(cls):
        cls.proc.terminate()
        cls.proc.wait(timeout=10)
        # SIGTERM tidak menjalankan atexit; di server, systemd mematikan seluruh grup proses
        subprocess.run(["pkill", "-f", str(BINARY)], check=False)
        cls.provider.close()

    def call(self, path, body=None, key=None, https=True):
        headers = {"Authorization": "Bearer " + (self.key if key is None else key), "Content-Type": "application/json"}
        if https:
            headers["X-Forwarded-Proto"] = "https"       # seperti yang dikirim reverse proxy
        data = json.dumps(body).encode() if body is not None else None
        try:
            with urllib.request.urlopen(urllib.request.Request(self.base + path, data=data, headers=headers),
                                        timeout=20) as r:
                return r.status, r.read().decode()
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode()

    def test_https_key_and_combo_only(self):
        ask = {"model": "kerja", "messages": [{"role": "user", "content": "hai"}]}
        self.assertEqual(self.call("/v1/chat/completions", ask, https=False)[0], 403)
        self.assertEqual(self.call("/v1/chat/completions", ask, key="arve_salah")[0], 401)
        self.assertEqual(self.call("/v1/chat/completions", {**ask, "model": "custom:m"})[0], 404)
        self.assertEqual(self.provider.calls, [])
        self.assertEqual([m["id"] for m in json.loads(self.call("/v1/models")[1])["data"]], ["kerja"])
        for stream in (False, True):
            code, out = self.call("/v1/chat/completions", {**ask, "stream": stream})
            self.assertEqual(code, 200, out)
            self.assertIn("halo dari luar", out)
        used = A.EXT.keys(self.home / ".arve" / "apikeys.json")[0]
        self.assertEqual((used["requests_today"], used["tokens_today"]), (2, 30))


@unittest.skipUnless(BINARY.exists(), "binary router belum dibuild (cargo build --release di router/)")
class TestRealRouter(Base):
    def test_agent_starts_router_and_falls_back_on_limit(self):
        limited = self.server(lambda *x: (429, {}, {"error": {"message": "limit"}}))
        good = self.server(lambda *x: chat_reply({"role": "assistant", "content": "dari cadangan"}))
        self.patch(mock.patch.dict(os.environ, {
            "ARVE_ROUTER_BIN": str(BINARY), "ARVE_ROUTER_PORT": str(free_port()), "ARVE_ROUTER_KEY": "",
            "ARVE_BASE_URL": limited.url + "/v1", "ARVE_LLM_STREAM": "1"}))
        # key pertama kena limit: router pindah ke key kedua
        os.environ.update(ARVE_API_KEY="satu", ARVE_API_KEY_2="dua")
        limited.handler = lambda m, p, h, b: (429, {}, {"error": {"message": "limit"}}) \
            if header(h, "Authorization") == "Bearer satu" else good.handler(m, p, h, b)
        llm = self.combo("custom:m")
        A.start_router()
        self.addCleanup(A.ROUTER.stop)
        self.assertTrue(A.ROUTER.alive())
        msg, _ = llm.chat(list(MSGS), tools=[])
        self.assertEqual(msg["content"], "dari cadangan")
        self.assertEqual([header(c[2], "Authorization") for c in limited.calls], ["Bearer satu", "Bearer dua"])
        self.assertIn("ARVE_ROUTER_KEY=", (A.HOME / ".env").read_text())

    def test_fetch_url_reads_through_the_rust_reader(self):
        long = "<title>Panjang - Situs</title><nav><a href=/menu>Menu situs</a></nav><main><h1>Panjang</h1>" + \
               "<p>Kalimat isi yang cukup panjang untuk dibagi. <a href='/lanjut'>Lanjut</a></p>" * 400 + "</main>"
        pages = {"/panjang": long, "/js": "<title>Toko</title><div id=root></div><script src=/a.js></script>"}

        def web(method, path, headers, body):
            if path == "/pindah":
                return 302, {"Location": "/panjang"}, ""
            if path == "/zip":
                import gzip
                return 200, {"Content-Type": "text/html", "Content-Encoding": "gzip"}, gzip.compress(b"<p>isi terkompresi</p>")
            if path in pages:
                return 200, {"Content-Type": "text/html"}, pages[path]
            return (403 if path == "/tolak" else 404), {}, ""
        site = self.server(web)
        self.patch(mock.patch.dict(os.environ, {
            "ARVE_ROUTER_BIN": str(BINARY), "ARVE_ROUTER_PORT": str(free_port()), "ARVE_ROUTER_KEY": "",
            "ARVE_ALLOW_PRIVATE_FETCH": "1", "ARVE_FETCH_HOSTS": "*"}))
        self.patch(mock.patch.object(A, "_fetch_direct", side_effect=AssertionError("harus lewat pembaca Rust")))
        A.start_router()
        self.addCleanup(A.ROUTER.stop)
        read = lambda path, **args: A.run_tool("fetch_url", json.dumps({"url": site.url + path, **args}))  # noqa: E731
        first = read("/pindah")
        self.assertTrue(first.startswith("# Panjang - Situs"), first[:200])
        self.assertIn(f"dialihkan ke {site.url}/panjang", first)
        self.assertIn(f"[Lanjut]({site.url}/lanjut)", first)
        self.assertNotIn("Menu situs", first)
        self.assertIn("lanjutannya: part=2", first)
        self.assertLess(len(first), 9000)
        hits = len(site.calls)
        self.assertIn("Kalimat isi", read("/pindah", part=2))
        self.assertEqual(len(site.calls), hits)          # bagian 2 tidak mengambil halamannya lagi
        self.assertIn("Menu situs", read("/panjang", mode="full"))
        self.assertIn("isi terkompresi", read("/zip"))
        self.assertIn("BELUM TERBACA", read("/js"))
        self.assertIn("GAGAL: HTTP 403", read("/tolak"))
        self.assertIn("GAGAL: HTTP 404", read("/hilang"))

    def test_reader_refuses_internal_addresses_and_wrong_keys(self):
        self.patch(mock.patch.dict(os.environ, {
            "ARVE_ROUTER_BIN": str(BINARY), "ARVE_ROUTER_PORT": str(free_port()), "ARVE_ROUTER_KEY": ""}))
        os.environ.pop("ARVE_ALLOW_PRIVATE_FETCH", None)
        A.start_router()
        self.addCleanup(A.ROUTER.stop)
        with self.assertRaisesRegex(A.ROUTER.ReadError, "alamat internal diblokir"):
            A.ROUTER.read("http://localhost:1/")
        with mock.patch.dict(os.environ, {"ARVE_ROUTER_KEY": "salah" * 5}):
            self.assertIsNone(A.ROUTER.read("http://localhost:1/"))     # bukan router kita: cara bawaan

if __name__ == "__main__":
    unittest.main()
