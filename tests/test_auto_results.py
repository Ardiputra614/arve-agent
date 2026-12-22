"""Hasil kerja otomatis masuk chat, dan file tidak dilaporkan terkirim bila tidak sampai."""
import os
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from test_arve import A, tool_call  # noqa: E402
from test_background import FakeLLM  # noqa: E402


class Base(unittest.TestCase):
    def setUp(self):
        self.path = A.db_path()
        self.saved = (A.ROOT, A.UI, os.environ.get("ARVE_PANEL_PASSWORD"), A.WORKSPACE)
        ws = tempfile.TemporaryDirectory()
        self.addCleanup(ws.cleanup)
        os.environ["ARVE_PANEL_PASSWORD"] = "panel-uji-123"
        A.ROOT = A.WORKSPACE = pathlib.Path(ws.name).resolve()
        (A.ROOT / "poster.png").write_bytes(b"\x89PNG-uji")

    def tearDown(self):
        A.ROOT, A.UI, A.WORKSPACE = self.saved[0], self.saved[1], self.saved[3]
        A.ENABLED_EXTRA.clear()
        if self.saved[2] is None:
            os.environ.pop("ARVE_PANEL_PASSWORD", None)
        else:
            os.environ["ARVE_PANEL_PASSWORD"] = self.saved[2]

    def messages(self, cid):
        return A.DB.msgs(self.path, cid, 0, 500)


class TestJobResults(Base):
    def test_job_report_files_and_approvals_land_in_chat(self):
        def script(kind, messages, names):
            if any(m["role"] == "tool" for m in messages):
                return {"role": "assistant", "content": "laporan pagi"}
            return {"role": "assistant", "content": "", "tool_calls": [
                tool_call("1", "write_file", {"path": "draf-pagi.md", "content": "isi draf"}),
                tool_call("2", "send_to_user", {"path": "poster.png"})]}
        llm = FakeLLM(script)
        sent = []
        job = {"id": 901, "schedule": "daily 07:00", "prompt": "kirim poster", "perms": ["write"], "chat": None,
               "cwd": str(A.WORKSPACE)}
        A.run_job(llm, job, lambda c, t: sent.append(t))
        msg = self.messages(A.auto_chat())[-1]
        self.assertIn("Tugas #901", msg["content"])
        self.assertIn("laporan pagi", msg["content"])
        self.assertEqual(sorted(f["name"] for f in msg["meta"]["files"]), ["draf-pagi.md", "poster.png"])
        self.assertIn("laporan pagi", sent[-1])

    def test_pending_action_text_is_readable_in_chat(self):
        aid = A.approval_create("tugas#902", "write_file", '{"path": "x.txt", "content": "halo ig"}', "tulis")
        self.assertIn("halo ig", A.approvals_block([aid]))

    def test_chat_is_recreated_after_delete(self):
        cid = A.auto_chat()
        self.assertEqual(A.auto_chat(), cid)
        A.DB.conv_delete(self.path, cid)
        self.assertNotEqual(A.auto_chat(), cid)

    def test_no_place_to_send_is_not_reported_as_sent(self):
        os.environ.pop("ARVE_PANEL_PASSWORD")
        A.UI = A.JobUI({"id": 903, "prompt": "x", "perms": []})
        self.assertIn("TIDAK terkirim", A.t_send_to_user("poster.png"))
        A.UI = object()
        self.assertIn("TIDAK terkirim", A.t_send_to_user("poster.png"))


class TestCeoFiles(Base):
    def test_division_file_reaches_parent(self):
        got = []

        class Parent:
            def send_file(self, path, caption=""):
                got.append(pathlib.Path(path).name)

        A.UI = A.SubUI(Parent(), "sosmed-iklan")
        self.assertTrue(A.t_send_to_user("poster.png").startswith("OK"))
        self.assertEqual(got, ["poster.png"])

    def test_ceo_may_send_files_but_not_write(self):
        excluded = A.role_exclude(A.ROLE_DEFAULT_TOOLS["ceo"].split(","))
        self.assertNotIn("send_to_user", excluded)
        self.assertIn("write_file", excluded)
        self.assertIn("generate_image", excluded)


if __name__ == "__main__":
    unittest.main()
