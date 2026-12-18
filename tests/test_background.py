"""Tugas latar belakang dan chat samping: chat tetap bisa dipakai selagi tugas panjang berjalan."""
import json
import os
import pathlib
import sys
import threading
import time
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from test_arve import A, tool_call  # noqa: E402


def wait_for(fn, timeout=10):
    end = time.time() + timeout
    while time.time() < end:
        v = fn()
        if v:
            return v
        time.sleep(0.05)
    raise AssertionError("waktu habis")


class FakeLLM:
    """Model tiruan. script(kind, messages, tools) → pesan asisten. kind: main / background / side."""
    def __init__(self, script):
        self.script, self.exclude, self.model, self.calls, self.clones = script, set(), "utama", [], []

    def clone(self, model=None):
        self.clones.append(model)
        return self

    def chat(self, messages, tools=None, stoppable=True, task_id=None):
        names = {t["function"]["name"] for t in (A.tool_schemas() if tools is None else tools)}
        kind = ("side" if "steer_task" in names else
                "background" if A.BG_SYSTEM in messages[0]["content"] else "main")
        self.calls.append((kind, messages, names))
        return self.script(kind, messages, names), {"prompt_tokens": 1, "completion_tokens": 1}


class TestBackground(unittest.TestCase):
    def setUp(self):
        os.environ["ARVE_SIDE_WAIT"] = "0.2"
        self.path = A.db_path()
        self.cid = A.DB.conv_create(self.path, "latar", "agent")

    def tearDown(self):
        os.environ.pop("ARVE_SIDE_WAIT", None)
        A.STOP.clear()

    def msgs(self):
        return [m["content"] for m in A.DB.msgs(self.path, self.cid)]

    def status(self, tid):
        return A.DB.task_get(self.path, tid)["status"]

    def test_chat_while_background_runs_then_steer(self):
        gate, step = threading.Event(), {"n": 0}

        def script(kind, ms, names):
            last = ms[-1]["content"] if isinstance(ms[-1].get("content"), str) else ""
            if kind == "main":
                if any(m["role"] == "tool" for m in ms[-2:]):
                    return {"role": "assistant", "content": "Siap, riset jalan di latar belakang."}
                self.assertIn("run_in_background", names)
                return {"role": "assistant", "content": None, "tool_calls": [tool_call(
                    "c1", "run_in_background", {"title": "Riset kompetitor", "instruction": "Riset 5 kompetitor POS."})]}
            if kind == "background":
                step["n"] += 1
                if step["n"] == 1:
                    return {"role": "assistant", "content": None,
                            "tool_calls": [tool_call("b1", "use_tools", {"names": "RAHASIA_LOG_PANJANG"})]}
                gate.wait(10)
                if step["n"] == 2:
                    return {"role": "assistant", "content": None,
                            "tool_calls": [tool_call("b2", "use_tools", {"names": "x"})]}
                notes = [m["content"] for m in ms if m["role"] == "user" and "Catatan baru" in str(m["content"])]
                return {"role": "assistant", "content": "Laporan: 5 kompetitor. " + ("fokus harga" if notes else "")}
            # chat samping
            if "fokus" in last and not any(m["role"] == "tool" for m in ms):
                bid = int(ms[0]["content"].split("- #")[1].split(" ")[0])
                return {"role": "assistant", "content": None,
                        "tool_calls": [tool_call("s1", "steer_task", {"id": bid, "note": "fokus ke harga"})]}
            return {"role": "assistant", "content": "Masih berjalan, langkah 1."}

        llm = FakeLLM(script)
        code, r = A.chat_start(llm, "riset kompetitor POS ya", self.cid)
        self.assertEqual(code, 202)
        wait_for(lambda: self.status(r["task_id"]) == A.DB.COMPLETED)
        bg = wait_for(lambda: A.BG_STATE["running"])
        self.assertEqual(A.DB.task_get(self.path, bg)["owner"], A.BG_OWNER)
        self.assertIn("Siap", self.msgs()[-1])
        wait_for(lambda: A.BG_STATE["steps"] >= 1)

        # chat saat tugas berjalan: dijawab cepat oleh chat samping, hanya dengan ringkasan
        t0 = time.time()
        code, r2 = A.chat_start(llm, "gimana progresnya?", self.cid)
        wait_for(lambda: self.status(r2["task_id"]) == A.DB.COMPLETED, 5)
        self.assertLess(time.time() - t0, 5)
        self.assertEqual(self.msgs()[-1], "Masih berjalan, langkah 1.")
        side = [c for c in llm.calls if c[0] == "side"][-1]
        self.assertIn(f"#{bg} [berjalan", side[1][0]["content"])
        self.assertIn("terakhir use_tools", side[1][0]["content"])
        self.assertNotIn("RAHASIA_LOG_PANJANG", json.dumps(side[1]))      # log tugas tidak ikut
        self.assertEqual(side[2], set(A.SIDE_TOOLS))
        self.assertIn("hemat", llm.clones)

        # arahkan tugas dari chat
        code, r3 = A.chat_start(llm, "tolong fokus harga ya", self.cid)
        wait_for(lambda: self.status(r3["task_id"]) == A.DB.COMPLETED, 5)
        self.assertEqual(A.TASK_NOTES.get(bg), ["fokus ke harga"])
        gate.set()
        wait_for(lambda: self.status(bg) == A.DB.COMPLETED)
        self.assertIn(f"✅ Tugas latar belakang #{bg} selesai: Riset kompetitor", self.msgs()[-1])
        self.assertIn("fokus harga", self.msgs()[-1])
        self.assertIn("kuat", llm.clones)
        self.assertIsNone(A.BG_STATE["running"])

    def test_background_auto_continues_after_step_limit(self):
        """2.10.0: tugas latar belakang tidak berhenti di batas langkah menunggu 'lanjut'; lanjut sendiri (terbatas)."""
        n = {"bg": 0}

        def script(kind, ms, names):
            if kind == "background":
                n["bg"] += 1
                if n["bg"] <= 5:
                    return {"role": "assistant", "content": None,
                            "tool_calls": [tool_call(f"b{n['bg']}", "use_tools", {"names": "x"})]}
                return {"role": "assistant", "content": "Laporan lengkap."}
            return {"role": "assistant", "content": "ok"}

        saved = A.MAX_STEPS
        A.MAX_STEPS = 2
        try:
            llm = FakeLLM(script)
            tid = A.bg_submit(self.cid, "panjang", "kerjakan yang panjang", llm=llm)
            wait_for(lambda: self.status(tid) == A.DB.COMPLETED)
        finally:
            A.MAX_STEPS = saved
        self.assertEqual(n["bg"], 6)                            # 2 langkah × 3 putaran, selesai di langkah ke-6
        self.assertIn("Laporan lengkap.", self.msgs()[-1])
        self.assertNotIn("ketik 'lanjut'", self.msgs()[-1])

    def test_cancel_queued_and_running(self):
        gate = threading.Event()

        def script(kind, ms, names):
            if kind == "background":
                gate.wait(10)
                return {"role": "assistant", "content": None,
                        "tool_calls": [tool_call("b", "use_tools", {"names": "x"})]}
            return {"role": "assistant", "content": "ok"}

        llm = FakeLLM(script)
        a = A.bg_submit(self.cid, "satu", "kerjakan satu", llm=llm)
        b = A.bg_submit(self.cid, "dua", "kerjakan dua", llm=llm)
        wait_for(lambda: A.BG_STATE["running"] == a)
        items = A.bg_items(self.cid)
        self.assertEqual([(i["id"], i["running"]) for i in items], [(a, True), (b, False)])
        A.task_cancel(b, "tes")
        self.assertIn("dibatalkan sebelum mulai", self.msgs()[-1])
        A.task_cancel(a, "tes")
        gate.set()
        wait_for(lambda: A.BG_STATE["running"] is None)
        self.assertEqual((self.status(a), self.status(b)), (A.DB.CANCELLED, A.DB.CANCELLED))
        self.assertIn("Dibatalkan", self.msgs()[-1])
        time.sleep(0.3)
        self.assertNotIn("kerjakan dua", json.dumps([c[1] for c in llm.calls]))     # yang antre tidak pernah jalan

    def test_tool_only_in_app_chat(self):
        self.assertNotIn("run_in_background", {t["function"]["name"] for t in A.tool_schemas()})
        saved = A.UI
        try:
            A.UI = A.ApiUI(A.TaskStream.open(999999), self.cid)
            self.assertIn("run_in_background", {t["function"]["name"] for t in A.tool_schemas()})
            os.environ["ARVE_BACKGROUND"] = "0"
            self.assertNotIn("run_in_background", {t["function"]["name"] for t in A.tool_schemas()})
        finally:
            os.environ.pop("ARVE_BACKGROUND", None)
            A.UI = saved
        self.assertIn("ERROR", A.t_run_in_background("x", "y"))

    def test_note_validation(self):
        tid = A.DB.task_add(self.path, "selesai", "agent", A.DB.COMPLETED, "", "tes", "x")
        self.assertEqual(A.task_note(tid, "halo")[0], 409)
        self.assertEqual(A.task_note(10**9, "halo")[0], 404)
        self.assertEqual(A.task_note(tid, " ")[0], 400)

    def test_every_chat_message_is_background_work(self):
        """Pesan chat biasa juga tampil sebagai pekerjaan: chat tidak menunggu, bisa diarahkan, dan pesan
        berlampiran antre tanpa mengunci chat."""
        gate, seen = threading.Event(), {}

        def script(kind, ms, names):
            if kind == "side":
                last = ms[-1]["content"]
                if "lewati" in last and not any(m["role"] == "tool" for m in ms):
                    tid = int(ms[0]["content"].split("- #")[1].split(" ")[0])
                    return {"role": "assistant", "content": None,
                            "tool_calls": [tool_call("s1", "steer_task", {"id": tid, "note": "lewati bagian A"})]}
                seen["side"] = ms[0]["content"]
                return {"role": "assistant", "content": "Masih dikerjakan."}
            if not any(m["role"] == "tool" for m in ms[1:]):
                return {"role": "assistant", "content": None,
                        "tool_calls": [tool_call("m1", "use_tools", {"names": "x"})]}
            gate.wait(10)
            seen["main"] = json.dumps(ms)
            return {"role": "assistant", "content": "Selesai."}

        llm = FakeLLM(script)
        code, r = A.chat_start(llm, "rapikan laporan bulanan", self.cid)
        tid = r["task_id"]
        wait_for(lambda: A.BUSY_WITH["tid"] == tid and A.BUSY_WITH["steps"] >= 1)
        item = wait_for(lambda: [b for b in A.bg_items(self.cid) if b["id"] == tid])[0]
        self.assertEqual((item["kind"], item["running"], item["last_tool"]), ("chat", True, "use_tools"))

        # chat lagi: langsung dijawab, ringkasannya menyebut pesan yang sedang dikerjakan
        code, r2 = A.chat_start(llm, "udah sampai mana?", self.cid)
        wait_for(lambda: self.status(r2["task_id"]) == A.DB.COMPLETED, 5)
        self.assertIn(f"#{tid} [pesan chat sedang dikerjakan", seen["side"])
        code, r3 = A.chat_start(llm, "lewati bagian A ya", self.cid)
        wait_for(lambda: self.status(r3["task_id"]) == A.DB.COMPLETED, 5)
        self.assertEqual(A.TASK_NOTES.get(tid), ["lewati bagian A"])

        # pesan berlampiran tidak bisa dijawab chat samping: antre, tampil di bilah, bisa dibatalkan langsung
        f = A.file_store("data.txt", b"isi", origin="user")
        code, r4 = A.chat_start(llm, "cek file ini", self.cid, files=[f["id"]])
        wait_for(lambda: r4["task_id"] in A.CHAT_WAITING)
        q = [b for b in A.bg_items(self.cid) if b["id"] == r4["task_id"]][0]
        self.assertEqual((q["kind"], q["running"], q["status"]), ("chat", False, A.DB.PENDING))
        A.task_cancel(r4["task_id"], "tes")
        self.assertIn("Dibatalkan sebelum dikerjakan", self.msgs()[-1])

        gate.set()
        wait_for(lambda: self.status(tid) == A.DB.COMPLETED)
        self.assertIn("lewati bagian A", seen["main"])        # arahan dibaca sebelum langkah berikutnya
        wait_for(lambda: r4["task_id"] not in A.CHAT_WAITING)
        time.sleep(0.3)
        self.assertEqual(self.status(r4["task_id"]), A.DB.CANCELLED)
        self.assertEqual(sum("Dibatalkan" in m for m in self.msgs()), 1)
        self.assertEqual(A.bg_items(self.cid), [])
        # tanya-jawab chat samping masuk ke riwayat giliran berikutnya
        self.assertIn("udah sampai mana?", json.dumps(A.CONV_SIDE.get(self.cid, [])))

    def test_telegram_side_chat(self):
        sent = []

        class Bot:
            queue = []
            def send(self, chat, text, **k): sent.append((chat, text))
            send_md = send

        def script(kind, ms, names):
            self.assertEqual(names, {"queue_task", "steer_task", "stop_task"})
            if not any(m["role"] == "tool" for m in ms):
                return {"role": "assistant", "content": None, "tool_calls": [
                    tool_call("t1", "steer_task", {"note": "pakai bahasa santai"}),
                    tool_call("t2", "queue_task", {"instruction": "cek situs"})]}
            return {"role": "assistant", "content": "Oke, sudah aku teruskan."}

        bot = Bot()
        ui = A.TelegramUI(bot, 77, {5})
        A.TG_BUSY["llm"] = FakeLLM(script)
        A.tg_busy(77, "tulis artikel")
        try:
            ui.tool("write_file", "{}", "ok")
            self.assertEqual((A.TG_BUSY["steps"], A.TG_BUSY["last"]), (1, "write_file"))
            ui.incoming({"message": {"chat": {"id": 77}, "from": {"id": 5}, "text": "santai aja ya"}})
            wait_for(lambda: sent)
            self.assertEqual(sent[-1], (77, "Oke, sudah aku teruskan."))
            self.assertEqual(A.TASK_NOTES.get(("tg", 77)), ["pakai bahasa santai"])
            self.assertEqual(bot.queue[-1]["message"]["text"], "cek situs")
            # perintah dan file tetap antre, dengan tanda diterima
            ui.incoming({"message": {"chat": {"id": 77}, "from": {"id": 5}, "text": "/status"}})
            self.assertEqual(bot.queue[-1]["message"]["text"], "/status")
            self.assertIn("Diterima", sent[-1][1])
            # orang lain tidak dijawab
            ui.incoming({"message": {"chat": {"id": 9}, "from": {"id": 9}, "text": "halo"}})
            self.assertEqual(len([s for s in sent if s[0] == 9]), 0)
        finally:
            A.tg_busy(None)
            A.TG_BUSY["llm"] = None
        self.assertNotIn(("tg", 77), A.TASK_NOTES)


if __name__ == "__main__":
    unittest.main()
