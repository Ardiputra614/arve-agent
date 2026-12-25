"""Kendali mesin agent: emergency stop dan batas token bulanan."""
import json
import os
import pathlib
import sys
import time
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from test_arve import A, Mock, chat_reply  # noqa: E402


class TestEmergencyStop(unittest.TestCase):
    def tearDown(self):
        A.emergency_set(False, "tes")
        A.STOP.clear()

    def test_blocks_model_tools_jobs_and_approvals(self):
        srv = Mock(lambda *a: chat_reply({"role": "assistant", "content": "halo"}))
        try:
            llm = A.LLM(srv.url + "/v1", "k", "m", "ollama")
            self.assertEqual(llm.chat([{"role": "system", "content": "s"}])[0]["content"], "halo")
            self.assertIn("AKTIF", A.emergency_command("server aneh", "tes"))
            self.assertTrue(A.STOP.is_set())
            A.STOP.clear()
            with self.assertRaises(A.EmergencyStopped):
                llm.chat([{"role": "system", "content": "s"}])
            with self.assertRaises(A.Stopped):
                A._check_stop()
            self.assertEqual(len(srv.calls), 1)                   # model tidak dipanggil lagi
        finally:
            srv.close()
        A.CO.mkdir(parents=True, exist_ok=True)
        aid = A.approval_create("tes", "write_file", json.dumps({"path": "x.txt", "content": "x"}), "x")
        self.assertIn("emergency stop aktif", A.approval_decide(aid, True))
        self.assertEqual(A.DB.approval_get(A.db_path(), aid)["status"], "pending")
        jobs = A.load_jobs()
        try:
            A.save_jobs([{"id": 99, "prompt": "cek", "schedule": "every 30m", "next": time.time() - 5,
                          "last": 0, "enabled": True}])
            ran = []
            with mock.patch.object(A, "run_job", lambda *a: ran.append(a)):
                A.scheduler_tick(None, lambda c, t: None)
            self.assertEqual(ran, [])
            self.assertGreater(A.load_jobs()[0]["next"], time.time())   # dijadwalkan ulang, tidak menumpuk
        finally:
            A.save_jobs(jobs)
        got = []
        A.company_cycle(None, lambda c, t: got.append(t), lambda a: None)
        self.assertIn("tidak dijalankan", got[0])
        st = A.api_v1(None, "GET", "/api/v1/emergency", {}, {})[1]
        self.assertTrue(st["active"])
        self.assertEqual(st["state"]["reason"], "server aneh")
        self.assertIn("dimatikan", A.emergency_command("off", "tes"))
        self.assertIsNone(A.emergency_state())
        self.assertEqual(A.api_v1(None, "POST", "/api/v1/emergency", {}, {"active": "ya"})[0], 400)
        self.assertTrue(A.api_v1(None, "POST", "/api/v1/emergency", {}, {"active": True}, "token:1")[1]["active"])
        acts = [a["action"] for a in A.DB.audit_list(A.db_path(), 5)]
        self.assertIn("emergency.on", acts)
        self.assertIn("emergency.off", acts)


class TestMonthlyBudget(unittest.TestCase):
    def test_monthly_limit(self):
        with mock.patch.dict(os.environ, {"ARVE_MONTHLY_TOKENS": "100", "ARVE_DAILY_TOKENS": ""}):
            A.add_usage(80, 30)
            self.assertEqual(A.over_budget(), "bulanan")
            self.assertIn("Batas bulanan", A.usage_text())
        with mock.patch.dict(os.environ, {"ARVE_MONTHLY_TOKENS": "", "ARVE_DAILY_TOKENS": ""}):
            self.assertEqual(A.over_budget(), "")


if __name__ == "__main__":
    unittest.main()


