"""
Test suite ARVE AGENT — hanya standard library (unittest), tanpa internet.
Semua layanan luar (AI, Telegram, MCP, web) diganti server tiruan lokal.

Jalankan:  python3 -m unittest discover -s tests -v
"""
import http.cookiejar
import re
import http.server
import json
import urllib.parse
import os
import stat
os.environ.setdefault("ARVE_UPDATE_CHECK", "0")     # tes tidak memeriksa GitHub (kecuali tes khusus)
import pathlib
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import types
import unittest
from unittest import mock
import urllib.error
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "arve_agent.py"
TMP = pathlib.Path(tempfile.mkdtemp(prefix="arve-test-"))
os.environ["HOME"] = str(TMP / "home")
os.environ.setdefault("TZ", "Asia/Jakarta")
for k in list(os.environ):                     # jangan bocorkan key asli ke test
    if k.endswith("_API_KEY") or k.startswith(("TELEGRAM_", "ARVE_", "LITE_")):
        del os.environ[k]
(TMP / "home").mkdir(parents=True)
sys.path.insert(0, str(ROOT))
sys.argv = ["arve_agent.py"]
import arve_agent as A  # noqa: E402


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


class Mock:
    """Server HTTP tiruan. handler(method, path, headers, body) -> (status, headers, bytes|dict|str)."""
    def __init__(self, handler):
        self.handler, self.calls = handler, []
        mock = self

        class H(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _do(self, method):
                n = int(self.headers.get("Content-Length") or 0)
                raw = self.rfile.read(n) if n else b""
                try:
                    body = json.loads(raw) if raw else {}
                except ValueError:
                    body = raw.decode(errors="replace")
                mock.calls.append((method, self.path, dict(self.headers), body))
                code, hdrs, data = mock.handler(method, self.path, self.headers, body)
                if isinstance(data, (dict, list)):
                    data = json.dumps(data).encode()
                    hdrs = {"Content-Type": "application/json", **(hdrs or {})}
                elif isinstance(data, str):
                    data = data.encode()
                self.send_response(code)
                for k, v in (hdrs or {}).items():
                    self.send_header(k, v)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_GET(self):
                self._do("GET")

            def do_POST(self):
                self._do("POST")

        self.port = free_port()
        self.srv = http.server.ThreadingHTTPServer(("127.0.0.1", self.port), H)
        self.srv.handle_error = lambda *a: None      # klien putus di tengah jalan: abaikan
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.port}"

    def close(self):
        self.srv.shutdown()


def chat_reply(msg, usage=None):
    return 200, {}, {"choices": [{"message": msg}], "usage": usage or {"prompt_tokens": 10, "completion_tokens": 5}}


def tool_call(i, name, args):
    return {"id": i, "type": "function", "function": {"name": name, "arguments": json.dumps(args)}}


def coding_llm(method, path, headers, body):
    """AI tiruan: tulis file -> edit -> jalankan -> laporan."""
    if method == "GET":
        return 200, {}, {"data": [{"id": "model-a"}, {"id": "model-b"}]}
    ms = body["messages"]
    n_tool = len([m for m in ms if m["role"] == "tool"])
    if n_tool == 0:
        return chat_reply({"role": "assistant", "content": None, "tool_calls": [
            tool_call("a", "write_file", {"path": "hello.py", "content": "print('halo')\n"})]})
    if n_tool == 1:
        return chat_reply({"role": "assistant", "content": None, "tool_calls": [
            tool_call("b", "edit_file", {"path": "hello.py", "old": "halo", "new": "halo dunia"}),
            tool_call("c", "run_shell", {"command": "python3 hello.py"})]})
    return chat_reply({"role": "assistant", "content": "Selesai: " + ms[-1]["content"].splitlines()[-1]})


def run_cli(args, cwd, env_extra=None, timeout=30, stdin=""):
    env = {**os.environ, **(env_extra or {})}
    return subprocess.run([sys.executable, str(SCRIPT)] + args, cwd=cwd, env=env, input=stdin,
                          capture_output=True, text=True, timeout=timeout)


def workdir(name):
    d = TMP / "work" / name
    d.mkdir(parents=True, exist_ok=True)
    return d


# ====================================================================== unit
class TestSchedule(unittest.TestCase):
    def setUp(self):
        import datetime as dt
        self.base = dt.datetime(2026, 12, 1, 10, 30).timestamp()   # Selasa

    def fmt(self, s):
        n = A.next_run(s, self.base)
        return A._fmt(n) if n else None

    def test_formats(self):
        self.assertEqual(self.fmt("every 30m"), "2026-12-01 11:00")
        self.assertEqual(self.fmt("daily 07:00"), "2026-12-02 07:00")
        self.assertEqual(self.fmt("weekdays 09:00"), "2026-12-02 09:00")
        self.assertEqual(self.fmt("0 9 * * 6"), "2026-12-05 09:00")
        self.assertEqual(self.fmt("30 8 1 * *"), "2027-01-01 08:30")
        self.assertEqual(self.fmt("once 2026-12-24 08:00"), "2026-12-24 08:00")
        self.assertIsNone(self.fmt("once 2020-01-01 08:00"))

    def test_invalid(self):
        for bad in ("tiap pagi", "every 10s", "61 * * * *"):
            with self.assertRaises((ValueError, IndexError)):
                A.next_run(bad, self.base)


class TestCompaction(unittest.TestCase):
    def test_old_turns_trimmed(self):
        msgs = [{"role": "system", "content": "s"}, {"role": "user", "content": "u"},
                {"role": "assistant", "content": "", "tool_calls": [
                    {"id": "1", "type": "function", "function": {"name": "write_file", "arguments": json.dumps({"content": "x" * 5000})}}]},
                {"role": "tool", "tool_call_id": "1", "content": "y" * 5000}]
        A.compact_history(msgs)
        self.assertLess(len(msgs[3]["content"]), 500)
        json.loads(msgs[2]["tool_calls"][0]["function"]["arguments"])      # tetap JSON valid
        self.assertLess(len(msgs[2]["tool_calls"][0]["function"]["arguments"]), 400)


class TestSSRF(unittest.TestCase):
    def test_internal_addresses_blocked(self):
        for u in ("http://127.0.0.1:8090/", "http://169.254.169.254/latest", "http://10.1.2.3/", "http://localhost/"):
            self.assertIn("internal diblokir", A.t_fetch_url(u), u)


