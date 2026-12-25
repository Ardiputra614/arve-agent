"""Izin jadwal dari panel, hemat token Claude, dan jawaban yang tampil sambil ditulis."""
import http.server
import json
import os
import pathlib
import sys
import threading
import time
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from test_arve import A, Mock, chat_reply  # noqa: E402


class TestOwnerSchedule(unittest.TestCase):
    """Menambah jadwal dari panel/aplikasi tidak boleh membuat agent di thread lain berhenti bertanya."""

    def setUp(self):
        jobs, saved_auto = A.load_jobs(), A.AUTO_YES
        A.save_jobs([])
        A.AUTO_YES = False
        self.addCleanup(A.save_jobs, jobs)
        self.addCleanup(setattr, A, "AUTO_YES", saved_auto)

    def test_two_requests_at_once_never_turn_on_auto_yes(self):
        seen, save = [], A.save_jobs
        gate = threading.Barrier(2, timeout=10)

        def slow_save(jobs):
            seen.append(A.AUTO_YES)
            time.sleep(0.05)
            save(jobs)

        def add(fn):
            gate.wait()
            fn()

        body = {"schedule": "every 1h", "prompt": "cek"}
        reqs = [lambda: A.api_v1(None, "POST", "/api/v1/workflows", {}, dict(body), actor="tes"),
                lambda: A.panel_api(None, "POST", "/api/jobs/add", {}, dict(body))]
        with mock.patch.object(A, "save_jobs", slow_save):
            threads = [threading.Thread(target=add, args=(fn,)) for fn in reqs]
            for t in threads:
                t.start()
            for t in threads:
                t.join(10)
        self.assertEqual(seen, [False, False])
        self.assertFalse(A.AUTO_YES)
        self.assertEqual(sorted(j["id"] for j in A.load_jobs()), [1, 2])      # tidak saling menimpa

    def test_agent_still_asks_before_scheduling(self):
        class No:
            asked = 0

            def confirm(self, what):
                No.asked += 1
                return False

        with mock.patch.object(A, "UI", No()):
            self.assertEqual(A.t_schedule_task("every 1h", "cek"), "Ditolak oleh pengguna.")
        self.assertEqual((No.asked, A.load_jobs()), (1, []))


class TestClaudeCache(unittest.TestCase):
    def test_automatic_breakpoint_only_for_claude_on_openrouter(self):
        os.environ["ARVE_LLM_STREAM"] = "0"
        self.addCleanup(os.environ.pop, "ARVE_LLM_STREAM", None)
        srv = Mock(lambda *a: chat_reply({"role": "assistant", "content": "ok"}))
        self.addCleanup(srv.close)
        for provider, model, want in (("openrouter", "anthropic/claude-sonnet-4.5", True),
                                      ("openrouter", "google/gemini-2.5-pro", False),
                                      ("anthropic", "claude-sonnet-4-5", False),
                                      ("openai", "gpt-4o-mini", False)):
            llm = A.LLM(srv.url + "/v1", "k", model, provider)
            llm.chat([{"role": "system", "content": "s"}, {"role": "user", "content": "u"}], tools=[])
            self.assertEqual("cache_control" in srv.calls[-1][3], want, (provider, model))

    def test_old_tool_results_are_trimmed_in_batches(self):
        msgs = [{"role": "system", "content": "s"}]
        msgs += [{"role": "tool", "tool_call_id": str(i), "content": "x" * 1000} for i in range(30)]
        size = sum(len(json.dumps(m)) for m in msgs)
        with mock.patch.object(A, "CTX_CHARS", size - 100):
            A.trim_context(msgs)
            trimmed = [len(m["content"]) < 1000 for m in msgs[1:]]
            self.assertEqual(trimmed, [True] * 18 + [False] * 12)             # 12 terakhir utuh
            msgs.append({"role": "tool", "tool_call_id": "baru", "content": "x" * 1000})
            before = [m["content"] for m in msgs]
            with mock.patch.object(A, "CTX_CHARS", sum(len(json.dumps(m)) for m in msgs) - 100):
                A.trim_context(msgs)                                          # baru 1 yang lewat: ditunda
        self.assertEqual([m["content"] for m in msgs], before)