class TestModelRouting(unittest.TestCase):
    def test_tiers(self):
        with mock.patch.dict(os.environ, {"ARVE_MODEL_ECONOMICAL": "kecil", "ARVE_MODEL_STRONG": ""}):
            self.assertEqual(A.resolve_model("hemat", "utama-m"), "kecil")
            self.assertEqual(A.resolve_model("kuat", "utama-m"), "utama-m")       # belum diset → model utama
            self.assertEqual(A.resolve_model("gpt-x", "utama-m"), "gpt-x")
            self.assertEqual(A.resolve_model("", "utama-m"), "utama-m")
            self.assertEqual(A.model_for("classification", "utama-m"), "kecil")
            self.assertEqual(A.model_for("planning", "utama-m"), "utama-m")
            llm = A.LLM("http://127.0.0.1:1/v1", "k", "utama-m", "ollama")
            self.assertEqual(llm.clone("hemat").model, "kecil")
            self.assertEqual(llm.clone().model, "utama-m")
            info = A.routing_info("utama-m")
            self.assertEqual(info["workloads"]["summary"], "kecil")

    def test_job_model_and_settings(self):
        jobs = A.load_jobs()
        try:
            A.save_jobs([{"id": 5, "prompt": "cek", "schedule": "every 30m", "next": time.time() + 999,
                          "last": 0, "enabled": True}])
            code, j = A.api_v1(None, "PATCH", "/api/v1/workflows/5", {}, {"model": "hemat"})
            self.assertEqual((code, j["model"]), (200, "hemat"))
            self.assertEqual(A.api_v1(None, "PATCH", "/api/v1/workflows/5", {}, {"model": "a b;"})[0], 400)
        finally:
            A.save_jobs(jobs)


class TestChatApi(unittest.TestCase):
    def test_chat_creates_task_messages_and_events(self):
        srv = Mock(lambda *a: chat_reply({"role": "assistant", "content": "jawaban satu"},
                                         usage={"prompt_tokens": 7, "completion_tokens": 3}))
        try:
            llm = A.LLM(srv.url + "/v1", "k", "m", "ollama")
            code, r = A.api_v1(llm, "POST", "/api/v1/chat", {}, {"text": "halo agent"})
            self.assertEqual(code, 202)
            tid, cid = r["task_id"], r["conversation_id"]
            seen, after = [], 0
            for _ in range(40):
                out = A.chat_events(tid, after, wait=2)
                seen += out["events"]
                after = seen[-1]["seq"] if seen else 0
                if out["done"]:
                    break
            kinds = [e["event"] for e in seen]
            self.assertEqual(kinds[0], "task.status")
            self.assertIn("assistant.delta", kinds)
            self.assertEqual(kinds[-1], "task.completed")
            self.assertEqual(seen[-1]["data"]["text"], "jawaban satu")
            t = A.DB.task_get(A.db_path(), tid)
            self.assertEqual((t["status"], t["conversation_id"]), ("completed", cid))
            self.assertEqual(A.DB.usage_by_task(A.db_path(), tid)["tokens_in"], 7)
            msgs = A.api_v1(llm, "GET", f"/api/v1/conversations/{cid}/messages", {}, {})[1]["items"]
            self.assertEqual([m["role"] for m in msgs], ["user", "assistant"])
            # pesan kedua di percakapan yang sama membawa riwayat
            code, r2 = A.api_v1(llm, "POST", "/api/v1/chat", {}, {"text": "lagi", "conversation_id": cid})
            self.assertEqual((code, r2["conversation_id"]), (202, cid))
            a2 = 0
            for _ in range(40):
                ev2 = A.chat_events(r2["task_id"], a2, wait=2)
                a2 = ev2["events"][-1]["seq"] if ev2["events"] else a2
                if ev2["done"]:
                    break
            self.assertEqual(ev2["events"][-1]["event"], "task.completed", ev2)
            self.assertIn("halo agent", json.dumps(srv.calls[-1][3]))
        finally:
            srv.close()
        self.assertEqual(A.api_v1(None, "POST", "/api/v1/chat", {}, {"text": " "})[0], 400)
        self.assertEqual(A.api_v1(None, "POST", "/api/v1/chat", {}, {"text": "x", "conversation_id": 99999})[0], 404)
        self.assertEqual(A.api_v1(None, "POST", f"/api/v1/chat/{tid}/confirm", {}, {"id": "zz", "ok": "y"})[0], 404)
        conv = A.api_v1(None, "GET", "/api/v1/conversations", {}, {})[1]["items"]
        self.assertEqual([c["messages"] for c in conv if c["id"] == cid], [4], conv)
        self.assertEqual(A.api_v1(None, "DELETE", f"/api/v1/conversations/{cid}", {}, {})[0], 200)
        self.assertIsNone(A.DB.task_get(A.db_path(), tid)["conversation_id"])

    def test_chat_blocked_during_emergency(self):
        A.emergency_set(True, "tes", "uji")
        try:
            self.assertEqual(A.api_v1(None, "POST", "/api/v1/chat", {}, {"text": "halo"})[0], 423)
        finally:
            A.emergency_set(False, "tes")
            A.STOP.clear()


