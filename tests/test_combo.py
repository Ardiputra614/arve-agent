"""Combo: beberapa model jadi satu nama, pindah otomatis bila yang di depan gagal."""
import json
import os
import pathlib
import sys
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from test_arve import A, Mock, chat_reply  # noqa: E402

MSGS = [{"role": "system", "content": "s"}, {"role": "user", "content": "halo"}]


class TestCombo(unittest.TestCase):
    def setUp(self):
        old = A.COMBO_FILE.read_text() if A.COMBO_FILE.exists() else None
        self.addCleanup(lambda: A.COMBO_FILE.write_text(old) if old else A.COMBO_FILE.unlink(missing_ok=True))
        A.COMBO_FILE.unlink(missing_ok=True)
        A.COMBO._FAILED.clear()
        self.addCleanup(A.COMBO._FAILED.clear)
        self.state = A.STATE_FILE.read_text() if A.STATE_FILE.exists() else None
        self.addCleanup(lambda: A.STATE_FILE.write_text(self.state) if self.state else A.STATE_FILE.unlink(missing_ok=True))
        self.down = False
        self.a = self.server(lambda *x: (402, {"error": "saldo habis"}, {}) if self.down else
                             chat_reply({"role": "assistant", "content": "dari A"}))
        self.b = self.server(lambda *x: chat_reply({"role": "assistant", "content": "dari B"}))
        env = {"ARVE_BASE_URL": self.a.url + "/v1", "DEEPSEEK_API_KEY": "kunci-b", "ARVE_API_KEY": "kunci-a",
               "ARVE_LLM_STREAM": "0"}
        for patch in (mock.patch.dict(os.environ, env),
                      mock.patch.dict(A.PROVIDERS, {"deepseek": (self.b.url + "/v1", "DEEPSEEK_API_KEY", "deepseek-chat")})):
            patch.start()
            self.addCleanup(patch.stop)
        os.environ.pop("GROQ_API_KEY", None)
        self.llm = A.LLM("http://127.0.0.1:1/v1", "kunci-utama", "x", "openrouter")
        A.combo_command(self.llm, "simpan kerja custom:model-a, deepseek")
        A.combo_command(self.llm, "kerja")

    def server(self, fn):
        srv = Mock(fn)
        self.addCleanup(srv.close)
        return srv

    def test_first_model_answers_and_only_it_receives_the_request(self):
        msg, usage = self.llm.chat(list(MSGS), tools=[])
        self.assertEqual((msg["content"], usage.get("combo_note")), ("dari A", None))
        self.assertEqual((len(self.a.calls), len(self.b.calls)), (1, 0))
        self.assertEqual(self.a.calls[0][3]["model"], "model-a")

    def test_next_model_answers_with_its_own_key_and_the_user_is_told(self):
        self.down = True
        msg, usage = self.llm.chat(list(MSGS), tools=[])
        self.assertEqual(msg["content"], "dari B")
        self.assertIn("karena custom:model-a gagal: HTTP 402", usage["combo_note"])
        self.assertEqual(self.b.calls[0][2]["Authorization"], "Bearer kunci-b")
        self.llm.chat(list(MSGS), tools=[])                      # yang baru gagal tidak ditunggu lagi
        self.assertEqual((len(self.a.calls), len(self.b.calls)), (1, 2))

    def test_the_note_ends_the_final_answer(self):
        self.down = True
        msgs = [{"role": "system", "content": ""}]
        with mock.patch.object(A.UI, "say") as say:
            A.turn(self.llm, msgs, "tolong jelaskan sesuatu")
        self.assertTrue(say.call_args[0][0].startswith("dari B\n\n_(Combo kerja: dijawab deepseek"))

    def test_all_down_names_every_model(self):
        self.down = True
        A.combo_command(self.llm, "simpan satu custom:model-a, groq:llama")
        A.combo_command(self.llm, "satu")
        with self.assertRaises(RuntimeError) as e:
            self.llm.chat(list(MSGS), tools=[])
        self.assertIn("custom:model-a: HTTP 402", str(e.exception))
        self.assertIn("groq:llama: GROQ_API_KEY belum diisi", str(e.exception))
        self.assertEqual(len(self.b.calls), 0)                   # di luar combo tidak pernah dikirimi

    def test_command_list_validate_delete_and_reload(self):
        self.assertIn("▶ kerja: custom:model-a → deepseek", A.combo_command(self.llm, ""))
        self.assertIn("tidak dikenal", A.combo_command(self.llm, "simpan x entah:model"))
        self.assertIn("sedang dipakai", A.combo_command(self.llm, "hapus kerja"))
        self.assertEqual(json.loads(A.STATE_FILE.read_text())["model"], "kerja")
        self.assertEqual(self.llm.models(), ["kerja"])
        self.assertEqual(self.llm.clone("hemat").model, "kerja")
        self.assertEqual(self.llm.clone("gpt-x").model, "kerja")
        self.llm.switch_provider("ollama")
        self.assertIn("dihapus", A.combo_command(self.llm, "hapus kerja"))
        self.assertEqual(A.combos(), {})


if __name__ == "__main__":
    unittest.main()
