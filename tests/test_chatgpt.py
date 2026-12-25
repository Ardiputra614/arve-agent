"""Sign in with ChatGPT: login, pembaruan token, dan terjemahan ke Responses API, dengan server tiruan."""
import contextlib
import json
import os
import pathlib
import stat
import sys
import threading
import time
import unittest
import urllib.parse
import urllib.request
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from test_arve import A, Mock, free_port  # noqa: E402

C = A.CHATGPT
MSGS = [{"role": "system", "content": "aturan"}, {"role": "user", "content": "halo"}]


def sse(*events):
    return 200, {"Content-Type": "text/event-stream"}, "".join(f"data: {json.dumps(e)}\n\n" for e in events)


DONE = {"type": "response.completed", "response": {"usage": {"input_tokens": 7, "output_tokens": 3,
                                                            "input_tokens_details": {"cached_tokens": 4}}}}


class Base(unittest.TestCase):
    def setUp(self):
        A.CHATGPT_FILE.unlink(missing_ok=True)
        self.addCleanup(lambda: A.CHATGPT_FILE.unlink(missing_ok=True))
        self.reply = lambda body: sse({"type": "response.output_text.delta", "delta": "dari ChatGPT"}, DONE)
        self.forms, self.refused = [], set()
        self.server = Mock(self.handle)
        self.addCleanup(self.server.close)
        url = self.server.url
        for name, value in (("API", url + "/v1"), ("TOKEN_URL", url + "/token"),
                            ("DISCOVERY_URL", url + "/discovery")):
            patch = mock.patch.object(C, name, value)
            patch.start()
            self.addCleanup(patch.stop)

    def handle(self, method, path, headers, body):
        if path == "/token":
            form = dict(urllib.parse.parse_qsl(body))
            self.forms.append(form)
            n = len(self.forms)
            return 200, {}, {"access_token": f"akses-{n}", "refresh_token": f"segar-{n}", "expires_in": 3600,
                             "scope": C.SCOPE}
        if path == "/discovery":
            return 200, {}, {"revocation_endpoint": self.server.url + "/revoke"}
        if path == "/revoke":
            self.forms.append(dict(urllib.parse.parse_qsl(body)))
            return 200, {}, {}
        if headers.get("Authorization", "")[7:] in self.refused:
            return 401, {}, {"error": {"code": "invalid_token"}}
        if path == "/v1/models":
            return 200, {}, {"models": [{"slug": "model-utama", "visibility": "list"},
                                        {"slug": "tersembunyi", "visibility": "hide"},
                                        {"slug": "model-kecil", "visibility": "list"}]}
        return self.reply(body)

    def sign_in(self, **over):
        C.save(A.CHATGPT_FILE, {"host_id": "urn:uuid:x", "client_id": "oaiapp_1", "refresh_token": "segar-0",
                                "access_token": "akses-0", "expires_at": int(time.time()) + 3600, **over})

    def llm(self):
        return A.LLM(C.API, None, "model-utama", "chatgpt")


class TestLogin(Base):
    def test_login_through_loopback_saves_protected_token(self):
        port, seen = free_port(), []

        def browser(url):
            q = dict(urllib.parse.parse_qsl(urllib.parse.urlparse(url).query))
            seen.append(q)
            cb = q["redirect_uri"] + "?" + urllib.parse.urlencode(
                {"code": "kode", "state": q["state"], "client_id": "oaiapp_baru"})
            with contextlib.suppress(OSError):
                urllib.request.urlopen(cb, timeout=10).read()

        def out(line):
            if line.startswith(C.AUTH_URL):
                threading.Thread(target=browser, args=(line,), daemon=True).start()

        read, write = os.pipe()
        self.addCleanup(os.close, write)
        with os.fdopen(read) as stdin, mock.patch.object(sys, "stdin", stdin):
            C.login(A.CHATGPT_FILE, out=out, port=port, timeout=20)
        data = C.load(A.CHATGPT_FILE)
        self.assertEqual((data["client_id"], data["refresh_token"]), ("oaiapp_baru", "segar-1"))
        self.assertEqual(stat.S_IMODE(A.CHATGPT_FILE.stat().st_mode), 0o600)
        self.assertEqual(seen[0]["client_id"], "dynamic_agent_client")
        self.assertEqual(seen[0]["ext_agent_host_id"], data["host_id"])
        self.assertEqual(self.forms[0]["grant_type"], "authorization_code")
        self.assertEqual(self.forms[0]["client_id"], "oaiapp_baru")

    def test_pasted_address_must_match_this_attempt(self):
        attempt = C.start(A.CHATGPT_FILE)
        with self.assertRaises(ValueError):
            C.read_callback("http://127.0.0.1:1455/auth/callback?code=a&state=lain&client_id=oaiapp_1", attempt)
        good = f"http://127.0.0.1:1455/auth/callback?code=a&state={attempt['state']}&client_id=oaiapp_1"
        self.assertEqual(C.read_callback(good, attempt), ("a", "oaiapp_1"))

    def test_expired_token_is_renewed_once_and_rotated(self):
        self.sign_in(expires_at=0)
        self.assertEqual(C.access_token(A.CHATGPT_FILE), "akses-1")
        self.assertEqual(C.access_token(A.CHATGPT_FILE), "akses-1")
        self.assertEqual(len(self.forms), 1)
        self.assertEqual(self.forms[0]["refresh_token"], "segar-0")
        self.assertEqual(C.load(A.CHATGPT_FILE)["refresh_token"], "segar-1")

    def test_logout_revokes_and_removes_token(self):
        self.sign_in()
        C.logout(A.CHATGPT_FILE)
        self.assertEqual(self.forms[-1]["token"], "segar-0")
        self.assertFalse(C.signed_in(A.CHATGPT_FILE))
        self.assertEqual(C.load(A.CHATGPT_FILE)["client_id"], "oaiapp_1")