class TestHardening(unittest.TestCase):
    def test_approval_payload_hash(self):
        A.CO.mkdir(parents=True, exist_ok=True)
        aid = A.approval_create("tes", "write_file", json.dumps({"path": "aman.txt", "content": "x"}), "x")
        a = A.DB.approval_get(A.db_path(), aid)
        self.assertEqual(a["payload_hash"], A.DB.payload_hash("write_file", a["args"], a["cwd"]))
        with A.DB.tx(A.db_path()) as con:              # argumen diubah langsung di database
            con.execute("UPDATE approvals SET args = ? WHERE id = ?",
                        (json.dumps({"path": "../../etc/x", "content": "jahat"}), aid))
        out = A.approval_decide(aid, True)
        self.assertIn("hash tidak cocok", out)
        self.assertEqual(A.DB.approval_get(A.db_path(), aid)["status"], "rejected")
        self.assertIn("security.approval_tampered", [x["action"] for x in A.DB.audit_list(A.db_path(), 5)])

    def test_password_hash(self):
        h = A.hash_password("rahasia123", it=1000)
        self.assertTrue(h.startswith("pbkdf2_sha256:1000:") and "$" not in h)
        self.assertTrue(A.check_password("rahasia123", h))
        self.assertFalse(A.check_password("rahasia124", h))
        self.assertFalse(A.check_password("x", "pbkdf2_sha256:rusak"))
        self.assertTrue(A.check_password("biasa1234", "biasa1234"))      # .env lama tetap jalan

    def test_system_info(self):
        st = A.api_v1(None, "GET", "/api/v1/system", {}, {})[1]
        for k in ("rss_mb", "threads", "db_mb", "disk_free_gb", "uptime"):
            self.assertIn(k, st)


class TestRoleTools(unittest.TestCase):
    def test_role_command_tools(self):
        A.co_init()
        self.assertIn("tidak dikenal", A.role_command("riset tools read,root"))
        self.assertIn("tidak boleh", A.role_command("ceo tools read,web,shell"))
        self.assertNotIn("shell", A.co_roles()["ceo"]["tools"])
        self.assertIn("tidak ada", A.role_command("divisihantu tools read"))
        self.assertTrue(A.role_command("riset tools web, read ,memory").startswith("✅"))
        self.assertEqual(A.co_roles()["riset"]["tools"], ["read", "web", "memory"])    # urutan baku
        self.assertTrue(A.role_command("riset tools read,web,write,memory").startswith("✅"))

    def test_ceo_lock_applies_to_file_too(self):
        A.co_init()
        f = A.CO / "roles" / "ceo.md"
        old = f.read_text()
        try:
            import re
            f.write_text(re.sub(r"(?m)^tools:.*$", "tools: read, web, memory, write, shell, claude", old, count=1))
            self.assertIn("tools: read, web, memory, write", f.read_text())
            self.assertNotIn("write", A.co_roles()["ceo"]["tools"])
            excl = A.role_exclude(A.co_roles()["ceo"]["tools"])
            self.assertIn("run_shell", excl)
            self.assertIn("write_file", excl)
        finally:
            f.write_text(old)


