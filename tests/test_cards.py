"""Kartu tugas: langkah, pertanyaan ke pemilik, obrolan per tugas, dan API-nya (2.17.0)."""
import os
import pathlib
import sys
import time
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from test_arve import A, tool_call  # noqa: E402
from test_background import FakeLLM, wait_for  # noqa: E402


def call(cid_, name, args):
    return {"role": "assistant", "content": None, "tool_calls": [tool_call(cid_, name, args)]}


def say(text):
    return {"role": "assistant", "content": text}


def poster(kind, ms, names):
    """Tugas yang menulis langkah, bertanya gaya, lalu selesai setelah dijawab."""
    last = ms[-1]
    if last["role"] == "tool":
        if "pertanyaan akan tampil" in last["content"]:
            return say("Menunggu pilihanmu.")
        if any("Pakai gaya apa?" in str(m.get("tool_calls") or m["content"]) for m in ms[1:]):
            return say("**Selesai**: 3 poster gaya gelap.")
        return call("b2", "ask_owner", {"question": "Pakai gaya apa?", "options": "Gelap|Terang|Gelap"})
    if "Terang juga" in str(last["content"]):
        return say("Versi terang juga sudah jadi.")
    if "Gelap" in str(last["content"]):
        return call("b3", "update_steps", {"steps": "[x] Tulis teks\n[>] Gambar poster"})
    return call("b1", "update_steps", {"steps": "[>] Tulis teks\n[ ] Gambar poster"})