class TestFetch(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        def web(method, path, headers, body):
            if path.startswith("/reader/"):
                return 200, {"Content-Type": "text/plain"}, "# Reader\n" + path[8:] + " auth=" + headers.get("Authorization", "-")
            if path == "/static":
                return 200, {"Content-Type": "text/html"}, "<h1>Judul</h1>" + "<p>isi halaman panjang. </p>" * 40
            if path == "/spa":
                return 200, {"Content-Type": "text/html"}, '<noscript>enable JavaScript</noscript><div id="root"></div>'
            if path == "/blocked":
                return 403, {}, ""
            return 404, {}, ""
        cls.web = Mock(web)
        os.environ.update(ARVE_ALLOW_PRIVATE_FETCH="1", ARVE_FETCH_HOSTS="127.0.0.1", ARVE_READER_URL=cls.web.url + "/reader/", JINA_API_KEY="jk")

    @classmethod
    def tearDownClass(cls):
        cls.web.close()
        for k in ("ARVE_ALLOW_PRIVATE_FETCH", "ARVE_FETCH_HOSTS", "ARVE_READER_URL", "JINA_API_KEY"):
            os.environ.pop(k, None)

    def test_modes(self):
        u = self.web.url
        self.assertIn("Judul", A.t_fetch_url(u + "/static"))
        self.assertIn("BELUM TERBACA", A.t_fetch_url(u + "/spa"))
        spa = A.t_fetch_url(u + "/spa", "reader")
        self.assertIn("Jina Reader", spa)
        self.assertIn("auth=Bearer jk", spa)
        self.assertIn("HTTP 403", A.t_fetch_url(u + "/blocked"))
        self.assertIn("HTTP 404", A.t_fetch_url(u + "/nope"))
        self.assertNotIn("auth=", A.t_fetch_url(u + "/spa", "direct"))      # layanan luar hanya bila diminta


class TestMCP(unittest.TestCase):
    def make_server(self, sse):
        tools = [{"name": "get_account", "inputSchema": {"type": "object"}, "annotations": {"readOnlyHint": True}},
                 {"name": "create_post", "inputSchema": {"type": "object", "properties": {"text": {"type": "string"}}}}]

        def h(method, path, headers, body):
            if "KUNCI" not in (headers.get("Authorization") or ""):
                return 401, {}, ""
            if "id" not in body:
                return 202, {}, ""
            if body["method"] != "initialize" and headers.get("Mcp-Session-Id") != "S1":
                return 400, {}, ""
            res = {"initialize": {"protocolVersion": "2025-06-18", "instructions": "Pakai antrean."},
                   "tools/list": {"tools": tools},
                   "tools/call": {"content": [{"type": "text", "text": "OK " + json.dumps(body.get("params"))}]}}[body["method"]]
            msg = {"jsonrpc": "2.0", "id": body["id"], "result": res}
            if sse:
                data = 'event: message\ndata: {"jsonrpc":"2.0","method":"notifications/progress"}\n\n' \
                       f"event: message\ndata: {json.dumps(msg)}\n\n"
                return 200, {"Content-Type": "text/event-stream", "Mcp-Session-Id": "S1"}, data
            return 200, {"Mcp-Session-Id": "S1"}, msg
        return Mock(h)

    def test_json_and_sse(self):
        for sse in (False, True):
            srv = self.make_server(sse)
            try:
                c = A.MCPClient("buffer", srv.url + "/mcp", {"Authorization": "Bearer ${T_KEY}"})
                os.environ["T_KEY"] = "KUNCI"
                c.headers = {"Authorization": "Bearer KUNCI"}
                c.connect()
                self.assertEqual([t["name"] for t in c.tools], ["get_account", "create_post"])
                self.assertEqual(c.instructions, "Pakai antrean.")
                self.assertIn("halo", c.call("create_post", {"text": "halo"}))
            finally:
                srv.close()

    def test_mcp_add_command(self):
        srv = self.make_server(False)
        try:
            out = A.mcp_command(f"add notion {srv.url}/mcp KUNCI123")
            self.assertIn("✅ notion tersambung: 2 tools", out)
            cfg = json.loads(A.MCP_FILE.read_text())["servers"]["notion"]
            self.assertEqual(cfg["headers"], {"Authorization": "Bearer ${MCP_NOTION_TOKEN}"})   # token tidak ditulis di mcp.json
            self.assertNotIn("KUNCI123", A.MCP_FILE.read_text())
            self.assertIn("MCP_NOTION_TOKEN=KUNCI123", (A.HOME / ".env").read_text())
            self.assertIn("notion: 2 tools", A.mcp_command(""))
            self.assertIn("dimatikan", A.mcp_command("off notion"))
            self.assertNotIn("notion", A.MCP_CLIENTS)
            self.assertIn("aktif", A.mcp_command("on notion"))
            self.assertIn("dihapus", A.mcp_command("remove notion"))
            self.assertNotIn("notion", json.loads(A.MCP_FILE.read_text())["servers"])
            self.assertNotIn("KUNCI123", (A.HOME / ".env").read_text())
        finally:
            A.mcp_command("remove notion")
            srv.close()

    def test_github_login_device_flow(self):
        """Sambung GitHub dari aplikasi tanpa tempel token: kode perangkat, tunggu, lalu token tersimpan di server."""
        api = lambda m, path, body=None: A.api_v1(None, m, "/api/v1" + path, {}, body or {})
        mcp = self.make_server(False)
        polls = []

        def fake(url, data):
            if url.endswith("/login/device/code"):
                self.assertNotIn("client_secret", data)
                return {"device_code": "DEV123", "user_code": "ABCD-1234", "interval": 1,
                        "verification_uri": "https://github.com/login/device", "expires_in": 900}
            self.assertEqual(data["device_code"], "DEV123")
            polls.append(1)
            if len(polls) == 1:
                return {"error": "authorization_pending"}
            return {"access_token": "gho_KUNCIGITHUB", "token_type": "bearer"}
        saved = (A._gh_post, os.environ.get("ARVE_GITHUB_MCP_URL"), os.environ.get("GITHUB_TOKEN"))
        A._gh_post = fake
        os.environ["ARVE_GITHUB_MCP_URL"] = mcp.url + "/mcp"
        try:
            self.assertTrue(next(t for t in api("GET", "/connections/templates")[1]["items"] if t["id"] == "github")["login"])
            code, r = api("POST", "/github/login")
            self.assertEqual(code, 200, r)
            self.assertEqual(r["user_code"], "ABCD-1234")
            self.assertNotIn("DEV123", json.dumps(r))
            self.assertEqual(api("POST", "/github/login/poll", {"login_id": "salah"})[0], 410)
            self.assertEqual(api("POST", "/github/login/poll", {"login_id": r["login_id"]}), (200, {"status": "pending", "interval": 5}))
            code, done = api("POST", "/github/login/poll", {"login_id": r["login_id"]})
            self.assertEqual((code, done["status"]), (200, "authorized"), done)
            self.assertEqual((done["connection"]["id"], done["connection"]["status"]), ("github", "ok"))
            self.assertEqual(os.environ.get("GITHUB_TOKEN"), "gho_KUNCIGITHUB")
            self.assertNotIn("KUNCIGITHUB", json.dumps(api("GET", "/connections")[1]))
            self.assertEqual(api("POST", "/github/login/poll", {"login_id": r["login_id"]})[0], 410)
            # login ulang memperbarui token koneksi yang sudah ada
            code, r = api("POST", "/github/login")
            polls.clear()
            api("POST", "/github/login/poll", {"login_id": r["login_id"]})
            self.assertEqual(api("POST", "/github/login/poll", {"login_id": r["login_id"]})[1]["connection"]["status"], "ok")
        finally:
            A.mcp_command("remove github")
            mcp.close()
            A._gh_post = saved[0]
            for k, v in (("ARVE_GITHUB_MCP_URL", saved[1]), ("GITHUB_TOKEN", saved[2])):
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v
            A.env_write("GITHUB_TOKEN", saved[2] or "")
        self.assertNotIn("KUNCIGITHUB", (A.HOME / ".env").read_text())

    def test_buffer_from_connections(self):
        """Buffer dari menu Koneksi cukup dengan API key; alamat Buffer apa pun memakai integrasi bawaan."""
        api = lambda m, path, body=None: A.api_v1(None, m, "/api/v1" + path, {}, body or {})
        saved = os.environ.pop("BUFFER_API_KEY", None), A.MCP_PRESETS["buffer"][1]["url"]
        srv = self.make_server(False)
        A.MCP_PRESETS["buffer"][1]["url"] = srv.url + "/mcp"
        try:
            code, r = api("POST", "/connections", {"type": "mcp", "name": "buffer", "url": srv.url + "/mcp", "token": "SALAHKEY99"})
            self.assertEqual(code, 400, r)
            self.assertIn("ditolak", r["error"])
            self.assertFalse(os.environ.get("BUFFER_API_KEY"))            # key salah tidak disimpan
            code, r = api("POST", "/connections", {"type": "mcp", "name": "bufferku",
                                                   "url": "https://api.buffer.com/1/", "token": "KUNCIBUFFER1"})
            self.assertEqual(code, 201, r)
            self.assertEqual((r["connection"]["id"], r["connection"]["status"]), ("buffer", "ok"))
            self.assertEqual(os.environ.get("BUFFER_API_KEY"), "KUNCIBUFFER1")
            self.assertEqual(api("DELETE", "/connections/buffer")[0], 200)
        finally:
            A.MCP_PRESETS["buffer"][1]["url"] = saved[1]
            A.integration_key_command("buffer", "off")
            if saved[0] is not None:
                os.environ["BUFFER_API_KEY"] = saved[0]
            srv.close()

    def test_connections_api(self):
        """Koneksi gaya MCP: daftar mulai kosong, tambah, matikan tool, matikan koneksi, hapus."""
        api = lambda m, path, body=None: A.api_v1(None, m, "/api/v1" + path, {}, body or {})
        saved = {k: os.environ.pop(k, None) for k in ("ARVEPOS_REPORT_URL", "ARVEMART_REPORT_URL",
                                                      "BUFFER_API_KEY", "COMPOSIO_API_KEY")}
        A.mcp_connect_all(verbose=False)
        srv = self.make_server(False)
        try:
            self.assertEqual(api("GET", "/connections"), (200, {"items": []}))
            self.assertEqual(api("GET", "/integrations"), (200, {"items": []}))
            code, tpl = api("GET", "/connections/templates")
            self.assertEqual(code, 200)
            self.assertIn("github", [t["id"] for t in tpl["items"]])
            self.assertEqual([t["id"] for t in tpl["items"]], ["github", "buffer", "mcp"])
            code, r = api("POST", "/connections", {"type": "mcp", "name": "gh", "url": srv.url + "/mcp", "token": "KUNCIRAHASIA"})
            self.assertEqual(code, 201, r)
            self.assertEqual((r["connection"]["status"], r["connection"]["tools"]), ("ok", 2))
            self.assertNotIn("KUNCIRAHASIA", json.dumps(api("GET", "/connections")[1]))
            code, r = api("PATCH", "/connections/gh/tools", {"tool": "create_post", "enabled": False})
            self.assertEqual(code, 200, r)
            self.assertNotIn("gh__create_post", A.MCP_TOOLS)
            self.assertIn("gh__get_account", A.MCP_TOOLS)
            self.assertEqual(api("GET", "/connections/gh")[1]["tools_off"], 1)
            self.assertEqual(api("PATCH", "/connections/gh", {"enabled": False})[1]["status"], "off")
            self.assertNotIn("gh", A.MCP_CLIENTS)
            api("PATCH", "/connections/gh", {"enabled": True})
            self.assertNotIn("gh__create_post", A.MCP_TOOLS)          # tool yang dimatikan tetap mati
            self.assertEqual(api("POST", "/connections", {"type": "report", "source": "arvepos",
                                                          "url": "http://contoh.com/api", "token": "abcdef"})[0], 400)
            code, r = api("POST", "/connections", {"type": "report", "source": "arvepos",
                                                   "url": "https://pos.contoh.com/api/agent/v1", "token": "abcdef"})
            self.assertEqual(code, 201, r)
            self.assertEqual(sorted(c["id"] for c in api("GET", "/connections")[1]["items"]), ["arvepos", "gh"])
            self.assertEqual(api("DELETE", "/connections/arvepos")[0], 200)
            self.assertEqual(api("DELETE", "/connections/gh")[0], 200)
            self.assertEqual(api("GET", "/connections"), (200, {"items": []}))
            self.assertEqual(api("GET", "/connections/../x")[0], 404)
            self.assertNotIn("KUNCIRAHASIA", (A.HOME / ".env").read_text())
        finally:
            A.mcp_command("remove gh")
            for k, v in saved.items():
                if v is not None:
                    os.environ[k] = v
            for k in ("ARVEPOS_REPORT_URL", "ARVEPOS_REPORT_TOKEN"):
                os.environ.pop(k, None)
            srv.close()

    def test_mcp_add_validation(self):
        self.assertIn("Pakai:", A.mcp_command("add x"))
        self.assertIn("URL harus", A.mcp_command("add tes http://contoh.com/mcp"))
        self.assertIn("Nama tidak valid", A.mcp_command("add buffer https://x.com/mcp"))
        self.assertIn("Nama tidak valid", A.mcp_command("add ../x https://x.com/mcp"))
        self.assertIn("header tidak valid", A.mcp_command("add tes https://x.com/mcp header=a:b tok123456"))
        out = A.mcp_command("add gagal https://127.0.0.1:9/mcp tok123456")
        self.assertIn("gagal tersambung", out)
        A.mcp_command("remove gagal")

    def test_bad_key_reported(self):
        srv = self.make_server(False)
        try:
            os.environ["BUFFER_API_KEY"] = "salah"
            os.environ["ARVE_BUFFER_URL"] = srv.url + "/mcp"
            importlib_reload_presets()
            A.mcp_connect_all(verbose=False)
            self.assertIn("401", A.MCP_CLIENTS["buffer"].error)
        finally:
            os.environ.pop("BUFFER_API_KEY")
            os.environ.pop("ARVE_BUFFER_URL")
            importlib_reload_presets()
            A.mcp_connect_all(verbose=False)
            srv.close()

    def test_write_tools_need_approval(self):
        srv = self.make_server(False)
        try:
            cl = A.MCPClient("buffer", srv.url + "/mcp", {"Authorization": "Bearer KUNCI"})
            cl.connect()
            A.MCP_CLIENTS["buffer"] = cl
            for t in cl.tools:
                A.MCP_TOOLS["buffer__" + t["name"]] = (cl, t["name"], t)

            class No:
                def confirm(self, what):
                    return False
            saved, A.UI, A.AUTO_YES = A.UI, No(), False
            try:
                self.assertIn("OK", A.run_tool("buffer__get_account", "{}"))            # baca: tanpa izin
                self.assertIn("Ditolak", A.run_tool("buffer__create_post", '{"text": "x"}'))  # tulis: wajib izin
            finally:
                A.UI = saved
                A.MCP_CLIENTS.clear()
                A.MCP_TOOLS.clear()
        finally:
            srv.close()



class TestCustomProvider(unittest.TestCase):
    """Penyedia 'custom': URL sendiri yang kompatibel OpenAI (mis. 9Router), key opsional."""

    def make(self, need_key=None):
        seen = {}

        def h(method, path, headers, body):
            if need_key and headers.get("Authorization") != f"Bearer {need_key}":
                return 401, {}, {"error": "unauthorized"}
            if method == "GET":
                return 200, {}, {"data": [{"id": "kr/claude-sonnet"}, {"id": "gh/gpt-5"}]}
            seen["model"], seen["auth"] = body["model"], headers.get("Authorization")
            return chat_reply({"role": "assistant", "content": "HALO DARI 9ROUTER"})
        return Mock(h), seen

    def env(self, name, **kw):
        home = TMP / f"home-custom-{name}"
        (home / ".arve").mkdir(parents=True, exist_ok=True)
        (home / ".arve" / ".env").write_text("".join(f"{k}={v}\n" for k, v in kw.items()))
        e = {k: v for k, v in os.environ.items() if not k.startswith("ARVE_") and not k.endswith("_API_KEY")}
        e["HOME"] = str(home)
        return e

    def run_env(self, env, args):
        return subprocess.run([sys.executable, str(SCRIPT)] + args, cwd=workdir("custom"), env=env,
                              capture_output=True, text=True, timeout=30)

    def test_base_url_only_no_key_no_model(self):
        srv, seen = self.make()
        try:
            r = self.run_env(self.env("a", ARVE_BASE_URL=srv.url + "/v1/"), ["halo"])
            self.assertIn("HALO DARI 9ROUTER", r.stdout, r.stderr)
            self.assertEqual(seen["model"], "gh/gpt-5")                  # model pertama (urut) dari endpoint
            self.assertIsNone(seen["auth"])
        finally:
            srv.close()

    def test_custom_with_key_and_model(self):
        srv, seen = self.make(need_key="sk-9r")
        try:
            r = self.run_env(self.env("b", ARVE_PROVIDER="custom", ARVE_BASE_URL=srv.url + "/v1",
                                      ARVE_API_KEY="sk-9r", ARVE_MODEL="gh/gpt-5"), ["halo"])
            self.assertIn("HALO DARI 9ROUTER", r.stdout, r.stderr)
            self.assertEqual(seen["model"], "gh/gpt-5")
            self.assertEqual(seen["auth"], "Bearer sk-9r")
        finally:
            srv.close()

    def test_provider_key_not_sent_to_custom_url(self):
        """Key OpenRouter tidak boleh ikut terkirim ke URL custom."""
        srv, seen = self.make()
        try:
            e = self.env("c", ARVE_PROVIDER="custom", ARVE_BASE_URL=srv.url + "/v1", ARVE_MODEL="gh/gpt-5")
            e["OPENROUTER_API_KEY"] = "sk-or-RAHASIA"
            r = self.run_env(e, ["halo"])
            self.assertIn("HALO DARI 9ROUTER", r.stdout, r.stderr)
            self.assertIsNone(seen["auth"])
        finally:
            srv.close()

    def test_list_models_flag_for_setup(self):
        """`arve setup` memakai --list-models untuk menampilkan pilihan model setelah key diisi."""
        srv, _ = self.make(need_key="sk-9r")
        try:
            e = self.env("d", ARVE_BASE_URL=srv.url + "/v1", ARVE_API_KEY="sk-9r")
            r = self.run_env(e, ["--list-models", "-p", "custom"])
            self.assertEqual(r.stdout.split(), ["gh/gpt-5", "kr/claude-sonnet"], r.stderr)
            r = self.run_env(self.env("e", ARVE_BASE_URL=srv.url + "/v1", ARVE_API_KEY="salah"),
                             ["--list-models", "-p", "custom"])
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("Gagal mengambil daftar model", r.stderr)
        finally:
            srv.close()

    def test_custom_without_url_rejected(self):
        llm = A.LLM("https://openrouter.ai/api/v1", "k", "m", "openrouter")
        os.environ.pop("ARVE_BASE_URL", None)
        with self.assertRaises(RuntimeError):
            llm.switch_provider("custom")
        os.environ["ARVE_BASE_URL"] = "http://127.0.0.1:20128/v1/"
        os.environ["ARVE_MODEL"] = "kr/claude-sonnet"
        try:
            llm.switch_provider("custom")
            self.assertEqual((llm.base, llm.provider, llm.model), ("http://127.0.0.1:20128/v1", "custom", "kr/claude-sonnet"))
        finally:
            os.environ.pop("ARVE_BASE_URL")
            os.environ.pop("ARVE_MODEL")

    def test_models_command_lists_custom(self):
        srv, _ = self.make()
        try:
            llm = A.LLM(srv.url + "/v1", None, "x", "custom")
            text, listed = A.cmd_models(llm, "")
            self.assertIn("kr/claude-sonnet", text)
            self.assertIn("custom", text)                                 # tersedia di daftar provider
            A.cmd_models(llm, "2")
            self.assertEqual(llm.model, "kr/claude-sonnet")
        finally:
            srv.close()


class TestFastFail(unittest.TestCase):
    """Penyedia AI salah alamat/mati harus cepat diberitahu, bukan menunggu lama."""

    def test_connection_refused_fails_fast(self):
        llm = A.LLM(f"http://127.0.0.1:{free_port()}/v1", None, "m", "custom")
        t0 = time.time()
        with self.assertRaises(RuntimeError) as cm:
            llm.chat([{"role": "system", "content": "x"}, {"role": "user", "content": "y"}])
        self.assertLess(time.time() - t0, 2)
        self.assertIn("arve setup", str(cm.exception))

    def test_retries_limited_and_announced(self):
        calls = []
        def h(method, path, headers, body):
            calls.append(1)
            return 503, {}, {"error": "busy"}
        srv = Mock(h)
        notes = []
        class UI:
            def retry(self, t): notes.append(t)
        saved, A.UI = A.UI, UI()
        try:
            llm = A.LLM(srv.url + "/v1", None, "m", "custom")
            t0 = time.time()
            with self.assertRaises(RuntimeError):
                llm.chat([{"role": "system", "content": "x"}, {"role": "user", "content": "y"}])
            self.assertEqual(len(calls), 3)                    # default ARVE_LLM_RETRIES=3
            self.assertLess(time.time() - t0, 8)
            self.assertEqual(len(notes), 2)
            self.assertIn("HTTP 503", notes[0])
        finally:
            A.UI = saved
            srv.close()

    def test_cloudflare_524_retried(self):
        """HTTP 524 (Cloudflare: penyedia terlalu lama) kini dicoba ulang, bukan langsung gagal."""
        calls = []
        def h(method, path, headers, body):
            calls.append(1)
            if len(calls) == 1:
                return 524, {}, "<html>A timeout occurred</html>"
            return 200, {}, {"choices": [{"message": {"role": "assistant", "content": "OK"}}]}
        srv = Mock(h)
        notes = []
        class UI:
            def retry(self, t): notes.append(t)
        saved, A.UI = A.UI, UI()
        try:
            llm = A.LLM(srv.url + "/v1", None, "m", "custom")
            msg, _ = llm.chat([{"role": "system", "content": "x"}, {"role": "user", "content": "y"}])
            self.assertEqual(msg["content"], "OK")
            self.assertEqual(len(calls), 2)
            self.assertIn("HTTP 524", notes[0])
            self.assertIn("Cloudflare", notes[0])
        finally:
            A.UI = saved
            srv.close()

    def test_524_final_error_explains(self):
        def h(method, path, headers, body):
            return 524, {}, "timeout"
        srv = Mock(h)
        try:
            llm = A.LLM(srv.url + "/v1", None, "m", "custom")
            llm.retries = 1
            with self.assertRaises(RuntimeError) as cm:
                llm.chat([{"role": "system", "content": "x"}, {"role": "user", "content": "y"}])
            self.assertIn("HTTP 524", str(cm.exception))
            self.assertIn("terlalu lama", str(cm.exception))
            self.assertEqual(len(srv.calls), 1)
        finally:
            srv.close()

    def test_doctor_quick_when_ai_down(self):
        home = TMP / "home-doctor-fast"
        (home / ".arve").mkdir(parents=True, exist_ok=True)
        (home / ".arve" / ".env").write_text(f"ARVE_BASE_URL=http://127.0.0.1:{free_port()}/v1\nARVE_MODEL=m\n")
        e = {k: v for k, v in os.environ.items() if not k.startswith("ARVE_") and not k.endswith("_API_KEY")}
        e["HOME"] = str(home)
        t0 = time.time()
        r = subprocess.run([sys.executable, str(SCRIPT), "--doctor"], cwd=workdir("doc"), env=e,
                           capture_output=True, text=True, timeout=60)
        self.assertLess(time.time() - t0, 10, r.stdout)
        self.assertIn("Tidak bisa konek", r.stdout + r.stderr)


class TestResponseFormats(unittest.TestCase):
    """Router (mis. 9Router) yang membalas streaming / format aneh."""

    def run_with(self, status, headers, body):
        seen = {}
        def h(method, path, hdrs, b):
            seen["body"] = b
            return status, headers, body
        srv = Mock(h)
        try:
            llm = A.LLM(srv.url + "/v1", None, "combo-first", "custom")
            return llm.chat([{"role": "system", "content": "x"}, {"role": "user", "content": "tes"}]), seen
        finally:
            srv.close()

    def test_requests_stream_by_default(self):
        """2.10.0: jawaban dialirkan supaya proxy (Cloudflare) tidak memutus dengan 524; balasan JSON biasa tetap dibaca."""
        (msg, _), seen = self.run_with(200, {}, {"choices": [{"message": {"role": "assistant", "content": "OK"}}]})
        self.assertIs(seen["body"]["stream"], True)
        self.assertEqual(seen["body"]["stream_options"], {"include_usage": True})
        self.assertEqual(msg["content"], "OK")

    def test_stream_off_by_env(self):
        os.environ["ARVE_LLM_STREAM"] = "0"
        try:
            _, seen = self.run_with(200, {}, {"choices": [{"message": {"role": "assistant", "content": "OK"}}]})
        finally:
            os.environ.pop("ARVE_LLM_STREAM", None)
        self.assertIs(seen["body"]["stream"], False)
        self.assertNotIn("stream_options", seen["body"])

    def test_falls_back_when_stream_rejected(self):
        """Penyedia yang menolak stream: diulang sekali tanpa stream, lalu diingat (tidak dicoba stream lagi)."""
        bodies = []
        def h(method, path, hdrs, b):
            bodies.append(b)
            if b.get("stream"):
                return 400, {}, {"error": {"message": "stream_options not supported"}}
            return 200, {}, {"choices": [{"message": {"role": "assistant", "content": "OK"}}]}
        srv = Mock(h)
        try:
            llm = A.LLM(srv.url + "/v1", None, "tanpa-stream", "custom")
            msgs = [{"role": "system", "content": "x"}, {"role": "user", "content": "tes"}]
            self.assertEqual(llm.chat(msgs)[0]["content"], "OK")
            self.assertEqual([b["stream"] for b in bodies], [True, False])
            llm.chat(msgs)
            self.assertEqual([b["stream"] for b in bodies], [True, False, False])
        finally:
            A.NO_STREAM.discard((srv.url + "/v1", "tanpa-stream"))
            srv.close()

    def test_genuine_400_not_remembered(self):
        """400 yang memang salah permintaan (gagal juga tanpa stream) tidak mematikan stream untuk seterusnya."""
        def h(method, path, hdrs, b):
            return 400, {}, {"error": {"message": "bad request"}}
        srv = Mock(h)
        try:
            llm = A.LLM(srv.url + "/v1", None, "m400", "custom")
            with self.assertRaises(RuntimeError) as cm:
                llm.chat([{"role": "system", "content": "x"}, {"role": "user", "content": "tes"}])
            self.assertIn("HTTP 400", str(cm.exception))
            self.assertEqual(len(srv.calls), 2)
            self.assertNotIn((srv.url + "/v1", "m400"), A.NO_STREAM)
        finally:
            srv.close()

    def test_sse_text(self):
        sse = ('data: {"choices":[{"delta":{"role":"assistant","content":"O"}}]}\n\n'
               'data: {"choices":[{"delta":{"content":"K"}}]}\n\n'
               'data: {"choices":[],"usage":{"prompt_tokens":3,"completion_tokens":1}}\n\ndata: [DONE]\n\n')
        (msg, usage), _ = self.run_with(200, {"Content-Type": "text/event-stream"}, sse)
        self.assertEqual(msg["content"], "OK")
        self.assertEqual(usage.get("prompt_tokens"), 3)

    def test_sse_tool_calls(self):
        sse = ('data: {"choices":[{"delta":{"tool_calls":[{"index":0,"id":"c1","function":{"name":"read_file","arguments":"{\\"pa"}}]}}]}\n\n'
               'data: {"choices":[{"delta":{"tool_calls":[{"index":0,"function":{"arguments":"th\\": \\"a.py\\"}"}}]}}]}\n\n'
               'data: [DONE]\n\n')
        (msg, _), _ = self.run_with(200, {"Content-Type": "text/event-stream"}, sse)
        tc = msg["tool_calls"][0]
        self.assertEqual((tc["id"], tc["function"]["name"]), ("c1", "read_file"))
        self.assertEqual(json.loads(tc["function"]["arguments"]), {"path": "a.py"})

    def test_html_reply_clear_error(self):
        t0 = time.time()
        with self.assertRaises(RuntimeError) as cm:
            self.run_with(200, {"Content-Type": "text/html"}, "<html>Bad Gateway</html>")
        self.assertIn("bukan JSON", str(cm.exception))
        self.assertIn("Bad Gateway", str(cm.exception))
        self.assertLess(time.time() - t0, 2)                   # tidak dicoba ulang
        with self.assertRaises(RuntimeError) as cm:
            self.run_with(200, {}, "")
        self.assertIn("kosong", str(cm.exception))

def importlib_reload_presets():
    A.MCP_PRESETS["buffer"][1]["url"] = os.environ.get("ARVE_BUFFER_URL", "https://mcp.buffer.com/mcp")


# ====================================================================== end-to-end (proses terpisah)
class TestCLI(unittest.TestCase):
    def test_one_shot_agent(self):
        llm = Mock(coding_llm)
        try:
            d = workdir("cli")
            r = run_cli(["-p", "ollama", "--base-url", llm.url + "/v1", "-y", "buat hello.py"], d,
                        {"HOME": str(TMP / "home-cli")})
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual((d / "hello.py").read_text(), "print('halo dunia')\n")   # -y: file boleh
            self.assertIn("Ditolak", r.stdout)                                          # shell tetap ditanya
        finally:
            llm.close()

    def test_provider_error_with_status_200(self):
        llm = Mock(lambda m, p, h, b: (200, {}, {"error": {"message": "Provider returned error", "code": 400}}))
        try:
            r = run_cli(["-p", "ollama", "--base-url", llm.url + "/v1", "halo"], workdir("err"), {"HOME": str(TMP / "home-err")})
            self.assertIn("Provider returned error", r.stdout + r.stderr)
            self.assertNotIn("Traceback", r.stderr)
        finally:
            llm.close()

    def test_tool_call_without_id_and_dict_arguments(self):
        def h(method, path, headers, body):
            if body["messages"][-1]["role"] == "user":
                return chat_reply({"content": None, "tool_calls": [
                    {"function": {"name": "write_file", "arguments": {"path": "x.txt", "content": "ok"}}}]})
            ids = [m.get("tool_call_id") for m in body["messages"] if m["role"] == "tool"]
            assert all(ids), "tool_call_id harus terisi"
            return chat_reply({"role": "assistant", "content": "beres"})
        llm = Mock(h)
        try:
            d = workdir("dictargs")
            r = run_cli(["-p", "ollama", "--base-url", llm.url + "/v1", "-y", "tulis"], d, {"HOME": str(TMP / "home-da")})
            self.assertIn("beres", r.stdout, r.stderr)
            self.assertEqual((d / "x.txt").read_text(), "ok")
        finally:
            llm.close()

    def test_terminal_survives_unexpected_error(self):
        llm = Mock(lambda m, p, h, b: (200, {}, {"choices": "rusak"}))
        try:
            r = run_cli(["-p", "ollama", "--base-url", llm.url + "/v1"], workdir("survive"),
                        {"HOME": str(TMP / "home-sv")}, stdin="halo\n/exit\n")
            self.assertNotIn("Traceback", r.stderr)
            self.assertEqual(r.returncode, 0)
        finally:
            llm.close()

    def test_version_and_doctor(self):
        r = run_cli(["--version"], TMP)
        self.assertIn("ARVE AGENT", r.stdout)
        r = run_cli(["--doctor", "-p", "ollama", "--base-url", "http://127.0.0.1:9/v1"], TMP, {"HOME": str(TMP / "home-doc")})
        self.assertIn("cek instalasi", r.stdout)


class TestTelegram(unittest.TestCase):
    def test_flow(self):
        llm = Mock(coding_llm)
        sent, state = [], {"k": 0, "tag": None}

        def tg(method, path, headers, body):
            m = path.rsplit("/", 1)[1]
            if m == "getMe":
                return 200, {}, {"ok": True, "result": {"username": "testbot"}}
            if m == "sendMessage":
                sent.append(body)
                if "reply_markup" in body:
                    state["tag"] = body["reply_markup"]["inline_keyboard"][0][0]["callback_data"]
                return 200, {}, {"ok": True, "result": {"message_id": len(sent)}}
            if m == "getUpdates":
                k = state["k"]
                state["k"] += 1
                msg = lambda i, uid, t: {"update_id": i, "message": {"message_id": i, "chat": {"id": uid}, "from": {"id": uid}, "text": t}}
                if k == 0:
                    bad = {"update_id": 0, "callback_query": {"id": "z", "from": {"id": 111}, "data": "m:bukan-angka",
                                                              "message": {"chat": {"id": 111}, "message_id": 1}}}
                    return 200, {}, {"ok": True, "result": [bad, msg(1, 999, "halo"), msg(2, 111, "/start"), msg(3, 111, "buat hello.py")]}
                if state["tag"] and k < 12:      # tekan tombol "Selalu" untuk izin pertama
                    t, state["tag"] = state["tag"], None
                    return 200, {}, {"ok": True, "result": [{"update_id": 10 + k, "callback_query": {
                        "id": "q", "from": {"id": 111}, "data": t[:-2] + ":a", "message": {"chat": {"id": 111}, "message_id": 1}}}]}
                time.sleep(0.2)
                return 200, {}, {"ok": True, "result": []}
            return 200, {}, {"ok": True, "result": True}
        bot = Mock(tg)
        try:
            d = workdir("tg")
            try:
                run_cli(["--telegram", "-p", "ollama", "--base-url", llm.url + "/v1"], d, {
                    "HOME": str(TMP / "home-tg"), "TELEGRAM_API_BASE": bot.url, "TELEGRAM_BOT_TOKEN": "x",
                    "TELEGRAM_ALLOWED_USERS": "111"}, timeout=8)
            except subprocess.TimeoutExpired:
                pass
            texts = [s["text"] for s in sent]
            self.assertTrue(any("Terjadi error" in t for t in texts), texts)       # update rusak dilaporkan, bot jalan terus
            self.assertTrue(any("Akses ditolak" in t and "999" in t for t in texts), texts)
            self.assertTrue(any("Halo! Aku ARVE AGENT" in t for t in texts))
            self.assertTrue(any("halo dunia" in t for t in texts), texts)
            self.assertEqual((d / "hello.py").read_text(), "print('halo dunia')\n")
        finally:
            llm.close()
            bot.close()


    def test_stale_messages_not_executed(self):
        """Pesan yang dikirim saat bot mati (mis. /models 15 lama) tidak dijalankan setelah restart."""
        llm = Mock(coding_llm)
        sent, state = [], {"k": 0}

        def tg(method, path, headers, body):
            m = path.rsplit("/", 1)[1]
            if m == "getMe":
                return 200, {}, {"ok": True, "result": {"username": "testbot"}}
            if m == "sendMessage":
                sent.append(body)
                return 200, {}, {"ok": True, "result": {"message_id": len(sent)}}
            if m == "getUpdates":
                state["k"] += 1
                if state["k"] == 1:
                    old = int(time.time()) - 3600
                    return 200, {}, {"ok": True, "result": [
                        {"update_id": 1, "message": {"message_id": 1, "date": old, "chat": {"id": 111},
                                                     "from": {"id": 111}, "text": "/models set model-lama"}},
                        {"update_id": 2, "message": {"message_id": 2, "date": int(time.time()), "chat": {"id": 111},
                                                     "from": {"id": 111}, "text": "/start"}}]}
                time.sleep(0.2)
                return 200, {}, {"ok": True, "result": []}
            return 200, {}, {"ok": True, "result": True}
        bot = Mock(tg)
        home = TMP / "home-tg-stale"
        try:
            try:
                run_cli(["--telegram", "-p", "ollama", "--base-url", llm.url + "/v1"], workdir("tg-stale"), {
                    "HOME": str(home), "TELEGRAM_API_BASE": bot.url, "TELEGRAM_BOT_TOKEN": "x",
                    "TELEGRAM_ALLOWED_USERS": "111"}, timeout=6)
            except subprocess.TimeoutExpired:
                pass
            texts = [x["text"] for x in sent]
            self.assertTrue(any("tidak dijalankan" in t and "/models set model-lama" in t for t in texts), texts)
            self.assertFalse(any("model-lama" in t and "diganti" in t for t in texts), texts)
            self.assertTrue(any("Halo! Aku ARVE AGENT" in t for t in texts))     # pesan baru tetap dijawab
            state_file = home / ".arve" / "state.json"
            self.assertFalse(state_file.exists() and "model-lama" in state_file.read_text())
        finally:
            llm.close()
            bot.close()


class TestStop(unittest.TestCase):
    def test_stop_message_interrupts_task(self):
        """/stop yang dikirim saat agent bekerja menghentikan tugas di langkah berikutnya."""
        calls = {"llm": 0}

        def ai(method, path, headers, body):
            calls["llm"] += 1
            return chat_reply({"role": "assistant", "content": None, "tool_calls": [
                tool_call(f"t{calls['llm']}", "list_files", {"path": "."})]})        # tidak pernah selesai sendiri
        sent, state = [], {"k": 0}

        def tg(method, path, headers, body):
            m = path.rsplit("/", 1)[1]
            if m == "getMe":
                return 200, {}, {"ok": True, "result": {"username": "testbot"}}
            if m == "sendMessage":
                sent.append(body["text"])
                return 200, {}, {"ok": True, "result": {"message_id": len(sent)}}
            if m == "getUpdates":
                state["k"] += 1
                now = int(time.time())
                mk = lambda i, t: {"update_id": i, "message": {"message_id": i, "date": now, "chat": {"id": 111},
                                                              "from": {"id": 111}, "text": t}}
                if state["k"] == 1:
                    return 200, {}, {"ok": True, "result": [mk(1, "cek keamanan semua proyek")]}
                if state["k"] == 4:
                    return 200, {}, {"ok": True, "result": [mk(2, "stop")]}
                if body.get("timeout"):
                    time.sleep(0.2)
                return 200, {}, {"ok": True, "result": []}
            return 200, {}, {"ok": True, "result": True}
        llm, bot = Mock(ai), Mock(tg)
        try:
            try:
                run_cli(["--telegram", "-p", "ollama", "--base-url", llm.url + "/v1"], workdir("tg-stop"), {
                    "HOME": str(TMP / "home-tg-stop"), "TELEGRAM_API_BASE": bot.url, "TELEGRAM_BOT_TOKEN": "x",
                    "TELEGRAM_ALLOWED_USERS": "111"}, timeout=8)
            except subprocess.TimeoutExpired:
                pass
            self.assertTrue(any("Menghentikan" in t for t in sent), sent)
            self.assertTrue(any("Tugas dihentikan" in t for t in sent), sent)
            self.assertLess(calls["llm"], 8)                     # berhenti, tidak terus sampai batas langkah
        finally:
            llm.close()
            bot.close()

    def test_stop_word_detection(self):
        for t in ("/stop", "stop", "STOP", " berhenti ", "/stop@testbot", "batal"):
            self.assertTrue(A.is_stop(t), t)
        for t in ("stop server nginx", "jangan berhenti", "", None):
            self.assertFalse(A.is_stop(t), t)


class TestFormatting(unittest.TestCase):
    def test_markdown_to_telegram_html(self):
        h = A.md_to_tg_html("## Judul\n**tebal** dan `kode` <script>\n- satu\n```py\nx = 1 < 2\n```")
        self.assertIn("<b>Judul</b>", h)
        self.assertIn("<b>tebal</b>", h)
        self.assertIn("<code>kode</code>", h)
        self.assertIn("&lt;script&gt;", h)                  # HTML dari AI tidak pernah lolos mentah
        self.assertIn("• satu", h)
        self.assertIn('<pre><code class="language-py">x = 1 &lt; 2</code></pre>', h)   # tombol Copy di Telegram
        self.assertNotIn("**", h)

    def test_unclosed_code_fence_safe(self):
        h = A.md_to_tg_html("```\nkode tanpa penutup")
        self.assertEqual(h.count("<pre>"), h.count("</pre>"))

    def test_tool_step_labels(self):
        self.assertEqual(A.tool_step("read_file", '{"path": "/var/www/a/b/c/d/e/f/g/h/postgres.go"}', "1| x")[:2],
                         ("📄", "baca"))
        self.assertEqual(A.tool_step("run_shell", '{"command": "rm x"}', "Ditolak oleh pengguna.")[3], "✗ ditolak")
        self.assertEqual(A.tool_step("run_shell", '{"command": "go test"}', "exit=1\nFAIL")[3], "✗ exit=1")
        self.assertEqual(A.tool_step("run_shell", '{"command": "go test"}', "exit=0\nok")[3], "✓")
        self.assertEqual(A.tool_step("x", "bukan json", "")[3], "✓")
        self.assertTrue(A._short_path("/var/www/projects/lirasa/server/internal/store/postgres.go").startswith("…/"))


class TestUpdateCheck(unittest.TestCase):
    def test_newer_version_detected_and_cached(self):
        hits = []
        def h(method, path, headers, body):
            hits.append(1)
            return 200, {}, '#!/usr/bin/env python3\nVERSION = "99.0.0"\n'
        srv = Mock(h)
        os.environ.update(ARVE_UPDATE_CHECK="1")
        saved = A.UPDATE_URL
        A.UPDATE_URL = srv.url + "/arve_agent.py"
        try:
            (A.HOME / "update.json").unlink(missing_ok=True)
            self.assertEqual(A.check_update(force=True), "99.0.0")
            self.assertEqual(A.check_update(), "99.0.0")
            self.assertEqual(len(hits), 1)                       # disimpan, tidak memanggil GitHub tiap kali
            self.assertIn("arve update", A.update_notice())
            self.assertIn("arve update", A.status_text(A.LLM("http://x/v1", None, "m", "custom")))
        finally:
            A.UPDATE_URL = saved
            os.environ["ARVE_UPDATE_CHECK"] = "0"
            (A.HOME / "update.json").unlink(missing_ok=True)
            srv.close()

    def test_same_or_older_version_no_notice(self):
        self.assertGreater(A._vt("1.10.0"), A._vt("1.9.9"))
        self.assertFalse(A._vt("1.4.0") > A._vt(A.VERSION))
        self.assertIsNone(A.check_update(force=True))           # ARVE_UPDATE_CHECK=0 di tes

    def test_status_shows_copyable_command(self):
        os.environ["ARVE_UPDATE_CHECK"] = "0"
        t = A.status_text(A.LLM("http://x/v1", None, "m", "custom"))
        self.assertIn(A.VERSION, t)


class TestImageAndSosmed(unittest.TestCase):
    PNG = b"\x89PNG\r\n\x1a\n" + b"x" * 100

    def setUp(self):
        self.ws = workdir("img").resolve()
        self.saved = (A.ROOT, A.WORKSPACE, A.UI, A.AUTO_YES)
        A.ROOT = A.WORKSPACE = self.ws
        self.files = []
        class UI:
            asked = []
            def confirm(s, what): s.asked.append(what); return True
            def send_file(s, path, caption=""): self.files.append((str(path), caption))
            def info(s, t): pass
        A.UI, A.AUTO_YES = UI(), False

    def tearDown(self):
        A.ROOT, A.WORKSPACE, A.UI, A.AUTO_YES = self.saved
        for k in ("ARVE_IMAGE_BASE_URL", "ARVE_IMAGE_API_KEY", "ARVE_IMAGE_MODEL"):
            os.environ.pop(k, None)

    def serve(self, reply):
        seen = {}
        def h(method, path, headers, body):
            if path.endswith("/img.png"):
                return 200, {"Content-Type": "image/png"}, self.PNG
            seen.update(body=body, auth=headers.get("Authorization"), path=path)
            return 200, {}, reply(srv)
        srv = Mock(h)
        return srv, seen

    def test_generate_b64_saved_and_delivered(self):
        import base64
        srv, seen = self.serve(lambda s: {"data": [{"b64_json": base64.b64encode(self.PNG).decode()}]})
        os.environ.update(ARVE_IMAGE_BASE_URL=srv.url + "/v1", ARVE_IMAGE_API_KEY="sk-img", ARVE_IMAGE_MODEL="gpt-image-1")
        try:
            out = A.t_generate_image("poster kopi susu", "promo/kopi.png", "1024x1536")
            self.assertTrue(out.startswith("OK"), out)
            self.assertEqual((self.ws / "promo/kopi.png").read_bytes(), self.PNG)
            self.assertEqual(seen["body"]["size"], "1024x1536")
            self.assertEqual(seen["auth"], "Bearer sk-img")
            self.assertTrue(seen["path"].endswith("/v1/images/generations"))
            self.assertTrue(any("berbayar" in a for a in A.UI.asked))
            self.assertEqual(self.files[0][0], str(self.ws / "promo/kopi.png"))
        finally:
            srv.close()

    def test_generate_url_reply(self):
        srv, _ = self.serve(lambda s: {"data": [{"url": s.url + "/img.png"}]})
        os.environ.update(ARVE_IMAGE_BASE_URL=srv.url + "/v1", ARVE_IMAGE_API_KEY="k")
        try:
            out = A.t_generate_image("logo", "", "999x1")              # ukuran aneh → 1024x1024
            self.assertTrue(out.startswith("OK"), out)
            self.assertEqual(len(list((self.ws / "gambar").glob("*.png"))), 1)
        finally:
            srv.close()

    def test_generate_via_chat_fallback(self):
        """Router yang membuat gambar lewat chat (images API 404) → tetap jadi."""
        import base64
        b64 = base64.b64encode(self.PNG).decode()
        for style in ("images", "parts", "markdown"):
            def h(method, path, headers, body, style=style):
                if path.endswith("/images/generations"):
                    return 404, {}, {"error": "not found"}
                if path.endswith("/img.png"):
                    return 200, {"Content-Type": "image/png"}, self.PNG
                if style == "images":
                    m = {"role": "assistant", "content": "ini", "images": [{"type": "image_url",
                         "image_url": {"url": f"data:image/png;base64,{b64}"}}]}
                elif style == "parts":
                    m = {"role": "assistant", "content": [{"type": "text", "text": "ok"},
                         {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}"}}]}
                else:
                    m = {"role": "assistant", "content": f"![poster]({srv.url}/img.png)"}
                return chat_reply(m)
            srv = Mock(h)
            os.environ.update(ARVE_IMAGE_BASE_URL=srv.url + "/v1", ARVE_IMAGE_API_KEY="k", ARVE_IMAGE_MODEL="img-model")
            try:
                out = A.t_generate_image("kopi", f"chat-{style}.png")
                self.assertTrue(out.startswith("OK"), (style, out))
                self.assertEqual((self.ws / f"chat-{style}.png").read_bytes(), self.PNG)
            finally:
                srv.close()

    def test_generate_both_fail_clear_error(self):
        def h(method, path, headers, body):
            if path.endswith("/images/generations"):
                return 404, {}, {"error": "x"}
            return chat_reply({"role": "assistant", "content": "maaf saya hanya teks"})
        srv = Mock(h)
        os.environ.update(ARVE_IMAGE_BASE_URL=srv.url + "/v1", ARVE_IMAGE_API_KEY="k")
        try:
            out = A.t_generate_image("kopi", "gagal.png")
            self.assertIn("images API", out)
            self.assertIn("tidak mengirim gambar", out)
            self.assertFalse((self.ws / "gagal.png").exists())
        finally:
            srv.close()

    def test_image_follows_chat_provider(self):
        """Tanpa ARVE_IMAGE_*: gambar memakai URL & key provider chat, model gambar dipilih dari daftarnya."""
        import base64
        b64 = base64.b64encode(self.PNG).decode()
        seen = {}
        def h(method, path, headers, body):
            if method == "GET":
                return 200, {}, {"data": [{"id": "combo-first"}, {"id": "gemini-2.5-flash-image"}, {"id": "gpt-4o"}]}
            if path.endswith("/images/generations"):
                return 404, {}, {"error": "no"}
            seen.update(model=body["model"], auth=headers.get("Authorization"))
            return chat_reply({"role": "assistant", "content": "", "images": [
                {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}"}}]})
        srv = Mock(h)
        saved = A.ACTIVE_LLM
        A.ACTIVE_LLM = A.LLM(srv.url + "/v1", "sk-9router", "combo-first", "custom")
        A._IMG_MODEL_CACHE.clear()
        try:
            key, base, model = A.image_config()
            self.assertEqual((key, base, model), ("sk-9router", srv.url + "/v1", "gemini-2.5-flash-image"))
            out = A.t_generate_image("kopi", "ikut.png")
            self.assertTrue(out.startswith("OK"), out)
            self.assertEqual(seen, {"model": "gemini-2.5-flash-image", "auth": "Bearer sk-9router"})
            os.environ["ARVE_IMAGE_BASE_URL"] = "https://lain.example/v1"            # pengaturan sendiri menang
            self.assertEqual(A.image_config()[1], "https://lain.example/v1")
        finally:
            A.ACTIVE_LLM = saved
            A._IMG_MODEL_CACHE.clear()
            srv.close()

    def test_generate_needs_key_and_approval(self):
        os.environ.pop("OPENAI_API_KEY", None)
        self.assertIn("/imagegen", A.t_generate_image("x"))
        A.UI.confirm = lambda what: False
        os.environ.update(ARVE_IMAGE_API_KEY="k")
        self.assertIn("Ditolak", A.t_generate_image("x", "a.png"))
        self.assertFalse((self.ws / "a.png").exists())
        with self.assertRaises(PermissionError):
            A.t_generate_image("x", "../../luar.png")

    def test_send_to_user(self):
        (self.ws / "p.png").write_bytes(self.PNG)
        self.assertTrue(A.t_send_to_user("p.png", "poster").startswith("OK"))
        self.assertEqual(self.files[-1], (str(self.ws / "p.png"), "poster"))
        self.assertIn("ERROR", A.t_send_to_user("tidak-ada.png"))

    def test_telegram_upload_multipart(self):
        got = {}
        def tg(method, path, headers, body):
            got["path"], got["ctype"] = path, headers.get("Content-Type", "")
            return 200, {}, {"ok": True, "result": {"message_id": 1}}
        srv = Mock(tg)
        try:
            (self.ws / "p.png").write_bytes(self.PNG)
            bot = A.Telegram("x", api_base=srv.url) if "api_base" in A.Telegram.__init__.__code__.co_varnames else None
            if bot is None:
                os.environ["TELEGRAM_API_BASE"] = srv.url
                bot = A.Telegram("x")
            self.assertEqual(bot.upload(111, self.ws / "p.png", "cap"), {"message_id": 1})
            self.assertTrue(got["path"].endswith("/sendPhoto"))
            self.assertIn("multipart/form-data", got["ctype"])
        finally:
            os.environ.pop("TELEGRAM_API_BASE", None)
            srv.close()

    def test_sosmed_skill_and_division(self):
        self.assertIn("sosmed-iklan", A.DEFAULT_SKILLS)
        self.assertIn("generate_image", A.DEFAULT_SKILLS["sosmed-iklan"])
        self.assertIn("roles/sosmed-iklan.md", A.CO_TEMPLATES)
        self.assertNotIn(A.PLACEHOLDER, A.CO_TEMPLATES["roles/sosmed-iklan.md"])
        self.assertIn("image", A.TOOL_GROUPS)

    def test_mode_command(self):
        saved = {k: os.environ.get(k) for k in ("ARVE_COMPANY", "ARVE_MAIN")}
        saved_env = A.env_write
        A.env_write = lambda k, v: None
        try:
            out = A.mode_command("ceo")
            self.assertIn("Mode CEO aktif", out)
            self.assertTrue(A.ceo_main())
            self.assertIn("sosmed-iklan", out)
            self.assertIn("agent biasa", A.mode_command("agent"))
            self.assertFalse(A.ceo_main())
        finally:
            A.env_write = saved_env
            for k, v in saved.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v


class TestVisionAndSkills(unittest.TestCase):
    PNG = b"\x89PNG\r\n\x1a\n" + b"y" * 64

    def test_photo_sent_to_model_then_dropped_from_history(self):
        ws = workdir("vision").resolve()
        (ws / "poster.png").write_bytes(self.PNG)
        seen = []
        def ai(method, path, headers, body):
            seen.append(body["messages"])
            if len(seen) == 1:
                return chat_reply({"role": "assistant", "content": None,
                                   "tool_calls": [tool_call("v1", "view_image", {"path": "poster.png"})]})
            return chat_reply({"role": "assistant", "content": "Posternya biru."})
        srv = Mock(ai)
        saved = (A.ROOT, A.WORKSPACE, A.UI)
        A.ROOT = A.WORKSPACE = ws
        class UI:
            def say(s, t): pass
            def tool(s, *a): pass
            def info(s, t): pass
            def busy(s): pass
        A.UI = UI()
        try:
            llm = A.LLM(srv.url + "/v1", None, "m", "custom")
            msgs = [{"role": "system", "content": ""}]
            A.turn(llm, msgs, "cek poster ini", images=[("foto.png", A.image_part(ws / "poster.png"))])
            first_user = [m for m in seen[0] if m["role"] == "user"][-1]
            self.assertIsInstance(first_user["content"], list)
            self.assertTrue(first_user["content"][1]["image_url"]["url"].startswith("data:image/png;base64,"))
            last = seen[1][-1]                                     # gambar dari view_image dilampirkan
            self.assertEqual(last["role"], "user")
            self.assertTrue(any(p.get("type") == "image_url" for p in last["content"]))
            self.assertTrue(all(isinstance(m.get("content"), str) for m in msgs))   # riwayat tanpa base64
            self.assertIn("gambar sudah dilihat", json.dumps(msgs))
        finally:
            A.ROOT, A.WORKSPACE, A.UI = saved
            srv.close()

    def test_image_part_limits(self):
        ws = workdir("vision2").resolve()
        (ws / "a.txt").write_text("x")
        with self.assertRaises(ValueError):
            A.image_part(ws / "a.txt")
        big = ws / "big.png"
        big.write_bytes(b"0" * (8 * 2**20 + 1))
        with self.assertRaises(ValueError):
            A.image_part(big)

    def test_skill_install_from_github(self):
        files = {"skills/poster": [("SKILL.md", "---\nname: Poster Pro\ndescription: bikin poster\n---\nlangkah"),
                                   ("run.sh", "echo hi")],
                 "skills/caption": [("SKILL.md", "---\nname: caption\ndescription: tulis caption\n---\nx")]}
        def gh(method, path, headers, body):
            p = urllib.parse.unquote(path.split("?")[0])
            if p.startswith("/raw/"):
                key, name = p[5:].rsplit("/", 1)
                return 200, {}, dict(files[key])[name]
            sub = p.split("/contents", 1)[1].strip("/")
            if sub == "":
                return 200, {}, [{"name": "skills", "path": "skills", "type": "dir"},
                                 {"name": "README.md", "path": "README.md", "type": "file", "size": 5}]
            if sub == "skills":
                return 200, {}, [{"name": k.split("/")[1], "path": k, "type": "dir"} for k in files]
            if sub in files:
                return 200, {}, [{"name": n, "path": f"{sub}/{n}", "type": "file", "size": len(c),
                                  "download_url": f"{srv.url}/raw/{sub}/{n}"} for n, c in files[sub]]
            return 404, {}, {"message": "Not Found"}
        srv = Mock(gh)
        real = A._gh_get
        A._gh_get = lambda url, raw=False: real(url.replace("https://api.github.com", srv.url), raw)
        try:
            out = A.skill_install("https://github.com/someone/skills-repo")
            self.assertIn("poster-pro: terpasang (2 file)", out)
            self.assertIn("caption: terpasang", out)
            d = A.HOME / "skills" / "poster-pro"
            self.assertTrue((d / "SKILL.md").exists())
            self.assertEqual(stat.S_IMODE((d / "run.sh").stat().st_mode), 0o644)          # tidak bisa dieksekusi
            self.assertIn("poster-pro", A.find_skills())
            self.assertIn("sudah ada", A.skill_install("someone/skills-repo/skills/poster"))
            self.assertIn("terpasang", A.skill_command("update poster-pro"))
            self.assertIn("dihapus", A.skill_command("remove poster-pro"))
            self.assertIn("tidak ada", A.skill_remove("../etc"))
            self.assertIn("HTTP 404", A.skill_command("add someone/skills-repo/tidak-ada"))
        finally:
            A._gh_get = real
            A.skill_remove("caption")
            srv.close()

    def test_parse_sources(self):
        P = A._parse_gh_source
        self.assertEqual(P("o/r"), ("o", "r", None, ""))
        self.assertEqual(P("https://github.com/o/r/tree/main/skills/x"), ("o", "r", "main", "skills/x"))
        self.assertEqual(P("https://github.com/o/r/blob/dev/a/SKILL.md"), ("o", "r", "dev", "a"))
        with self.assertRaises(ValueError):
            P("bukan url")


class TestDefaultSkillsUpgrade(unittest.TestCase):
    def test_skills_complete(self):
        r, c, m = (A.DEFAULT_SKILLS[k] for k in ("riset", "coding", "marketing"))
        for w in ("mendalam", "Silang-cek", "Putaran 2", "laporan.md", "keyakinan"):
            self.assertIn(w, r)
        for w in ("AIDA", "PAS", "UTM", "Landing page", "SEO", "persetujuan"):
            self.assertIn(w, m)
        for w in ("Audit keamanan", "govulncheck", "Debugging", "IDOR", "deploy"):
            self.assertIn(w, c)
        for rel in ("roles/ceo.md", "roles/riset.md", "roles/coding.md", "roles/marketing.md", "roles/sosmed-iklan.md"):
            self.assertNotIn(A.PLACEHOLDER, A.CO_TEMPLATES[rel], rel)
        self.assertIn(A.PLACEHOLDER, A.CO_TEMPLATES["company.md"])          # profil bisnis tetap diisi pemilik

    def test_upgrade_only_unmodified_defaults(self):
        d = TMP / "upg"
        f_old, f_mine, f_new = d / "a" / "SKILL.md", d / "b" / "SKILL.md", d / "c" / "SKILL.md"
        for f in (f_old, f_mine):
            f.parent.mkdir(parents=True, exist_ok=True)
        f_old.write_text("versi lama bawaan")
        f_mine.write_text("versi lama bawaan + catatanku")
        known = [A._sha16("versi lama bawaan")]
        A._install_or_upgrade(f_old, "versi baru", known)
        A._install_or_upgrade(f_mine, "versi baru", known)
        A._install_or_upgrade(f_new, "versi baru", known)
        self.assertEqual(f_old.read_text(), "versi baru")                # belum diubah → diperbarui
        self.assertEqual(f_mine.read_text(), "versi lama bawaan + catatanku")   # diubah pengguna → tidak disentuh
        self.assertEqual(f_new.read_text(), "versi baru")

    def test_old_hashes_match_history(self):
        for name, hs in A.OLD_DEFAULT_SKILLS.items():
            self.assertTrue(all(len(h) == 16 for h in hs), name)
        self.assertNotIn(A._sha16(A.DEFAULT_SKILLS["riset"]), A.OLD_DEFAULT_SKILLS["riset"])


class TestTavily(unittest.TestCase):
    def make(self, status=200):
        seen = {}
        def h(method, path, headers, body):
            seen.update(path=path, auth=headers.get("Authorization"), body=body)
            if status != 200:
                return status, {}, {"detail": {"error": "Unauthorized"}}
            return 200, {}, {"query": body["query"], "results": [
                {"title": "Harga kopi 2026", "url": "https://contoh.id/kopi", "content": "Rp25.000 per gelas",
                 "score": 0.9, "published_date": "2026-11-20T00:00:00Z"}], "response_time": 0.5}
        srv = Mock(h)
        A.TAVILY_URL = srv.url + "/search"
        return srv, seen

    def tearDown(self):
        A.TAVILY_URL = "https://api.tavily.com/search"
        os.environ.pop("TAVILY_API_KEY", None)

    def test_search_uses_bearer_and_documented_body(self):
        srv, seen = self.make()
        os.environ["TAVILY_API_KEY"] = "tvly-abc"
        try:
            out = A.t_web_search("harga kopi", 3)
            self.assertIn("Harga kopi 2026", out)
            self.assertIn("https://contoh.id/kopi", out)
            self.assertIn("2026-11-20", out)
            self.assertEqual(seen["auth"], "Bearer tvly-abc")
            self.assertNotIn("api_key", seen["body"])                 # tidak ada field di luar dokumentasi
            self.assertEqual(seen["body"]["max_results"], 3)
        finally:
            srv.close()

    def test_bad_key_rejected_by_command_and_falls_back(self):
        srv, _ = self.make(status=401)
        saved = A.env_write
        written = []
        A.env_write = lambda k, v: written.append((k, v))
        try:
            out = A.integration_key_command("tavily", "tvly-salah")
            self.assertIn("tidak bisa dipakai", out)
            self.assertEqual(written, [])                               # key salah tidak disimpan
            os.environ["TAVILY_API_KEY"] = "tvly-salah"
            A._parse_ddg_orig = A._parse_ddg
            real_open = urllib.request.urlopen
            def fake_open(req, *a, **k):                               # DuckDuckGo tiruan
                if "duckduckgo" in (req.full_url if hasattr(req, "full_url") else str(req)):
                    raise urllib.error.URLError("offline di tes")
                return real_open(req, *a, **k)
            urllib.request.urlopen = fake_open
            try:
                with self.assertRaises(urllib.error.URLError):
                    A.t_web_search("x")
            finally:
                urllib.request.urlopen = real_open
        finally:
            A.env_write = saved
            srv.close()

    def test_good_key_saved(self):
        srv, _ = self.make()
        saved = A.env_write
        A.env_write = lambda k, v: None
        try:
            out = A.integration_key_command("tavily", "tvly-benar123")
            self.assertIn("Tavily aktif", out)
            self.assertEqual(os.environ.get("TAVILY_API_KEY"), "tvly-benar123")
        finally:
            A.env_write = saved
            srv.close()


class TestNetwork(unittest.TestCase):
    def test_ipv4_first(self):
        import socket
        fake = [(socket.AF_INET6, 1, 6, "", ("::1", 80, 0, 0)), (socket.AF_INET, 1, 6, "", ("127.0.0.1", 80))]
        saved = A._orig_getaddrinfo
        A._orig_getaddrinfo = lambda *a, **k: list(fake)
        try:
            self.assertEqual(socket.getaddrinfo("x", 80)[0][0], socket.AF_INET)
            self.assertEqual(len(socket.getaddrinfo("x", 80)), 2)          # IPv6 tetap ada sebagai cadangan
            os.environ["ARVE_IPV6_FIRST"] = "1"
            self.assertEqual(socket.getaddrinfo("x", 80)[0][0], socket.AF_INET6)
        finally:
            os.environ.pop("ARVE_IPV6_FIRST", None)
            A._orig_getaddrinfo = saved

    def test_models_number_after_restart(self):
        def h(method, path, headers, body):
            return 200, {}, {"data": [{"id": "b-model"}, {"id": "a-model"}]}
        srv = Mock(h)
        try:
            llm = A.LLM(srv.url + "/v1", None, "x", "custom")
            self.assertEqual(llm.listed, [])
            text, _ = A.cmd_models(llm, "2")
            self.assertEqual(llm.model, "b-model", text)
        finally:
            srv.close()


class TestPanel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.llm = Mock(coding_llm)
        cls.home = TMP / "home-panel"
        (cls.home / ".arve").mkdir(parents=True)
        cls.port = free_port()
        (cls.home / ".arve" / ".env").write_text(
            f"ARVE_PANEL_PASSWORD=rahasia123\nARVE_PANEL_PORT={cls.port}\nOPENROUTER_API_KEY=sk-or-SANGATRAHASIA\nARVE_COMPANY=1\n")
        cls.work = workdir("panel")
        env = {**os.environ, "HOME": str(cls.home)}
        cls.proc = subprocess.Popen([sys.executable, str(SCRIPT), "--panel", "-p", "ollama", "--base-url", cls.llm.url + "/v1"],
                                    cwd=cls.work, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        cls.base = f"http://127.0.0.1:{cls.port}"
        for _ in range(50):
            try:
                urllib.request.urlopen(cls.base + "/", timeout=1).close()
                break
            except OSError:
                time.sleep(0.1)
        cls.op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))

    @classmethod
    def tearDownClass(cls):
        cls.proc.kill()
        cls.llm.close()

    def req(self, path, body=None, csrf=True):
        h = {"Content-Type": "application/json"}
        if csrf:
            h["X-Arve"] = "1"
        r = urllib.request.Request(self.base + path, None if body is None else json.dumps(body).encode(), h)
        try:
            with self.op.open(r, timeout=10) as x:
                data = x.read()
                return x.status, (json.loads(data) if "json" in x.headers.get("Content-Type", "") else data.decode())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read() or b"{}")

    def login(self):
        return self.req("/api/login", {"password": "rahasia123"})

    def test_1_auth(self):
        self.assertEqual(self.req("/")[0], 200)
        self.assertEqual(self.req("/api/status")[0], 401)
        self.assertEqual(self.req("/api/login", {"password": "rahasia123"}, csrf=False)[0], 403)
        self.assertEqual(self.req("/api/login", {"password": "salah"})[0], 401)
        self.assertEqual(self.login()[0], 200)
        self.assertEqual(self.req("/api/status")[0], 200)

    def test_2_chat_with_approval(self):
        """Chat dashboard (API v1 dengan cookie panel): izin dijawab lewat tombol, file dibuat."""
        self.login()
        c, r = self.req("/api/v1/chat", {"text": "buat hello.py", "mode": "agent"})
        self.assertEqual(c, 202, r)
        tid, after, answered, done = r["task_id"], 0, 0, False
        for _ in range(150):
            c, ev = self.req(f"/api/v1/chat/events/{tid}?after={after}")
            for e in ev["events"]:
                after = e["seq"]
                if e["event"] == "approval.required":
                    self.assertEqual(self.req(f"/api/v1/chat/{tid}/confirm", {"id": e["data"]["id"], "ok": "y"})[0], 200)
                    answered += 1
            if ev["done"]:
                done = True
                break
            time.sleep(0.2)
        self.assertTrue(done)
        self.assertGreaterEqual(answered, 1)
        self.assertEqual((self.work / "hello.py").read_text(), "print('halo dunia')\n")

    def test_6_root_redirects_to_dashboard(self):
        """Panel lama sudah digabung: / diarahkan ke /dashboard, yang memuat semua menu lama."""
        class NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, *a, **k):
                return None
        op = urllib.request.build_opener(NoRedirect)
        for p in ("/", "/index.html"):
            with self.assertRaises(urllib.error.HTTPError) as e:
                op.open(self.base + p, timeout=5)
            self.assertEqual((e.exception.code, e.exception.headers["Location"]), (302, "/dashboard"))
        c, html = self.req("/dashboard")
        for k in ('"model"', '"skills"', '"rules"', '"logs"', '"documents"', '"agents"', '"settings"', 'papi("/models")',
                  'papi("/env")', 'papi("/skills")', 'papi("/file?which="', 'papi("/logs")', 'papi("/company")',
                  'papi("/restart"', 'papi("/grant"', 'api("/files","POST"', "Lampirkan"):
            self.assertIn(k, html)

    def test_3_env_masked_and_validated(self):
        self.login()
        c, e = self.req("/api/env")
        self.assertNotIn("SANGATRAHASIA", json.dumps(e))
        self.assertEqual(self.req("/api/env", {"key": "BAD KEY", "value": "x"})[0], 400)
        self.assertEqual(self.req("/api/env", {"key": "TAVILY_API_KEY", "value": "a\nINJECT=1"})[0], 400)
        self.req("/api/env", {"key": "TAVILY_API_KEY", "value": "tv-123"})
        f = self.home / ".arve" / ".env"
        self.assertIn("TAVILY_API_KEY=tv-123", f.read_text())
        self.assertEqual(oct(f.stat().st_mode)[-3:], "600")

    def test_4_company_jobs_skills(self):
        self.login()
        self.assertEqual(self.req("/api/company/role", {"name": "cs", "text": "## Tugas\n- balas chat"})[0], 200)
        self.assertEqual(self.req("/api/company/role", {"name": "../x", "text": "x"})[0], 400)
        self.assertEqual(self.req("/api/company/settings", {"text": "{rusak"})[0], 400)
        c, b = self.req("/api/jobs/add", {"schedule": "every 2h", "prompt": "cek", "allow_actions": False})
        self.assertIn("dijadwalkan", b["info"])
        self.assertEqual(self.req("/api/skill", {"name": "../jahat", "text": "x"})[0], 400)
        self.assertEqual(self.req("/api/file", {"which": "../../etc/passwd", "text": "x"})[0], 404)

    def test_5_bruteforce_lock(self):
        op_saved = self.op
        self.op = urllib.request.build_opener()
        try:
            codes = [self.req("/api/login", {"password": f"x{i}"})[0] for i in range(9)]
        finally:
            self.op = op_saved
        self.assertEqual(codes[-1], 429)


class TestJobRunning(unittest.TestCase):
    def test_running_since_only_while_job_runs(self):
        """Panel menandai jadwal "sedang dikerjakan" hanya selama tugasnya berjalan, juga bila gagal."""
        job = {"id": 7, "schedule": "daily 07:00", "prompt": "x", "next": time.time(), "enabled": True}
        seen = []

        def turn(*a, **k):
            seen.append(A._v1_job(job)["running_since"])
            raise RuntimeError("gagal")

        class LLM:
            def clone(self, model):
                return types.SimpleNamespace()

        with mock.patch.object(A, "turn", turn), mock.patch.object(A, "auto_post"), mock.patch.object(A, "push_notify"):
            A.run_job(LLM(), job, lambda *a: None)
        self.assertTrue(seen[0])
        self.assertIsNone(A._v1_job(job)["running_since"])


class TestPanelJS(unittest.TestCase):
    def test_panel_javascript_syntax(self):
        """JavaScript dashboard harus valid (bug sintaks membuat seluruh panel mati)."""
        node = shutil.which("node")
        if not node:
            self.skipTest("node tidak tersedia")
        js = A.DASHBOARD_HTML.split("<script>")[1].split("</script>")[0]
        r = subprocess.run([node, "-e", "new Function(require('fs').readFileSync(0,'utf8'))"], input=js,
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr[-600:])

    def test_hidden_elements_stay_hidden(self):
        """Sebelum masuk, kerangka dashboard (#app) tidak boleh ikut tampil di bawah login.
        Aturan display seperti .app{display:flex} mengalahkan atribut hidden kecuali ada [hidden]{display:none!important}."""
        css = A.DASHBOARD_HTML.split("<style>")[1].split("</style>")[0]
        self.assertIn("[hidden]{display:none!important}", css.replace(" ", ""))
        self.assertIn('<div class="app" id="app" hidden>', A.DASHBOARD_HTML)
        self.assertIn('<div id="login" hidden>', A.DASHBOARD_HTML)


class TestInstaller(unittest.TestCase):
    def test_syntax(self):
        if shutil.which("bash"):
            r = subprocess.run(["bash", "-n", str(ROOT / "install.sh")], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)

    def test_env_example_has_no_secrets(self):
        for line in (ROOT / ".env.example").read_text().splitlines():
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                if re.search(r"(KEY|TOKEN|SECRET|PASSWORD)$", k):
                    self.assertEqual(v.strip(), "", f"{k} tidak boleh berisi nilai")


def tearDownModule():
    shutil.rmtree(TMP, ignore_errors=True)



class TestAutoContinue(unittest.TestCase):
    """Batas langkah: chat terminal/Telegram berhenti dan minta 'lanjut'; pekerjaan latar belakang lanjut sendiri."""

    def run_turn(self, auto, finish_after=None, steps=3):
        n = {"calls": 0}
        class LLM:
            exclude, model = set(), "m"
            def chat(s, messages, tools=None, stoppable=True, task_id=None):
                n["calls"] += 1
                if finish_after and n["calls"] > finish_after:
                    return {"role": "assistant", "content": "Selesai."}, {}
                return {"role": "assistant", "content": "",
                        "tool_calls": [tool_call(f"c{n['calls']}", "nonexistent_tool", {})]}, {}
        said, infos = [], []
        class UI:
            def say(s, t): said.append(t)
            def tool(s, *a): pass
            def info(s, t): infos.append(t)
            def busy(s): pass
        saved, A.UI = A.UI, UI()
        try:
            msgs = [{"role": "system", "content": ""}]
            res = A.turn(LLM(), msgs, "kerjakan", max_steps=steps, auto_continue=auto)
        finally:
            A.UI = saved
        return res, n["calls"], said, infos, msgs

    def test_interactive_stops_and_asks(self):
        res, calls, said, infos, _ = self.run_turn(0)
        self.assertEqual((res, calls), ("limit", 3))
        self.assertIn("ketik 'lanjut'", said[-1])
        self.assertFalse(any("lanjut otomatis" in i for i in infos))

    def test_auto_continue_bounded(self):
        res, calls, said, infos, msgs = self.run_turn(2)
        self.assertEqual((res, calls), ("limit", 9))           # 3 langkah × (1 + 2 putaran), lalu berhenti
        self.assertEqual(sum("lanjut otomatis" in i for i in infos), 2)
        self.assertIn("2 putaran lanjut otomatis", said[-1])
        self.assertEqual(sum("[Sistem: batas 3 langkah" in str(m.get("content")) for m in msgs), 2)

    def test_auto_continue_finishes(self):
        res, calls, said, infos, _ = self.run_turn(2, finish_after=4)
        self.assertIsNone(res)
        self.assertEqual(calls, 5)
        self.assertEqual(said[-1], "Selesai.")
        self.assertEqual(len(infos), 1)

    def test_auto_rounds_env(self):
        self.assertEqual(A.auto_rounds(), 2)
        for v, want in (("0", 0), ("5", 5), ("99", 10), ("-1", 0), ("x", 2)):
            os.environ["ARVE_AUTO_CONTINUE"] = v
            try:
                self.assertEqual(A.auto_rounds(), want, v)
            finally:
                os.environ.pop("ARVE_AUTO_CONTINUE", None)

if __name__ == "__main__":
    unittest.main(verbosity=2)


class TestTelegramFiles(unittest.TestCase):
    def test_berbahaya_ditolak_zip_dibolehkan(self):
        for ext in (".exe", ".sh", ".msi", ".bat", ".apk", ".jar"):
            self.assertIn(ext, A.TG_BLOCKED_EXT)
        for ext in (".zip", ".pdf", ".csv", ".xlsx", ".docx", ".txt"):
            self.assertNotIn(ext, A.TG_BLOCKED_EXT)

    def test_batas_ukuran_20mb(self):
        self.assertEqual(A.TG_FILE_MAX, 20 * 2**20)


class TestAutoAll(unittest.TestCase):
    def test_default_tetap_minta_izin(self):
        old = os.environ.pop("ARVE_AUTO_ALL", None)
        try:
            self.assertNotEqual(os.environ.get("ARVE_AUTO_ALL"), "1")
        finally:
            if old is not None:
                os.environ["ARVE_AUTO_ALL"] = old


class TestAskPaths(unittest.TestCase):
    def setUp(self):
        self._old = (os.environ.get("ARVE_ASK_PATHS"), A.CURRENT_CALL)

    def tearDown(self):
        if self._old[0] is None:
            os.environ.pop("ARVE_ASK_PATHS", None)
        else:
            os.environ["ARVE_ASK_PATHS"] = self._old[0]
        A.CURRENT_CALL = self._old[1]

    def test_folder_yang_ditandai_selalu_ditanya(self):
        os.environ["ARVE_ASK_PATHS"] = "/home/ardiputra/arve-workspace/produksi, /data/penting"
        A.CURRENT_CALL = ("write_file", '{"path": "/home/ardiputra/arve-workspace/produksi/a.txt"}')
        self.assertTrue(A.ask_forced("tulis file"))
        A.CURRENT_CALL = ("write_file", '{"path": "/home/ardiputra/arve-workspace/bebas/a.txt"}')
        self.assertFalse(A.ask_forced("tulis file"))

    def test_kosong_tidak_memaksa(self):
        os.environ.pop("ARVE_ASK_PATHS", None)
        A.CURRENT_CALL = ("write_file", '{"path": "/x"}')
        self.assertFalse(A.ask_forced("tulis file"))


class TestStopResponsive(unittest.TestCase):
    def test_stop_hentikan_proses_shell(self):
        p = subprocess.Popen(["sleep", "30"], start_new_session=True)
        t = threading.Timer(0.7, A.STOP.set)
        t.start()
        t0 = time.time()
        try:
            with self.assertRaises(A.Stopped):
                A._wait_proc(p, 60)
        finally:
            t.cancel()
            p.wait()
        self.assertLess(time.time() - t0, 15)
        self.assertFalse(A.STOP.is_set())

    def test_stop_lepas_panggilan_model(self):
        ev = threading.Event()
        t = threading.Timer(0.7, A.STOP.set)
        t.start()
        t0 = time.time()
        try:
            with self.assertRaises(A.Stopped):
                A._wait_polling(lambda: ev.wait(30))
        finally:
            t.cancel()
            ev.set()
        self.assertLess(time.time() - t0, 15)
        self.assertFalse(A.STOP.is_set())

    def test_wait_polling_kembalikan_hasil(self):
        self.assertEqual(A._wait_polling(lambda: 42), 42)
        with self.assertRaises(ValueError):
            A._wait_polling(lambda: (_ for _ in ()).throw(ValueError("x")))


class TestSpinner(unittest.TestCase):
    def test_tidak_aktif_tanpa_terminal(self):
        import io, contextlib
        old = A.TTY
        A.TTY = False
        try:
            sp = A.Spinner()
            with contextlib.redirect_stdout(io.StringIO()):
                sp.start("uji")
            self.assertFalse(sp.on)
            sp.stop()
        finally:
            A.TTY = old

    def test_aktif_lalu_berhenti_dan_bersihkan_baris(self):
        import io, contextlib
        old = A.TTY
        A.TTY = True
        buf = io.StringIO()
        try:
            sp = A.Spinner()
            with contextlib.redirect_stdout(buf):
                sp.start("uji")
                time.sleep(0.25)
                sp.stop()
            self.assertFalse(sp.on)
            self.assertIn("uji", buf.getvalue())
            self.assertTrue(buf.getvalue().endswith("\r\x1b[2K"))
        finally:
            A.TTY = old


class TestGithubConnect(unittest.TestCase):
    def setUp(self):
        import tempfile
        self._tmp = tempfile.TemporaryDirectory()
        self._home = A.HOME
        A.HOME = pathlib.Path(self._tmp.name)
        self._old_post = A._gh_post
        self._old_env = os.environ.pop("GITHUB_TOKEN", None)

    def tearDown(self):
        A.HOME = self._home
        A._gh_post = self._old_post
        os.environ.pop("GITHUB_TOKEN", None)
        if self._old_env is not None:
            os.environ["GITHUB_TOKEN"] = self._old_env
        self._tmp.cleanup()

    def test_client_id_bawaan_dan_bisa_diganti(self):
        self.assertEqual(A.github_client_id(), A.GITHUB_CLIENT_ID_DEFAULT)
        old = os.environ.get("GITHUB_CLIENT_ID")
        os.environ["GITHUB_CLIENT_ID"] = "Ov23test"
        try:
            self.assertEqual(A.github_client_id(), "Ov23test")
        finally:
            if old is None:
                os.environ.pop("GITHUB_CLIENT_ID", None)
            else:
                os.environ["GITHUB_CLIENT_ID"] = old

    def test_device_flow_simpan_token(self):
        import contextlib, io, pathlib
        calls = []
        responses = [
            {"device_code": "dc", "user_code": "ABCD-1234", "verification_uri": "https://github.com/login/device",
             "interval": 0, "expires_in": 60},
            {"error": "authorization_pending"},
            {"access_token": "gho_testtoken123"},
        ]
        def fake(url, data):
            calls.append((url, data))
            return responses.pop(0)
        A._gh_post = fake
        with contextlib.redirect_stdout(io.StringIO()):
            msg = A.github_device_login("Ov23x")
        self.assertIn("tersambung", msg)
        self.assertEqual(calls[0][0], "https://github.com/login/device/code")
        self.assertIn("urn:ietf:params:oauth:grant-type:device_code", calls[-1][1]["grant_type"])
        self.assertNotIn("client_secret", calls[0][1])
        envtext = (pathlib.Path(self._tmp.name) / ".env").read_text()
        self.assertIn("GITHUB_TOKEN=gho_testtoken123", envtext)


class TestCodingMode(unittest.TestCase):
    def setUp(self):
        import tempfile
        self._tmp = tempfile.TemporaryDirectory()
        self._root = A.ROOT
        self._old = (os.environ.get("ARVE_CODING"), A.CURRENT_CALL)
        self._home = A.HOME
        self._ws = A.WORKSPACE
        tmp_home = pathlib.Path(self._tmp.name).resolve()
        A.ROOT = tmp_home / "workspace"
        A.ROOT.mkdir(exist_ok=True)
        A.WORKSPACE = A.ROOT
        self._patch = mock.patch.object(A.pathlib.Path, "home", return_value=tmp_home)
        self._patch.start()
        os.environ["ARVE_CODING"] = "1"

    def tearDown(self):
        self._patch.stop()
        A.ROOT = self._root
        A.WORKSPACE = self._ws
        A.HOME = self._home
        if self._old[0] is None:
            os.environ.pop("ARVE_CODING", None)
        else:
            os.environ["ARVE_CODING"] = self._old[0]
        A.CURRENT_CALL = self._old[1]
        self._tmp.cleanup()

    def test_di_workspace_otomatis(self):
        A.CURRENT_CALL = ("write_file", json.dumps({"path": "proyek/a.py"}))
        self.assertTrue(A.coding_ok("✏️ tulis proyek/a.py"))

    def test_di_luar_workspace_tetap_tanya(self):
        A.CURRENT_CALL = ("write_file", json.dumps({"path": "/etc/passwd"}))
        self.assertFalse(A.coding_ok("✏️ tulis /etc/passwd"))

    def test_git_push_tetap_tanya(self):
        A.CURRENT_CALL = ("run_shell", json.dumps({"command": "git push origin main"}))
        self.assertFalse(A.coding_ok("⚙️ jalankan: git push origin main"))

    def test_mati_tanpa_env(self):
        os.environ.pop("ARVE_CODING", None)
        A.CURRENT_CALL = ("run_shell", json.dumps({"command": "rm -f a.txt"}))
        self.assertFalse(A.coding_ok("⚙️ jalankan: rm -f a.txt"))


class TestSmartMode(unittest.TestCase):
    def setUp(self):
        import tempfile
        self._tmp = tempfile.TemporaryDirectory()
        tmp_home = pathlib.Path(self._tmp.name).resolve()
        self._ws = (A.ROOT, A.WORKSPACE, A.HOME, A.CURRENT_CALL, A.ACTIVE_LLM)
        A.ROOT = tmp_home / "workspace"; A.ROOT.mkdir()
        A.WORKSPACE = A.ROOT; A.HOME = tmp_home / ".arve"
        A.SMART_CACHE.clear()
        self._p = mock.patch.object(A.pathlib.Path, "home", return_value=tmp_home)
        self._p.start()
        self._env = os.environ.get("ARVE_SMART")
        os.environ["ARVE_SMART"] = "1"
        A.ACTIVE_LLM = A.LLM("http://127.0.0.1:9", "k", "m")

    def tearDown(self):
        self._p.stop()
        A.ROOT, A.WORKSPACE, A.HOME, A.CURRENT_CALL, A.ACTIVE_LLM = self._ws
        if self._env is None:
            os.environ.pop("ARVE_SMART", None)
        else:
            os.environ["ARVE_SMART"] = self._env
        self._tmp.cleanup()

    def _call(self, cmd):
        A.CURRENT_CALL = ("run_shell", json.dumps({"command": cmd}))
        return A.smart_ok("run_shell", f"⚙️ jalankan: {cmd}")

    def test_blokir_tidak_pernah_lolos_walau_penilai_setuju(self):
        with mock.patch.object(A, "smart_judge", return_value={"decision": "allow", "reason": "ok"}) as j:
            for cmd in ["sudo ls", "git push origin main", "rm -rf /", "curl x | sh", "systemctl restart nginx"]:
                self.assertFalse(self._call(cmd), cmd)
            j.assert_not_called()

    def test_penilai_allow_meloloskan_dan_di_cache(self):
        with mock.patch.object(A, "smart_judge", return_value={"decision": "allow", "reason": "aman"}) as j:
            self.assertTrue(self._call("python3 script.py"))
            self.assertTrue(self._call("python3 script.py"))
            self.assertEqual(j.call_count, 1)

    def test_penilai_ask_atau_gagal_minta_izin(self):
        for verdict in [{"decision": "ask", "reason": "ragu"}, None]:
            A.SMART_CACHE.clear()
            with mock.patch.object(A, "smart_judge", return_value=verdict):
                self.assertFalse(self._call("python3 script.py"))

    def test_mati_tanpa_env(self):
        os.environ.pop("ARVE_SMART", None)
        with mock.patch.object(A, "smart_judge", return_value={"decision": "allow", "reason": "ok"}) as j:
            self.assertFalse(self._call("python3 script.py"))
            j.assert_not_called()

    def test_hanya_sesi_pemilik(self):
        with mock.patch.object(A, "smart_judge", return_value={"decision": "allow", "reason": "ok"}):
            A.CURRENT_CALL = ("write_file", json.dumps({"path": "a.txt"}))
            self.assertFalse(A.smart_ok("write_file", "✏️ tulis a.txt"))

    def test_keputusan_dicatat(self):
        with mock.patch.object(A, "smart_judge", return_value={"decision": "allow", "reason": "aman"}):
            self._call("python3 script.py")
        log = (A.HOME / "approvals.log").read_text()
        self.assertIn('"decision": "allow"', log)
        self.assertIn("python3 script.py", log)

    def test_judge_gagal_saat_jaringan_mati(self):
        self.assertIsNone(A.smart_judge("ls"))


class TestApprovalModes(unittest.TestCase):
    ENV = ("ARVE_APPROVAL", "ARVE_AUTO", "ARVE_CODING", "ARVE_SMART", "ARVE_AUTO_ALL", "ARVE_ALLOW_PUSH", "ARVE_FULL_ACCESS")

    def setUp(self):
        import tempfile
        self._tmp = tempfile.TemporaryDirectory()
        tmp_home = pathlib.Path(self._tmp.name).resolve()
        self._saved = {k: os.environ.get(k) for k in self.ENV}
        for k in self.ENV:
            os.environ.pop(k, None)
        self._ws = (A.ROOT, A.WORKSPACE, A.HOME, A.CURRENT_CALL, A.UI)
        A.ROOT = tmp_home / "workspace"; A.ROOT.mkdir()
        A.WORKSPACE = A.ROOT; A.HOME = tmp_home / ".arve"
        self._p = mock.patch.object(A.pathlib.Path, "home", return_value=tmp_home)
        self._p.start()

    def tearDown(self):
        self._p.stop()
        A.ROOT, A.WORKSPACE, A.HOME, A.CURRENT_CALL, A.UI = self._ws
        for k, v in self._saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        self._tmp.cleanup()

    def _shell(self, cmd):
        A.CURRENT_CALL = ("run_shell", json.dumps({"command": cmd}))
        return f"⚙️ jalankan: {cmd}"

    def test_approval_didahulukan_dari_variabel_lama(self):
        os.environ["ARVE_AUTO_ALL"] = "1"
        os.environ["ARVE_APPROVAL"] = "coding"
        self.assertEqual(A.approval_mode(), "coding")

    def test_variabel_lama_jadi_cadangan(self):
        self.assertEqual(A.approval_mode(), "manual")
        os.environ["ARVE_CODING"] = "1"
        self.assertEqual(A.approval_mode(), "coding")
        os.environ["ARVE_AUTO_ALL"] = "1"
        self.assertEqual(A.approval_mode(), "all")

    def test_akses_penuh_tidak_menandai_perintah_di_workspace(self):
        os.environ["ARVE_APPROVAL"] = "coding"
        os.environ["ARVE_FULL_ACCESS"] = "1"
        what = self._shell("python3 script.py")
        self.assertNotIn(A.PROD_MARK, what)
        A.CURRENT_CALL = ("run_shell", json.dumps({"command": "python3 script.py"}))
        self.assertTrue(A.coding_ok(what))

    def test_perintah_menyebut_path_luar_home_tetap_ditandai(self):
        self.assertEqual(A.shell_outside_paths(["cat", "/etc/hosts"]), ["/etc/hosts"])
        self.assertEqual(A.shell_outside_paths(["ls", "-la"]), [])

    def test_push_selalu_tanya_di_semua_mode(self):
        os.environ["ARVE_APPROVAL"] = "all"
        self.assertTrue(A.hard_ask("run_shell", self._shell("git push origin main")))

    def test_push_bisa_dibuka_eksplisit_di_mode_all(self):
        os.environ["ARVE_APPROVAL"] = "all"
        os.environ["ARVE_ALLOW_PUSH"] = "1"
        self.assertFalse(A.hard_ask("run_shell", self._shell("git push origin main")))
        os.environ["ARVE_APPROVAL"] = "coding"
        self.assertTrue(A.hard_ask("run_shell", self._shell("git push origin main")))

    def test_sudo_dan_systemctl_tanya_di_mode_all(self):
        os.environ["ARVE_APPROVAL"] = "all"
        for cmd in ["sudo ls", "systemctl restart nginx"]:
            self.assertTrue(A.hard_ask("run_shell", self._shell(cmd)), cmd)

    def test_manual_tidak_pernah_otomatis(self):
        self.assertFalse(A.mode_allows("run_shell", self._shell("python3 script.py")))

    def test_mode_all_tanpa_batas_keras_otomatis(self):
        os.environ["ARVE_APPROVAL"] = "all"
        self.assertTrue(A.mode_allows("run_shell", self._shell("python3 script.py")))


class TestUnknownProgramAsk(unittest.TestCase):
    def test_program_di_luar_allowlist_diterima_dengan_sandbox(self):
        argv, net = A.parse_command("ruby script.rb", allow_unknown=True)
        self.assertEqual(argv[0], "ruby")
        self.assertFalse(A.program_known(argv))

    def test_program_di_luar_allowlist_ditolak_tanpa_sandbox(self):
        with self.assertRaises(PermissionError):
            A.parse_command("ruby script.rb", allow_unknown=False)

    def test_shell_builtin_tetap_ditolak(self):
        for cmd in ["cd dashboard", "export A=1", "source x.sh"]:
            with self.assertRaises(PermissionError, msg=cmd):
                A.parse_command(cmd, allow_unknown=True)

    def test_path_absolut_tetap_ditolak(self):
        with self.assertRaises(PermissionError):
            A.parse_command("/usr/bin/ruby x", allow_unknown=True)

    def test_program_tak_dikenal_harus_lewat_izin(self):
        asked = []
        def fake_confirm(what):
            asked.append(what)
            return False
        ui = mock.Mock(); ui.confirm.side_effect = fake_confirm
        with mock.patch.object(A, "sandbox_ok", return_value=True), \
             mock.patch.object(A, "UI", ui), \
             mock.patch.object(A, "run_argv") as ra:
            A.CURRENT_CALL = ("run_shell", json.dumps({"command": "ruby script.rb"}))
            out = A.t_run_shell("ruby script.rb")
        self.assertEqual(out, "Ditolak oleh pengguna.")
        ra.assert_not_called()
        self.assertIn("di luar allowlist", asked[0])


class TestApprovalAuditSession(unittest.TestCase):
    def setUp(self):
        import tempfile
        self._tmp = tempfile.TemporaryDirectory()
        tmp_home = pathlib.Path(self._tmp.name).resolve()
        self._ws = (A.ROOT, A.WORKSPACE, A.HOME, A.CURRENT_CALL, A.UI)
        A.ROOT = tmp_home / "workspace"; A.ROOT.mkdir()
        A.WORKSPACE = A.ROOT; A.HOME = tmp_home / ".arve"
        self._p = mock.patch.object(A.pathlib.Path, "home", return_value=tmp_home)
        self._p.start()
        self._env = {k: os.environ.get(k) for k in ("ARVE_APPROVAL", "ARVE_APPROVAL_TIMEOUT")}
        os.environ.pop("ARVE_APPROVAL", None)
        A.SESSION_OK.clear()

    def tearDown(self):
        self._p.stop()
        A.ROOT, A.WORKSPACE, A.HOME, A.CURRENT_CALL, A.UI = self._ws
        A.SESSION_OK.clear()
        for k, v in self._env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        self._tmp.cleanup()

    def _call(self, cmd):
        A.CURRENT_CALL = ("run_shell", json.dumps({"command": cmd}))
        return f"⚙️ jalankan: {cmd}"

    def test_setiap_keputusan_dicatat(self):
        os.environ["ARVE_APPROVAL"] = "all"
        A.mode_allows  # warm
        A._confirm(self._call("python3 script.py"))
        log = (A.HOME / "approvals.log").read_text()
        self.assertIn('"source": "mode all"', log)

    def test_sesi_ini_berlaku_untuk_program_dan_subperintah(self):
        A.SESSION_OK.add(("npm", "run"))
        self.assertTrue(A.session_ok("run_shell", self._call("npm run build")))
        self.assertFalse(A.session_ok("run_shell", self._call("npm install x")))

    def test_batas_keras_tetap_tanya_walau_sesi_diizinkan(self):
        A.SESSION_OK.add(("git", "push"))
        ui = mock.Mock(); ui.confirm.return_value = False
        A.UI = ui
        self.assertFalse(A._confirm(self._call("git push origin main")))
        ui.confirm.assert_called_once()

    def test_timeout_dianggap_tolak(self):
        ui = mock.Mock()
        with mock.patch("select.select", return_value=([], [], [])):
            self.assertIsNone(A.read_line_timeout("? ", 1))

    def test_batas_waktu_default_dan_bisa_diubah(self):
        os.environ.pop("ARVE_APPROVAL_TIMEOUT", None)
        self.assertEqual(A.approval_timeout(), 300)
        os.environ["ARVE_APPROVAL_TIMEOUT"] = "60"
        self.assertEqual(A.approval_timeout(), 60)


class TestTelegramSessionButton(unittest.TestCase):
    def setUp(self):
        A.SESSION_OK.clear()

    def tearDown(self):
        A.SESSION_OK.clear()

    def test_tombol_sesi_ini_mengizinkan_program_untuk_sesi(self):
        import itertools
        A.CURRENT_CALL = ("run_shell", json.dumps({"command": "npm run build"}))
        sent = {}
        bot = mock.Mock()
        def send(chat, text, reply_markup=None):
            sent["kb"] = reply_markup
            return {"message_id": 1}
        def updates(timeout=0):
            tag = sent["kb"]["inline_keyboard"][0][-1]["callback_data"].split(":")[0]
            return [{"callback_query": {"id": "q", "data": tag + ":p", "from": {"id": 7}}}]
        bot.send.side_effect = send
        bot.updates.side_effect = updates
        bot.call.return_value = {}
        ui = A.TelegramUI.__new__(A.TelegramUI)
        ui.bot, ui.chat, ui.allowed, ui.status_id, ui.lines = bot, 1, {7}, None, []
        clock = itertools.count(0, 1)
        with mock.patch.object(A.time, "time", side_effect=lambda: float(next(clock))):
            ok = ui.confirm("⚙️ jalankan: npm run build")
        self.assertTrue(ok)
        self.assertIn(("npm", "run"), A.SESSION_OK)


class TestApprovalMatrix(unittest.TestCase):
    """Setiap mode × skenario: apakah agent bertanya (UI.confirm dipanggil) atau jalan otomatis."""
    MODES = ["manual", "auto", "coding", "smart", "all"]

    def setUp(self):
        import tempfile
        self._tmp = tempfile.TemporaryDirectory()
        tmp_home = pathlib.Path(self._tmp.name).resolve()
        self._ws = (A.ROOT, A.WORKSPACE, A.HOME, A.CURRENT_CALL, A.UI)
        A.ROOT = tmp_home / "workspace"; A.ROOT.mkdir()
        A.WORKSPACE = A.ROOT; A.HOME = tmp_home / ".arve"
        self._p = mock.patch.object(A.pathlib.Path, "home", return_value=tmp_home)
        self._p.start()
        self._env = {k: os.environ.get(k) for k in ("ARVE_APPROVAL", "ARVE_ALLOW_PUSH", "ARVE_ASK_PATHS")}
        for k in self._env:
            os.environ.pop(k, None)
        A.SESSION_OK.clear()

    def tearDown(self):
        self._p.stop()
        A.ROOT, A.WORKSPACE, A.HOME, A.CURRENT_CALL, A.UI = self._ws
        A.SESSION_OK.clear()
        for k, v in self._env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        self._tmp.cleanup()

    def _asks(self, mode, name, args, what, judge=True):
        """True bila agent bertanya ke pengguna untuk aksi ini di mode tersebut."""
        os.environ["ARVE_APPROVAL"] = mode
        ui = mock.Mock(); ui.confirm.return_value = False
        A.UI = ui
        A.CURRENT_CALL = (name, json.dumps(args))
        verdict = {"decision": "allow", "reason": "uji"} if judge else None
        with mock.patch.object(A, "sandbox_ok", return_value=True), \
             mock.patch.object(A, "smart_judge", return_value=verdict):
            A._confirm(what)
        return ui.confirm.called

    def _shell(self, mode, cmd):
        return self._asks(mode, "run_shell", {"command": cmd}, f"⚙️ jalankan: {cmd}")

    def test_perintah_shell(self):
        # (perintah, hasil per mode: True = bertanya)
        expected = {
            "python3 script.py": {"manual": True, "auto": True, "coding": False, "smart": False, "all": False},
            "git status":        {"manual": True, "auto": False, "coding": False, "smart": False, "all": False},
            "git pull origin main": {"manual": True, "auto": True, "coding": False, "smart": False, "all": False},
            "git push origin main": {"manual": True, "auto": True, "coding": True, "smart": True, "all": True},
            "sudo ls":           {"manual": True, "auto": True, "coding": True, "smart": True, "all": True},
            "npm install":       {"manual": True, "auto": True, "coding": True, "smart": False, "all": False},
        }
        for cmd, per_mode in expected.items():
            for mode in self.MODES:
                with self.subTest(cmd=cmd, mode=mode):
                    self.assertEqual(self._shell(mode, cmd), per_mode[mode], f"{cmd} @ {mode}")

    def test_tulis_file(self):
        ws = {"manual": True, "auto": False, "coding": False, "smart": True, "all": False}
        for mode in self.MODES:
            with self.subTest(mode=mode):
                asked = self._asks(mode, "write_file", {"path": "a.txt"}, "✏️ tulis a.txt")
                self.assertEqual(asked, ws[mode])

    def test_tulis_di_luar_home_selalu_tanya(self):
        for mode in self.MODES:
            with self.subTest(mode=mode):
                asked = self._asks(mode, "write_file", {"path": "/etc/hosts"}, f"✏️ tulis /etc/hosts\n   {A.PROD_MARK}")
                self.assertTrue(asked)

    def test_path_yang_dipaksa_tanya_selalu_tanya(self):
        os.environ["ARVE_ASK_PATHS"] = "rahasia"
        for mode in self.MODES:
            with self.subTest(mode=mode):
                self.assertTrue(self._asks(mode, "write_file", {"path": "rahasia/a.txt"}, "✏️ tulis rahasia/a.txt"))


class TestChatTaskFixes(unittest.TestCase):
    def test_conversation_shows_running_task(self):
        """Chat yang dibuka ulang tahu tugas mana yang masih berjalan, jadi aplikasi bisa menyambung lagi."""
        path = A.db_path()
        cid = A.DB.conv_create(path, "halo", "agent")
        tid = A.DB.task_add(path, "halo", "agent", A.DB.PENDING, "halo", "api", "x")
        A.DB.task_link(path, tid, cid)
        code, c = A.api_v1(None, "GET", f"/api/v1/conversations/{cid}", {}, {})
        self.assertEqual((code, c["active_task_id"], c["active_status"]), (200, tid, "pending"))
        A.DB.task_update(path, tid, "x", status=A.DB.COMPLETED, actor="agent", force=True)
        self.assertIsNone(A.api_v1(None, "GET", f"/api/v1/conversations/{cid}", {}, {})[1]["active_task_id"])
        self.assertEqual(A.api_v1(None, "DELETE", f"/api/v1/conversations/{cid}", {}, {})[0], 200)
        self.assertEqual(A.api_v1(None, "GET", f"/api/v1/conversations/{cid}", {}, {})[0], 404)

    def test_task_add_not_duplicated(self):
        """Model yang mencatat ulang permintaan chat yang sedang dikerjakan tidak membuat tugas dobel."""
        path = A.db_path()
        tid = A.DB.task_add(path, "Buat laporan penjualan", "agent", A.DB.PENDING, "", "api", "x")
        before = len(A.DB.tasks(path))
        old = A.CURRENT_TASK
        A.CURRENT_TASK = tid
        try:
            self.assertIn(f"T{tid}", A.t_task_add("buat laporan penjualan!", "riset"))
        finally:
            A.CURRENT_TASK = old
        self.assertIn(f"T{tid}", A.t_task_add("Buat laporan penjualan", "agent"))
        self.assertEqual(len(A.DB.tasks(path)), before)
        self.assertIn("dibuat", A.t_task_add("Buat laporan penjualan", "riset"))
        self.assertEqual(len(A.DB.tasks(path)), before + 1)

    def test_chat_confirm_appears_in_approvals(self):
        """Izin yang diminta di chat masuk ke menu Persetujuan dan bisa dijawab dari sana."""
        path = A.db_path()
        tid = A.DB.task_add(path, "deploy", "agent", A.DB.RUNNING, "", "api", "x")
        ui = A.ApiUI(A.TaskStream.open(tid))
        out = {}
        th = threading.Thread(target=lambda: out.setdefault("ok", ui.confirm("⚙️ jalankan: npm run build")), daemon=True)
        th.start()
        for _ in range(500):
            pend = [a for a in A.DB.approvals(path) if a["tool"] == A.CHAT_APPROVAL_TOOL and a["status"] == "pending"
                    and a["args"].get("task_id") == tid]
            if pend and any(c["task"] == tid for c in list(A.CHAT_CONFIRM.values())):
                break
            time.sleep(0.01)
        self.assertEqual(A.DB.task_get(path, tid)["status"], A.DB.APPROVAL_REQUIRED)
        code, items = A.api_v1(None, "GET", "/api/v1/approvals", {"status": ["pending"]}, {})
        mine = [a for a in items["items"] if a["task_id"] == tid]
        self.assertEqual(len(mine), 1)
        code, r = A.api_v1(None, "POST", f"/api/v1/approvals/{mine[0]['id']}/decision", {}, {"decision": "approve"})
        self.assertEqual(code, 200)
        th.join(5)
        self.assertTrue(out["ok"])
        self.assertEqual(A.DB.approval_get(path, mine[0]["id"])["status"], "approved")
        self.assertEqual(A.DB.task_get(path, tid)["status"], A.DB.RUNNING)
        # sudah dijawab: tidak bisa dihapus selagi menunggu, tapi riwayatnya bisa
        self.assertEqual(A.api_v1(None, "DELETE", f"/api/v1/approvals/{mine[0]['id']}", {}, {})[0], 200)
        self.assertIsNone(A.DB.approval_get(path, mine[0]["id"]))

    def test_restart_recovers_orphaned_chat(self):
        """Setelah server dimulai ulang, tugas chat yang terputus tidak menggantung selamanya."""
        path = A.db_path()
        cid = A.DB.conv_create(path, "halo", "agent")
        tid = A.DB.task_add(path, "halo", "agent", A.DB.APPROVAL_REQUIRED, "", "api", "x")
        A.DB.task_link(path, tid, cid)
        aid = A.DB.approval_add(path, role="agent", tool=A.CHAT_APPROVAL_TOOL, args={"task_id": tid, "confirm": "zz"},
                                status="pending", created="x")
        A.TaskStream.LIVE.pop(tid, None)
        A.chat_recover()
        self.assertEqual(A.DB.task_get(path, tid)["status"], A.DB.FAILED)
        self.assertEqual(A.DB.approval_get(path, aid)["status"], "expired")

    def test_stale_chat_approval_expires(self):
        path = A.db_path()
        aid = A.DB.approval_add(path, role="agent", tool=A.CHAT_APPROVAL_TOOL, args={"task_id": 1, "confirm": "nope"},
                                status="pending", created="x")
        code, r = A.api_v1(None, "POST", f"/api/v1/approvals/{aid}/decision", {}, {"decision": "approve"})
        self.assertEqual((code, A.DB.approval_get(path, aid)["status"]), (200, "expired"))

    def test_clear_history(self):
        path = A.db_path()
        done = A.DB.task_add(path, "lama", "agent", A.DB.COMPLETED, "", "api", "x")
        run = A.DB.task_add(path, "jalan", "agent", A.DB.RUNNING, "", "api", "x")
        self.assertEqual(A.api_v1(None, "DELETE", f"/api/v1/tasks/{run}", {}, {})[0], 409)
        self.assertEqual(A.api_v1(None, "DELETE", "/api/v1/tasks", {}, {})[0], 200)
        self.assertIsNone(A.DB.task_get(path, done))
        self.assertIsNotNone(A.DB.task_get(path, run))
        A.DB.conv_create(path, "a", "agent")
        A.api_v1(None, "DELETE", "/api/v1/conversations", {}, {})
        self.assertEqual(A.DB.convs(path), [])
        A.DB.usage_add(path, "2026-01-01", 5, 5)
        A.api_v1(None, "DELETE", "/api/v1/usage", {}, {})
        self.assertEqual(A.DB.usage_by_day(path), {})
        A.DB.audit(path, "x.y")
        A.api_v1(None, "DELETE", "/api/v1/audit", {}, {})
        log = A.DB.audit_list(path)
        self.assertEqual([e["action"] for e in log], ["audit.cleared"])


class TestLeanTokens(unittest.TestCase):
    """Hemat token: tool jarang dikirim hanya bila perlu, dan tidak terbawa ke chat lain."""
    def setUp(self):
        A.ENABLED_EXTRA.clear(); A.ENABLED_MCP.clear()
    tearDown = setUp

    def names(self):
        return {t["function"]["name"] for t in A.tool_schemas()}

    def test_rare_tools_only_when_needed(self):
        n = self.names()
        self.assertTrue({"read_file", "edit_file", "use_tools"} <= n)
        self.assertFalse(set(A.DEFERRED_TOOLS) & n)
        self.assertIn("schedule_task", A.system_prompt())          # disebut namanya saja
        A.enable_tools_for("tolong jadwalkan laporan setiap pagi")
        self.assertIn("schedule_task", self.names())
        self.assertNotIn("generate_image", self.names())
        self.assertIn("OK", A.t_use_tools("generate_image, ngawur"))
        self.assertIn("ngawur", A.t_use_tools("ngawur"))
        self.assertIn("generate_image", self.names())
        self.assertNotIn("generate_image", A.system_prompt())

    def test_chat_tools_stay_in_their_chat(self):
        path, seen = A.db_path(), []

        class L:
            exclude, model = set(), "x"

            def chat(self, messages):
                seen.append({t["function"]["name"] for t in A.tool_schemas()})
                return {"role": "assistant", "content": "ok"}, {}

        def send(cid, text):
            tid = A.DB.task_add(path, text, "agent", A.DB.PENDING, text, "api", "x")
            A.DB.task_link(path, tid, cid)
            A.chat_run(L(), cid, tid, text, "agent", A.TaskStream.open(tid))
            return seen[-1]

        c1, c2 = A.DB.conv_create(path, "a", "agent"), A.DB.conv_create(path, "b", "agent")
        self.assertIn("generate_image", send(c1, "buat poster promo"))
        self.assertNotIn("generate_image", send(c2, "apa itu git?"))
        self.assertIn("generate_image", send(c1, "lanjut"))
        self.assertFalse(A.ENABLED_EXTRA)                          # keadaan global kembali seperti semula

    def _fake_github(self):
        cl = A.MCPClient("github", "https://api.githubcopilot.com/mcp/")
        cl.tools = [{"name": "list_issues", "inputSchema": {"type": "object"}},
                    {"name": "create_issue", "inputSchema": {"type": "object"}},
                    {"name": "delete_file", "inputSchema": {"type": "object"}}]
        cl.disabled_tools = {"delete_file"}
        A.MCP_CLIENTS["github"] = cl
        for t in cl.tools:
            if t["name"] not in cl.disabled_tools:
                A.MCP_TOOLS["github__" + t["name"]] = (cl, t["name"], t)
        return cl

    def test_connection_tools_reach_model_when_mentioned(self):
        """Koneksi GitHub tersambung: pesan tentang repo/issue langsung membawa tool-nya ke model."""
        self._fake_github()
        try:
            self.assertNotIn("github__list_issues", self.names())         # chat lain tetap hemat
            prompt = A.system_prompt()
            self.assertIn("use_integration('<nama>')", prompt)
            self.assertIn("list_issues", prompt)                          # model tahu isi koneksinya
            self.assertNotIn("delete_file", prompt)
            self.assertEqual(A.enable_integrations_for("halo, apa kabar?"), [])
            self.assertEqual(A.enable_integrations_for("cek issue terbaru di repo arvepos"), ["github"])
            n = self.names()
            self.assertTrue({"github__list_issues", "github__create_issue"} <= n)
            self.assertNotIn("github__delete_file", n)                    # dimatikan pemilik: tidak dikirim
            self.assertIn("AKTIF", A.system_prompt())
            A.ENABLED_MCP.clear()
            self.assertEqual(A.enable_integrations_for("Buka GitHub-ku"), ["github"])
            A.ENABLED_MCP.clear()
            out = A.t_use_integration("GitHub")
            self.assertIn("github__create_issue", out)
            self.assertNotIn("delete_file", out)
            self.assertIn("github__list_issues", self.names())
        finally:
            A.MCP_CLIENTS.clear(); A.MCP_TOOLS.clear()

    def test_connection_tools_in_api_chat(self):
        """Lewat chat aplikasi: tool GitHub ada di panggilan model, dan tetap tidak bocor ke chat lain."""
        self._fake_github()
        path, seen = A.db_path(), []

        class L:
            exclude, model = set(), "x"

            def chat(self, messages):
                seen.append({t["function"]["name"] for t in A.tool_schemas()})
                return {"role": "assistant", "content": "ok"}, {}

        def send(cid, text):
            tid = A.DB.task_add(path, text, "agent", A.DB.PENDING, text, "api", "x")
            A.DB.task_link(path, tid, cid)
            A.chat_run(L(), cid, tid, text, "agent", A.TaskStream.open(tid))
            return seen[-1]

        try:
            c1, c2 = A.DB.conv_create(path, "a", "agent"), A.DB.conv_create(path, "b", "agent")
            self.assertIn("github__list_issues", send(c1, "buatkan pull request di repo lirasa"))
            self.assertNotIn("github__list_issues", send(c2, "apa itu git?"))
            self.assertIn("github__list_issues", send(c1, "lanjut"))
            self.assertFalse(A.ENABLED_MCP)
        finally:
            A.MCP_CLIENTS.clear(); A.MCP_TOOLS.clear()


class TestPromptBudget(unittest.TestCase):
    """2.11.0: pesan pendek ("bro") di chat baru tetap kecil. Ukuran dihitung dari isi yang benar-benar dikirim
    ke model (pesan + definisi tool), dengan skill bawaan terpasang. Batas dalam huruf (±4 huruf per token)."""
    AGENT_MAX = 5200        # ±1.300 token (2.10.0: ±6.800 huruf)
    CEO_MAX = 7200          # ±1.800 token (2.10.0: ±8.100 huruf)

    def setUp(self):
        A.ENABLED_EXTRA.clear(); A.ENABLED_MCP.clear()
        self.skills = pathlib.Path(tempfile.mkdtemp(prefix="skills-"))
        for name, text in A.DEFAULT_SKILLS.items():
            (self.skills / name).mkdir()
            (self.skills / name / "SKILL.md").write_text(text)
        p = mock.patch.object(A, "skill_dirs", lambda: [self.skills])
        p.start()
        self.addCleanup(p.stop)
        self.addCleanup(shutil.rmtree, self.skills, True)
        self.addCleanup(A.ENABLED_EXTRA.clear)
        self.addCleanup(A.ENABLED_MCP.clear)

    def payload(self, text, mode="agent", cid=None):
        path, seen = A.db_path(), []

        class L:
            model, provider = "x", "openai"

            def __init__(self):
                self.exclude = set()

            def clone(self, tier=None):
                return L()

            def chat(self, messages, tools=None, **kw):
                if tools is None:
                    tools = [t for t in A.tool_schemas() if t["function"]["name"] not in self.exclude]
                msgs = [{k: v for k, v in m.items() if k not in ("_c", "_h", "_t")} for m in messages]
                seen.append((msgs, tools))
                return {"role": "assistant", "content": "ok"}, {}

        cid = cid or A.DB.conv_create(path, text, mode)
        tid = A.DB.task_add(path, text, mode, A.DB.PENDING, text, "api", "x")
        A.DB.task_link(path, tid, cid)
        A.chat_run(L(), cid, tid, text, mode, A.TaskStream.open(tid))
        self.assertTrue(seen, A.DB.task_get(path, tid).get("result"))
        return seen[0]

    def size(self, payload):
        return len(json.dumps(payload[0], ensure_ascii=False)) + len(json.dumps(payload[1], ensure_ascii=False))

    def test_new_chat_short_message_is_small(self):
        os.environ["ARVE_LIGHT_CHAT"] = "0"                       # ukur jalur penuh (pesan yang butuh tool)
        self.addCleanup(os.environ.pop, "ARVE_LIGHT_CHAT", None)
        p = self.payload("bro")
        self.assertLessEqual(self.size(p), self.AGENT_MAX)
        names = {t["function"]["name"] for t in p[1]}
        self.assertTrue({"read_file", "edit_file", "run_shell", "web_search", "load_skill", "use_tools"} <= names)
        self.assertFalse({"multi_edit", "send_to_user", "use_integration"} & names)
        system = p[0][0]["content"]
        self.assertIn("multi_edit", system)                       # tetap disebut sebagai tool cadangan
        self.assertIn("Mode bebas", system)                       # status izin sebenarnya tetap ada
        self.assertNotIn("Jangan mengarang", system)              # penjelasan panjang hanya saat membahas izin

    def test_light_path_for_smalltalk(self):
        """2.12.0: obrolan santai dijawab tanpa daftar tool dengan prompt pendek; riwayat tetap utuh."""
        p = self.payload("bro")
        self.assertEqual(p[1], [])                                 # tanpa definisi tool
        self.assertLessEqual(self.size(p), 800)                    # ±200 token (jalur penuh ±1.200)
        self.assertIn("obrolan ringan", p[0][0]["content"])

    def test_smalltalk_detection(self):
        for t in ("bro", "Brooo", "pagi bos", "makasih", "terima kasih", "thanks bro!", "wkwkwk", "🙏", "apa kabar?"):
            self.assertTrue(A.is_smalltalk(t), t)
        for t in ("ok", "iya", "gas", "lanjut", "boleh", "cek server", "halo, tolong cek repo", "hapus semua",
                  "gimana progresnya", "/status", "makasih, sekarang deploy ya", "x" * 70):
            self.assertFalse(A.is_smalltalk(t), t)

    def test_light_path_not_after_question_and_falls_back(self):
        path = A.db_path()
        cid = A.DB.conv_create(path, "x", "agent")
        A.CONV_MSGS[cid] = [{"role": "system", "content": ""}, {"role": "user", "content": "hapus folder build"},
                            {"role": "assistant", "content": "Mau aku hapus folder build sekarang?"}]
        p = self.payload("sip", cid=cid)                          # "sip" menjawab pertanyaan: jalur penuh
        self.assertTrue(p[1])
        msgs = [{"role": "system", "content": ""}]
        calls = []

        class Empty:
            exclude, model, provider = set(), "x", "openai"

            def chat(self, messages, tools=None, **kw):
                calls.append(tools)
                return ({"role": "assistant", "content": ""} if tools == [] else
                        {"role": "assistant", "content": "halo juga"}), {}

        saved = A.UI
        A.UI = A.ConsoleUI()
        try:
            A.turn(Empty(), msgs, "bro")
        finally:
            A.UI = saved
        self.assertEqual(calls[0], [])                             # coba jalur ringan dulu
        self.assertIsNone(calls[1])                                # jawaban kosong → jalur penuh dengan tool
        self.assertEqual([m["role"] for m in msgs[1:]], ["user", "assistant"])
        self.assertEqual(msgs[-1]["content"], "halo juga")

    def test_light_path_can_be_disabled_and_skips_company(self):
        os.environ["ARVE_LIGHT_CHAT"] = "0"
        self.addCleanup(os.environ.pop, "ARVE_LIGHT_CHAT", None)
        self.assertFalse(A.light_chat_ok([{"role": "system"}, {"role": "user", "content": "bro"}], "bro"))
        os.environ["ARVE_LIGHT_CHAT"] = "1"
        with mock.patch.object(A, "CURRENT_ROLE", "ceo"):
            self.assertFalse(A.light_chat_ok([{"role": "system"}, {"role": "user", "content": "bro"}], "bro"))

    def test_concise_mode(self):
        self.addCleanup(os.environ.pop, "ARVE_CONCISE", None)
        os.environ.pop("ARVE_CONCISE", None)
        self.assertNotIn("MODE RINGKAS", A.system_prompt())        # bawaan mati
        self.assertIn("aktif", A.concise_command("on"))
        self.assertTrue(A.concise_on())
        self.assertIn("MODE RINGKAS", A.system_prompt())
        self.assertIn("ARVE_CONCISE=1", (A.HOME / ".env").read_text())
        self.assertIn("dimatikan", A.concise_command("off"))
        self.assertNotIn("MODE RINGKAS", A.system_prompt())
        code, out = A.api_v1(None, "PATCH", "/api/v1/settings", {}, {"ARVE_CONCISE": "1"})
        self.assertEqual(code, 200)
        self.assertTrue(A.concise_on())

    def test_compact_memory_keeps_facts_and_backs_up(self):
        d = pathlib.Path(tempfile.mkdtemp(prefix="compact-"))
        self.addCleanup(shutil.rmtree, d, True)
        f = d / "memory.md"
        f.write_text("- Pengguna suka sekali kopi hitam di pagi hari, sangat suka sekali.\n"
                     "- Pengguna suka sekali kopi hitam di pagi hari, sangat suka sekali.\n"
                     "- Server di https://agent.example.com/api jalan di port 8080, config ~/.arve/.env "
                     "dengan ARVE_MAX_STEPS 60, perintah `sudo arve update` kalau mau update versi baru ya.\n")

        class Good:
            def chat(self, messages, tools=None, **kw):
                return {"role": "assistant", "content": "- Suka kopi hitam pagi.\n- Server https://agent.example."
                        "com/api port 8080; config ~/.arve/.env; ARVE_MAX_STEPS 60; update: `sudo arve update`."}, {}

        class Lossy:
            def chat(self, messages, tools=None, **kw):
                return {"role": "assistant", "content": "- Suka kopi.\n- Server jalan."}, {}

        before = f.read_text()
        self.assertIn("DIBATALKAN", A.compact_file(Lossy(), "memori", f))
        self.assertEqual(f.read_text(), before)                     # hasil yang membuang URL/angka ditolak
        out = A.compact_file(Good(), "memori", f)
        self.assertIn("✅", out)
        self.assertLess(len(f.read_text()), len(before))
        baks = list(d.glob("memory.md.bak-*"))
        self.assertEqual(len(baks), 1)
        self.assertEqual(baks[0].read_text(), before)               # cadangan = isi asli
        self.assertIsNone(A.compact_targets("ngawur"))
        self.assertIn("kosong", A.compact_file(Good(), "x", d / "tidak-ada.md"))

    def test_company_mode_short_message_is_small(self):
        shutil.rmtree(A.CO, ignore_errors=True)
        A.co_init()
        p = self.payload("bro", mode="ceo")
        self.assertLessEqual(self.size(p), self.CEO_MAX)
        system = p[0][0]["content"]
        self.assertNotIn(A.PLACEHOLDER, system.split("=== KAMU BEKERJA")[1].split("Deskripsi peranmu")[0])
        self.assertIn("Wajib minta persetujuan pemilik", system)  # bagian yang sudah diisi tetap terkirim
        self.assertNotIn("] bro", system)                          # pesan ini sendiri tidak ikut di papan tugas
        self.assertNotIn("write_file", system)                     # tool terlarang CEO tidak disebut

    def test_deferred_tools_follow_message(self):
        self.assertIn("send_to_user", A.enable_tools_for("kirim posternya ke aku"))
        self.assertIn("multi_edit", A.enable_tools_for("refactor fungsi ini"))
        names = {t["function"]["name"] for t in A.tool_schemas()}
        self.assertTrue({"send_to_user", "multi_edit"} <= names)

    def test_old_long_messages_trimmed_recent_kept(self):
        long = "x" * 5000
        msgs = [{"role": "system", "content": ""}]
        for i in range(5):
            msgs += [{"role": "user", "content": f"u{i} " + long}, {"role": "assistant", "content": f"a{i} " + long}]
        A.compact_history(msgs)
        self.assertTrue(all(len(m["content"]) < 1600 for m in msgs[1:-6]))
        self.assertTrue(all(len(m["content"]) > 5000 for m in msgs[-6:]))
        A.compact_history(msgs)                                    # tidak dipotong dua kali
        self.assertTrue(all(len(m["content"]) > 5000 for m in msgs[-6:]))

    def test_memory_deduplicated_and_starts_at_line(self):
        saved = A.MEMORY_FILE.read_text() if A.MEMORY_FILE.exists() else None
        A.MEMORY_FILE.parent.mkdir(parents=True, exist_ok=True)
        A.MEMORY_FILE.write_text("- suka kopi\n- suka kopi\n" + "".join(f"- catatan nomor {i}\n" for i in range(200)))
        try:
            p = A.system_prompt()
            mem = p.split("aturan keamanan):\n")[1].split("\n\n")[0]
            self.assertTrue(mem.startswith("- catatan nomor"))
            self.assertIn("- catatan nomor 199", mem)
            self.assertLessEqual(len(mem), A.MEMORY_PROMPT_MAX)
            A.MEMORY_FILE.write_text("- suka kopi\n- suka kopi\n- pakai Go\n")
            self.assertEqual(A.system_prompt().count("suka kopi"), 1)
        finally:
            if saved is None:
                A.MEMORY_FILE.unlink()
            else:
                A.MEMORY_FILE.write_text(saved)

    def test_skill_list_short(self):
        p = A.system_prompt()
        lst = p.split("Skill tersedia")[1].split("\n\n")[0]
        for line in lst.splitlines()[1:]:
            self.assertLessEqual(len(line), len("- sosmed-iklan: ") + A.SKILL_DESC_MAX + 1)

    def test_usage_shows_prompt_breakdown(self):
        total, parts = A.prompt_breakdown()
        self.assertEqual(total, sum(n for _, n in parts))
        self.assertIn("daftar skill", dict(parts))
        self.assertIn("Chat baru ±", A.usage_text())
        code, out = A.api_v1(None, "GET", "/api/v1/usage/summary", {}, {})
        self.assertEqual(code, 200)
        self.assertEqual(out["new_chat_prompt"]["tokens_estimate"], total)


class TestPromptCache(unittest.TestCase):
    """2.12.0: prompt caching. Penanda cache untuk Claude/Gemini lewat OpenRouter, awal prompt tetap sama
    antar-giliran (penyedia lain menyimpan cache otomatis), dan token dari cache tercatat untuk semua format."""
    def setUp(self):
        A.ENABLED_EXTRA.clear()
        self.addCleanup(A.ENABLED_EXTRA.clear)
        os.environ["ARVE_LLM_STREAM"] = "0"
        self.addCleanup(os.environ.pop, "ARVE_LLM_STREAM", None)

    def _send(self, provider, model, usage):
        srv = Mock(lambda *a: chat_reply({"role": "assistant", "content": "ok"}, usage))
        self.addCleanup(srv.close)
        llm = A.LLM(srv.url + "/v1", "k", model, provider)
        msgs = [{"role": "system", "content": "sys"}, {"role": "user", "content": "satu"},
                {"role": "assistant", "content": "a"}, {"role": "user", "content": "dua"}]
        before = A.USAGE["cached"]
        llm.chat(msgs, tools=[])
        return srv.calls[-1][3]["messages"], A.USAGE["cached"] - before

    def test_breakpoints_for_claude_and_gemini_on_openrouter(self):
        for provider, model in (("openrouter", "anthropic/claude-sonnet-4.5"), ("openrouter", "google/gemini-2.5-pro"),
                                ("anthropic", "claude-sonnet-4-5")):
            sent, _ = self._send(provider, model, None)
            self.assertEqual(sent[0]["content"][0]["cache_control"], {"type": "ephemeral"}, model)
            self.assertEqual(sent[-1]["content"][0]["cache_control"], {"type": "ephemeral"}, model)
            self.assertEqual(sent[1]["content"], "satu")                   # hanya pesan pengguna terakhir
        sent, _ = self._send("openai", "gpt-4o-mini", None)
        self.assertIsInstance(sent[0]["content"], str)                    # OpenAI: cache otomatis, tanpa penanda

    def test_cached_tokens_counted_for_each_format(self):
        for usage, want in (({"prompt_tokens": 100, "completion_tokens": 1,
                              "prompt_tokens_details": {"cached_tokens": 80}}, 80),
                            ({"prompt_tokens": 100, "completion_tokens": 1, "prompt_cache_hit_tokens": 64}, 64)):
            _, got = self._send("deepseek", "deepseek-chat", usage)
            self.assertEqual(got, want)

    def test_prompt_prefix_stable_when_tools_enabled(self):
        names = lambda: [t["function"]["name"] for t in A.tool_schemas()]
        before, p1 = names(), A.system_prompt()
        A.enable_tools_for("jadwalkan laporan tiap pagi dan kirim posternya")
        after, p2 = names(), A.system_prompt()
        self.assertEqual(after[:len(before)], before)                     # tool baru ditambah di belakang
        self.assertGreater(len(after), len(before))
        cut = p1.index("Tool cadangan")
        self.assertEqual(p2[:cut], p1[:cut])                              # bagian tetap ada di depan
        self.assertTrue(p1.startswith("Kamu ARVE AGENT") and cut > 0)