def sse(text):
    return f"data: {json.dumps({'choices': [{'delta': {'content': text}}]})}\n\n".encode()


class Stream:
    """Penyedia AI tiruan yang mengirim jawaban sepotong-sepotong (chunked)."""

    def __init__(self, pieces, pause=0.0, cut=False):
        outer = self
        self.finished, self.requests = threading.Event(), 0

        class H(http.server.BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *a):
                pass

            def do_POST(self):
                self.rfile.read(int(self.headers["Content-Length"]))
                outer.requests += 1
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Transfer-Encoding", "chunked")
                self.end_headers()
                try:
                    for data in [sse(p) for p in pieces] + ([] if cut else [b"data: [DONE]\n\n"]):
                        self.wfile.write(b"%x\r\n%s\r\n" % (len(data), data))
                        self.wfile.flush()
                        time.sleep(pause)
                    if not cut:
                        outer.finished.set()
                        self.wfile.write(b"0\r\n\r\n")
                except OSError:
                    pass
                self.close_connection = True

        self.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.srv.server_port}/v1"
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def close(self):
        self.srv.shutdown()
        self.srv.server_close()


class TestLiveAnswer(unittest.TestCase):
    def llm(self, *a, **k):
        srv = Stream(*a, **k)
        self.addCleanup(srv.close)
        return srv, A.LLM(srv.url, "k", "m", "ollama")

    def test_text_arrives_before_the_answer_is_finished(self):
        srv, llm = self.llm(["Halo ", "apa ", "kabar"], pause=0.4)
        seen = []
        msg, _ = llm.chat([{"role": "system", "content": "s"}], tools=[],
                          on_delta=lambda t: seen.append((t, srv.finished.is_set())))
        self.assertEqual(msg["content"], "Halo apa kabar")
        self.assertEqual(seen[0], ("Halo ", False))

    def test_cut_off_stream_is_an_error_not_an_answer(self):
        srv, llm = self.llm(["setengah "], cut=True)
        llm.retries = 2
        with mock.patch.object(A.time, "sleep"), self.assertRaises(RuntimeError):
            llm.chat([{"role": "system", "content": "s"}], tools=[], on_delta=lambda t: None)
        self.assertEqual(srv.requests, 2)

    def test_stop_ends_the_live_text(self):
        srv, llm = self.llm(["a"] * 20, pause=0.2)
        seen = []

        def show(text):
            seen.append(text)
            A.STOP.set()

        self.addCleanup(A.STOP.clear)
        with self.assertRaises(A.Stopped):
            llm.chat([{"role": "system", "content": "s"}], tools=[], on_delta=show)
        time.sleep(1.0)
        self.assertEqual(seen, ["a"])                 # tidak ada teks susulan setelah dihentikan

    def test_app_stream_keeps_only_the_newest_partial(self):
        s = A.TaskStream(1)
        ui = A.ApiUI(s)
        s.emit("task.status", status="running")
        ui.delta("Ha")
        ui.delta("Halo")
        self.assertEqual([e["data"]["text"] for e in s.events[1:]], ["Halo"])
        ui.say("Halo juga")
        self.assertEqual([(e["seq"], e["data"].get("text")) for e in s.events], [(1, None), (4, "Halo juga")])
        self.assertEqual([e["seq"] for e in s.wait(3, 0)[0]], [4])

    def test_a_turn_streams_to_the_app(self):
        _, llm = self.llm(["Jawaban ", "panjang"], pause=0.4)
        s = A.TaskStream(2)
        msgs = [{"role": "system", "content": ""}]
        kinds, emit = [], s.emit

        def record(kind, **data):
            kinds.append((kind, data.get("partial", False)))
            emit(kind, **data)

        with mock.patch.object(A, "UI", A.ApiUI(s)), mock.patch.object(s, "emit", record):
            A.turn(llm, msgs, "tolong jelaskan sesuatu")
        self.assertIn(("assistant.delta", True), kinds)
        self.assertIn(("assistant.delta", False), kinds)
        self.assertEqual(msgs[-1]["content"], "Jawaban panjang")


if __name__ == "__main__":
    unittest.main()