class TestCards(unittest.TestCase):
    def setUp(self):
        os.environ["ARVE_SIDE_WAIT"] = "0.2"
        self.path = A.db_path()
        self.cid = A.DB.conv_create(self.path, "kartu", "agent")

    def tearDown(self):
        os.environ.pop("ARVE_SIDE_WAIT", None)
        A.STOP.clear()

    def status(self, tid):
        return A.DB.task_get(self.path, tid)["status"]

    def api(self, llm, method, path, body=None):
        return A.api_v1(llm, method, "/api/v1" + path, {}, body or {})

    def start(self, llm):
        tid = A.bg_submit(self.cid, "3 poster", "Buat 3 poster", llm=llm)
        wait_for(lambda: self.status(tid) == A.DB.REVIEW and A.BG_STATE["running"] is None)
        return tid

    def test_question_answer_and_followup(self):
        llm = FakeLLM(poster)
        tid = self.start(llm)
        code, conv = self.api(llm, "GET", f"/conversations/{self.cid}")
        card = conv["tasks"][0]
        self.assertEqual((card["state"], card["steps_done"], card["steps_total"], card["current"]),
                         ("waiting", 0, 2, "Tulis teks"))
        self.assertEqual(card["question"], {"text": "Pakai gaya apa?", "options": ["Gelap", "Terang"]})
        self.assertGreaterEqual(self.api(llm, "GET", "/background")[1]["waiting"], 1)
        self.assertEqual(conv["background"][0]["status"], A.DB.REVIEW)
        asked = A.DB.msgs(self.path, self.cid)[-1]
        self.assertEqual(asked["meta"]["ask_task"], tid)
        self.assertIn("Pakai gaya apa? (pilihan: Gelap / Terang)", asked["content"])
        self.assertIn("menunggu jawaban pengguna: Pakai gaya apa?", A.bg_summary(self.cid))

        # restart server: tugas yang menunggu jawaban tidak dianggap gagal
        A.TaskStream.LIVE.pop(tid, None)
        A.BG_HISTORY.clear()
        A.chat_recover()
        self.assertEqual(self.status(tid), A.DB.REVIEW)

        code, r = self.api(llm, "POST", f"/background/{tid}/message", {"text": "Gelap"})
        self.assertEqual(code, 200, r)
        wait_for(lambda: self.status(tid) == A.DB.COMPLETED and A.BG_STATE["running"] is None)
        code, d = self.api(llm, "GET", f"/background/{tid}")
        self.assertEqual((d["state"], d["steps_done"], d["question"]), ("done", 2, None))
        self.assertEqual(d["summary"], "Selesai: 3 poster gaya gelap.")
        self.assertEqual([m["role"] for m in d["messages"]], ["assistant", "user", "assistant"])
        self.assertEqual(A.DB.msgs(self.path, self.cid)[-1]["meta"]["task_result"], tid)
        # riwayat setelah restart disusun dari instruksi + obrolan tugas
        resumed = llm.calls[-1][1]
        self.assertIn("Buat 3 poster", resumed[1]["content"])

        # balasan setelah selesai melanjutkan tugas yang sama
        code, r = self.api(llm, "POST", f"/background/{tid}/message", {"text": "Terang juga ya"})
        self.assertEqual(code, 200, r)
        wait_for(lambda: self.status(tid) == A.DB.COMPLETED and A.BG_STATE["running"] is None
                 and len(A.CARDS.msgs(self.path, tid)) == 5)
        self.assertEqual(A.CARDS.msgs(self.path, tid)[-1]["content"], "Versi terang juga sudah jadi.")

    def test_answer_from_chat_and_note_route(self):
        llm = FakeLLM(poster)
        tid = self.start(llm)

        class UI:
            cid = self.cid

        A.AGENT_LOCK.acquire()     # seperti giliran chat sungguhan: tugas lanjutan menunggu giliran ini selesai
        saved, A.UI = A.UI, UI()
        try:
            names = {t["function"]["name"] for t in A.tool_schemas()}
            self.assertIn("answer_task", names)
            self.assertNotIn("ask_owner", names)
            self.assertNotIn("update_steps", names)
            self.assertIn("diterima", A.t_answer_task(tid, "Gelap"))
        finally:
            A.UI = saved
            A.AGENT_LOCK.release()
        wait_for(lambda: self.status(tid) == A.DB.COMPLETED and A.BG_STATE["running"] is None)

        other = self.start(llm)
        code, r = self.api(llm, "POST", f"/background/{other}/note", {"text": "Gelap"})
        self.assertEqual(code, 200, r)
        wait_for(lambda: self.status(other) == A.DB.COMPLETED and A.BG_STATE["running"] is None)

    def test_cancel_waiting_and_reused_id(self):
        llm = FakeLLM(poster)
        tid = self.start(llm)
        code, r = self.api(llm, "POST", f"/background/{tid}/cancel", {"reason": "tes"})
        self.assertEqual(code, 200, r)
        self.assertEqual(self.status(tid), A.DB.CANCELLED)
        card = A.conv_cards(self.cid)[0]
        self.assertEqual((card["state"], card["question"]), ("cancelled", None))
        A.CARDS.reset(self.path, tid)
        self.assertEqual(A.CARDS.msgs(self.path, tid), [])
        self.assertEqual(A.CARDS.get(self.path, tid), {"steps": [], "question": None})

    def test_tools_hidden_outside_card_and_parsers(self):
        names = {t["function"]["name"] for t in A.tool_schemas()}
        self.assertFalse(names & {"update_steps", "ask_owner", "answer_task"})
        self.assertIn("ERROR", A.t_ask_owner("x"))
        self.assertIn("ERROR", A.t_update_steps("[x] a"))
        self.assertEqual(A.CARDS.parse_steps("1. [x] Satu\n- [>] Dua\nTiga\n\n"),
                         [{"text": "Satu", "state": "done"}, {"text": "Dua", "state": "now"},
                          {"text": "Tiga", "state": "todo"}])
        self.assertEqual(A.CARDS.parse_options("a|b\nc|d|e"), ["a", "b", "c", "d"])
        self.assertEqual(self.api(None, "GET", "/background/999999")[0], 404)
        self.assertEqual(A.task_message(999999, "halo")[0], 404)


if __name__ == "__main__":
    unittest.main()
