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


if __name__ == "__main__":
    unittest.main()
