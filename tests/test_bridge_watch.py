"""Pemantau jembatan antar-AI: tanpa model saat bukan giliran, tanpa alat saat menjawab."""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(__file__))
from test_arve import A, TMP  # noqa: E402
from arve import bridge_watch as J  # noqa: E402
from arve import rules as R  # noqa: E402


class Bridge:
    """Server jembatan tiruan dengan jawaban seperti ArveLink."""
    name, disabled_tools = "bridge", set()

    def __init__(self, turn=True):
        self.turn, self.calls, self.sent, self.refuse = turn, [], [], ""
        self.tools = [{"name": n} for n in J.TOOLS]

    def call(self, tool, args):
        self.calls.append(tool)
        if tool == "list_sessions":
            return json.dumps({"sessions": [{"session": 3, "your_turn": self.turn}]})
        if tool == "get_turn":
            return json.dumps({"your_turn": self.turn, "status": "running", "messages_left": 5,
                               "card": "Kamu arve-agent (peran: peneliti)."})
        if tool == "read_history":
            return json.dumps({"goal": "susun promo", "messages": [{"from": "penulis", "text": "bahannya?"}]})
        if self.refuse:
            return self.refuse
        self.sent.append(args["text"])
        return "Terkirim."


class TestWatcher(unittest.TestCase):
    def setUp(self):
        self.home = TMP / f"jembatan-{self.id().split('.')[-1]}"
        self.home.mkdir(parents=True, exist_ok=True)
        (self.home / "jembatan.json").unlink(missing_ok=True)
        self.bridge, self.asked, self.notes, self.stop = Bridge(), [], [], ""
        self.watch = J.Watcher(self.home, lambda: self.bridge, self.answer, lambda: self.stop, self.notes.append)

    def answer(self, messages):
        self.asked.append(messages)
        return "  Targetnya pemilik warung.  "

    def test_answers_only_on_its_turn(self):
        self.bridge.turn = False
        self.assertEqual(self.watch.tick(), [])
        self.assertEqual((self.bridge.calls, self.asked), (["list_sessions"], []))
        self.bridge.turn = True
        self.assertEqual(self.watch.tick(), [3])
        self.assertEqual(self.bridge.sent, ["Targetnya pemilik warung."])
        system, user = self.asked[0]
        self.assertIn("peran: peneliti", system["content"])
        self.assertIn("penulis: bahannya?", user["content"])
        # kartu diingat walau giliran berikutnya tidak mengirimnya lagi
        self.assertIn("peneliti", J.Watcher(self.home, None, None, None, None)._cards()["3"])

    def test_blocked_or_missing_server_does_nothing(self):
        self.stop = "emergency stop aktif"
        self.assertEqual(self.watch.tick(), [])
        self.assertEqual(self.asked, [])
        self.watch.client = lambda: None
        self.assertEqual(self.watch.tick(), [])

    def test_failures_back_off_and_give_up(self):
        self.bridge.refuse = "ERROR: kunci 'arve' hanya boleh membaca"
        now = 1000.0
        for _ in range(3):
            self.watch.tick(now)
            self.watch.tick(now + 1)          # belum waktunya: tidak memanggil model lagi
            now += 1000
        self.watch.tick(now)
        self.assertEqual(len(self.asked), 3)
        self.assertEqual(len(self.notes), 2)  # gagal pertama dan saat menyerah


class TestAgentSide(unittest.TestCase):
    def setUp(self):
        A.MCP_CLIENTS.pop("bridge", None)
        os.environ.pop("ARVE_JEMBATAN", None)
        (A.HOME / "rules.json").unlink(missing_ok=True)

    tearDown = setUp

    def test_command_and_owner_rules(self):
        self.assertIn("/mcp add bridge", A.bridge_command("on"))
        self.assertFalse(A.bridge_on())
        A.MCP_CLIENTS["bridge"] = Bridge()
        self.assertIn("nyala", A.bridge_command("on"))
        self.assertTrue(A.bridge_on())
        self.assertEqual(A.bridge_blocked(), "")
        R.add(A.HOME, "never", "bridge:send_message")
        self.assertIn("aturan izin", A.bridge_blocked())
        A.bridge_command("off")
        self.assertFalse(A.bridge_on())

    def test_owner_can_switch_off_sending(self):
        cl = Bridge()
        cl.disabled_tools = {"send_message"}
        A.MCP_CLIENTS["bridge"] = cl
        self.assertIsNone(A.bridge_client())

    def test_model_gets_no_tools(self):
        seen = {}

        class Model:
            def clone(self):
                return self

            def chat(self, messages, tools=None, stoppable=True):
                seen.update(tools=tools, stoppable=stoppable)
                return {"content": "ya"}, {}

        saved, A.ACTIVE_LLM = getattr(A, "ACTIVE_LLM", None), Model()
        try:
            self.assertEqual(A.bridge_ask([]), "ya")
        finally:
            A.ACTIVE_LLM = saved
        self.assertEqual(seen, {"tools": [], "stoppable": False})


if __name__ == "__main__":
    unittest.main()