class TestChat(Base):
    def test_answer_usage_and_namespaced_tools(self):
        self.sign_in()
        msg, usage = self.llm().chat(MSGS)
        self.assertEqual(msg["content"], "dari ChatGPT")
        self.assertEqual((usage["prompt_tokens"], usage["completion_tokens"]), (7, 3))
        method, path, headers, body = self.server.calls[-1]
        self.assertEqual((path, headers["Authorization"]), ("/v1/responses", "Bearer akses-0"))
        self.assertEqual((body["instructions"], body["store"], body["stream"]), ("aturan", False, True))
        self.assertEqual(body["input"], [{"role": "user", "content": "halo"}])
        self.assertEqual([t["type"] for t in body["tools"]], ["namespace"])
        self.assertIn("read_file", [f["name"] for f in body["tools"][0]["tools"]])

    def test_tool_call_round_trip(self):
        self.sign_in()
        self.reply = lambda body: sse({"type": "response.output_item.done", "item": {
            "type": "function_call", "call_id": "c1", "namespace": "arve", "name": "read_file",
            "arguments": '{"path": "a"}'}}, DONE)
        msg, _ = self.llm().chat(MSGS)
        self.assertEqual(msg["tool_calls"][0]["function"], {"name": "read_file", "arguments": '{"path": "a"}'})
        self.llm().chat(MSGS + [msg, {"role": "tool", "tool_call_id": "c1", "content": "isi"}])
        sent = self.server.calls[-1][3]["input"]
        self.assertEqual(sent[1], {"type": "function_call", "call_id": "c1", "namespace": "arve",
                                   "name": "read_file", "arguments": '{"path": "a"}'})
        self.assertEqual(sent[2], {"type": "function_call_output", "call_id": "c1", "output": "isi"})

    def test_rejected_token_is_renewed(self):
        self.sign_in()
        self.refused.add("akses-0")
        self.assertEqual(self.llm().chat(MSGS)[0]["content"], "dari ChatGPT")
        self.assertEqual(C.load(A.CHATGPT_FILE)["access_token"], "akses-1")

    def test_usage_limit_is_reported(self):
        self.sign_in()
        self.reply = lambda body: sse({"type": "response.failed", "response": {"error": {
            "code": "subscription_sharing_usage_limit_exceeded", "message": "limit"}}})
        with self.assertRaisesRegex(RuntimeError, "Kuota paket ChatGPT"):
            self.llm().chat(MSGS)

    def test_cut_stream_is_not_an_answer(self):
        self.sign_in()
        self.reply = lambda body: sse({"type": "response.output_text.delta", "delta": "separuh"})
        llm = self.llm()
        llm.retries = 1
        with self.assertRaises(RuntimeError):
            llm.chat(MSGS)

    def test_models_in_given_order_and_combo_fallback(self):
        self.sign_in()
        self.assertEqual(self.llm().models(), ["model-utama", "model-kecil"])
        self.assertEqual(A.member_llm("chatgpt:model-kecil").model, "model-kecil")
        C.logout(A.CHATGPT_FILE)
        with self.assertRaisesRegex(RuntimeError, "arve chatgpt login"):
            A.member_llm("chatgpt:model-kecil")


if __name__ == "__main__":
    unittest.main()
