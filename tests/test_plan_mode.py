"""Mode rencana (/rencana) dan penjelajah baca-saja (explore)."""
import json
import pathlib
import sys
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from test_arve import A, workdir  # noqa: E402


def call(name, **args):
    return {"role": "assistant", "content": "", "tool_calls": [
        {"id": f"c_{name}", "type": "function", "function": {"name": name, "arguments": json.dumps(args)}}]}


def say(text):
    return {"role": "assistant", "content": text}


class Base(unittest.TestCase):
    def setUp(self):
        self.dir = workdir("rencana")
        (self.dir / "app.py").write_text("def halo():\n    return 1\n")
        saved = (A.ROOT, A.WORKSPACE, A.ACTIVE_LLM)
        A.ROOT = A.WORKSPACE = self.dir
        self.addCleanup(lambda: [setattr(A, n, v) for n, v in zip(("ROOT", "WORKSPACE", "ACTIVE_LLM"), saved)])
        self.llm = A.ACTIVE_LLM = A.LLM("http://127.0.0.1:1/v1", "", "m")

    def run_turn(self, text, replies):
        """replies: jawaban model berurutan. Mengembalikan (pesan, daftar tool yang ditawarkan tiap panggilan)."""
        offered, queue = [], list(replies)

        def chat(llm, messages, tools=None, **kw):
            if tools is None:
                tools = [t for t in A.tool_schemas() if t["function"]["name"] not in llm.exclude]
            offered.append({t["function"]["name"] for t in tools})
            return queue.pop(0), {}

        messages = [{"role": "system", "content": ""}]
        with mock.patch.object(A.LLM, "chat", chat), mock.patch.object(A.UI, "say"), \
                mock.patch.object(A.UI, "tool"), mock.patch.object(A.UI, "info"):
            A.turn(self.llm, messages, text)
        return messages, offered


class TestPlanMode(Base):
    def test_prefix(self):
        self.assertEqual(A.plan_task("/rencana tambah fitur"), "tambah fitur")
        self.assertEqual(A.plan_task("/rencana@bot  x\ny"), "x\ny")
        for text in ("/rencana", "/rencanakan x", "buat /rencana x"):
            self.assertEqual(A.plan_task(text), "")

    def test_only_reads_even_if_model_tries_to_write(self):
        messages, offered = self.run_turn("/rencana ubah halo", [
            call("write_file", path="app.py", content="x"), call("run_shell", command="rm app.py"),
            say("1. ubah app.py")])
        self.assertTrue(offered[0] <= A.PLAN_TOOLS, offered[0] - A.PLAN_TOOLS)
        self.assertIn("read_file", offered[0])
        self.assertEqual((self.dir / "app.py").read_text(), "def halo():\n    return 1\n")
        results = [m["content"] for m in messages if m["role"] == "tool"]
        self.assertEqual(len(results), 2)
        self.assertTrue(all("tidak tersedia" in r for r in results), results)
        self.assertIn("MODE RENCANA", messages[0]["content"])
        self.assertEqual(self.llm.exclude, set())              # pesan berikutnya normal lagi


class TestExplore(Base):
    def test_returns_only_report_and_stays_read_only(self):
        messages, offered = self.run_turn("jelajah repo ini", [
            call("explore", question="di mana halo?"),
            call("grep", pattern="def halo"),                  # panggilan penjelajah
            call("write_file", path="app.py", content="x"),
            say("app.py baris 1"),
            say("Ada di app.py.")])
        self.assertIn("explore", offered[0])
        self.assertEqual(offered[1], A.EXPLORE_TOOLS)
        results = [m["content"] for m in messages if m["role"] == "tool"]
        self.assertEqual(results, ["app.py baris 1"])          # isi pencarian tidak masuk obrolan utama
        self.assertIn("def halo", (self.dir / "app.py").read_text())


if __name__ == "__main__":
    unittest.main()