class TestHistoryLimit(unittest.TestCase):
    def _chat(self, turns):
        h = [{"role": "system", "content": ""}]
        for i in range(turns):
            h += [{"role": "user", "content": f"tanya {i}"},
                  {"role": "assistant", "content": "", "tool_calls": [{"id": f"c{i}", "function": {"name": "x", "arguments": "{}"}}]},
                  {"role": "tool", "tool_call_id": f"c{i}", "content": "hasil"},
                  {"role": "assistant", "content": f"jawab {i}"}]
        return h

    def test_short_chat_untouched(self):
        with mock.patch.dict(os.environ, {"ARVE_HISTORY_TURNS": ""}):
            h = self._chat(11)
            A.limit_history(h)
            self.assertEqual(h, self._chat(11))

    def test_long_chat_cut_in_chunks_at_user_message(self):
        with mock.patch.dict(os.environ, {"ARVE_HISTORY_TURNS": ""}):
            h = self._chat(30)
            A.limit_history(h)
        self.assertEqual(h[0]["role"], "system")
        self.assertEqual(h[1], {"role": "user", "content": "tanya 22"})      # tinggal 8 giliran
        self.assertEqual(h[1:], self._chat(30)[-32:])                        # pasangan tool_call utuh

    def test_env_overrides_and_zero_disables(self):
        with mock.patch.dict(os.environ, {"ARVE_HISTORY_TURNS": "3"}):
            h = self._chat(5)
            A.limit_history(h)
            self.assertEqual([m["content"] for m in h if m["role"] == "user"], ["tanya 3", "tanya 4"])
        with mock.patch.dict(os.environ, {"ARVE_HISTORY_TURNS": "0"}):
            h = self._chat(40)
            A.limit_history(h)
            self.assertEqual(len(h), 161)

    def _llm(self, reply="- tujuan: toko"):
        seen = []

        class Fake:
            def clone(self, model=None):
                return self

            def chat(self, messages, tools=None, stoppable=True):
                seen.append(messages[-1]["content"])
                if isinstance(reply, Exception):
                    raise reply
                return {"content": reply}, {}
        return Fake(), seen

    def test_old_turns_become_one_summary(self):
        llm, seen = self._llm()
        with mock.patch.dict(os.environ, {"ARVE_HISTORY_TURNS": "3", "ARVE_HISTORY_SUMMARY": ""}):
            h = self._chat(5)
            A.limit_history(h, llm)
            self.assertTrue(h[1]["_s"])
            self.assertIn("- tujuan: toko", h[1]["content"])
            self.assertEqual([m["content"] for m in h[2:] if m["role"] == "user"], ["tanya 3", "tanya 4"])
            self.assertIn("Pengguna: tanya 0", seen[0])
            self.assertNotIn("hasil", seen[0])                    # hasil tool tidak ikut diringkas
            h += self._chat(2)[1:]                                # lewat batas lagi: ringkasan lama ikut diringkas
            A.limit_history(h, llm)
            self.assertIn("- tujuan: toko", seen[1])
            self.assertEqual(sum(1 for m in h if m.get("_s")), 1)

    def test_summary_failure_or_off_just_cuts(self):
        for env, reply in (({"ARVE_HISTORY_SUMMARY": ""}, RuntimeError("HTTP 500")), ({"ARVE_HISTORY_SUMMARY": "0"}, "x")):
            llm, _ = self._llm(reply)
            with mock.patch.dict(os.environ, {"ARVE_HISTORY_TURNS": "3", **env}), mock.patch.object(A.UI, "info"):
                h = self._chat(5)
                A.limit_history(h, llm)
                self.assertEqual(h[1]["content"], "tanya 3")

    def test_oversized_history_summarized_before_turn_limit(self):
        llm, _ = self._llm()
        with mock.patch.dict(os.environ, {"ARVE_HISTORY_TURNS": "", "ARVE_HISTORY_SUMMARY": ""}), \
                mock.patch.object(A, "CTX_CHARS", 500):
            h = self._chat(5)
            A.limit_history(h, llm, by_turns=False)
        self.assertTrue(h[1]["_s"])
        self.assertEqual([m["content"] for m in h[2:] if m["role"] == "user"], ["tanya 3", "tanya 4"])


class TestChatTurnsNotTasks(unittest.TestCase):
    def test_old_chat_records_leave_task_list(self):
        path = A.db_path()
        old_chat = A.DB.task_add(path, "halo bro", "agent", "completed", "", "token:1", "")
        board = A.DB.task_add(path, "riset pasar", "ceo", "pending", "", "pemilik", "")
        A.DB.tasks_mark_chat(path, A.CHAT_OWNER)
        ids = [t["id"] for t in A._board()]
        self.assertNotIn(old_chat, ids)
        self.assertIn(board, ids)
        A.DB.task_update(path, old_chat, "", status="approval_required", force=True)
        self.assertIn(old_chat, [t["id"] for t in A._board()])        # menunggu izin tetap tampil
        A.DB.task_delete(path, old_chat)
        A.DB.task_delete(path, board)


class TestTopicNotes(unittest.TestCase):
    def test_note_only_for_its_topic(self):
        path = A.db_path()
        topic, other = A.DB.conv_create(path, "Toko"), A.DB.conv_create(path, "Umum")
        A.DB.topic_set(path, topic, "Toko", "buka jam 7")
        try:
            self.assertIn("buka jam 7", A.topic_text(topic))
            self.assertEqual(A.topic_text(other), "")
            with mock.patch.object(A, "UI", mock.Mock(cid=topic)):
                self.assertIn("disimpan", A.t_topic_note("buka jam 8"))
            with mock.patch.object(A, "UI", mock.Mock(cid=other)):
                self.assertIn("bukan topik", A.t_topic_note("abc"))
            self.assertEqual(A.DB.topic_get(path, topic)["note"], "buka jam 8")
        finally:
            A.DB.conv_delete(path, topic)
            A.DB.conv_delete(path, other)
        self.assertIsNone(A.DB.topic_get(path, topic))
