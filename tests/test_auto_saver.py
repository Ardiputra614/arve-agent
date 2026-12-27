"""Mode hemat otomatis (2.16.0): jawaban ringkas, pilihan model, dan pemadatan memori tanpa perintah."""
import os
import pathlib
import sys
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from test_arve import A, tool_call  # noqa: E402

KEYS = ("ARVE_AUTO_HEMAT", "ARVE_MODEL_ECONOMICAL", "ARVE_MODEL_STRONG", "ARVE_CONCISE", "ARVE_LIGHT_CHAT")


class LLM(A.LLM):
    """LLM palsu yang mencatat (model, pesan, tools). script(model, messages) → balasan atau Exception."""
    def __init__(self, script=None, model="utama-x", log=None):
        super().__init__("http://uji/v1", "", model)
        self.script, self.log = script or (lambda m, ms: "jawaban"), log if log is not None else []

    def clone(self, model=None):
        return LLM(self.script, A.resolve_model(model, self.model), self.log)

    def chat(self, messages, tools=None, **kw):
        self.log.append((self.model, [dict(m) for m in messages], tools))
        out = self.script(self.model, messages)
        if isinstance(out, Exception):
            raise out
        return (dict(out) if isinstance(out, dict) else {"role": "assistant", "content": out}), {}

    @property
    def models_used(self):
        return [m for m, _, _ in self.log]


class Base(unittest.TestCase):
    def setUp(self):
        self.env = {k: os.environ.pop(k, None) for k in KEYS}
        self.ui, A.UI = A.UI, A.ConsoleUI()
        A.AUTO_MODEL_BAD.clear()
        A.MEMORY_FILE.unlink(missing_ok=True)
        with A.DB.tx(A.db_path()) as con:
            A.DB.meta_set(con, "auto_compact", "")

    def tearDown(self):
        for k, v in self.env.items():
            os.environ.pop(k, None)
            if v is not None:
                os.environ[k] = v
        A.UI = self.ui
        A.ENABLED_EXTRA.clear()
        A.MEMORY_FILE.unlink(missing_ok=True)

    def models(self):
        os.environ.update(ARVE_MODEL_ECONOMICAL="cepat-x", ARVE_MODEL_STRONG="kuat-x")

    def ask(self, text, llm=None, msgs=None):
        llm = llm or LLM()
        msgs = msgs if msgs is not None else [{"role": "system", "content": ""}]
        A.turn(llm, msgs, text)
        return llm, msgs


class TestWeight(unittest.TestCase):
    def test_light(self):
        for t in ("apa itu QRIS?", "siapa penemu telepon?", "berapa stok beras?", "kapan lebaran?", "what is HTTP?"):
            self.assertEqual(A.message_weight(t), "ringan", t)

    def test_heavy(self):
        for t in ("buatkan fitur login di aplikasi kasir", "perbaiki bug di halaman bayar", "refactor kode ini",
                  "susun strategi masuk pasar UMKM", "audit keamanan server", "tolong analisa kompetitor ARVEPoS"):
            self.assertEqual(A.message_weight(t), "berat", t)
        self.assertEqual(A.message_weight("kenapa ini?\n```\nx = 1\n```"), "berat")

    def test_unsure_is_normal(self):
        for t in ("", "ok", "lanjut", "jelaskan apa itu QRIS", "jelasin QRIS dong?", "gimana cara daftar QRIS?",
                  "laporan penjualan mana?", "kenapa langit biru?", "berapa dosis paracetamol?", "apa isi config.yml?",
                  "apa bedanya? tolong rinci", "bisa hapus semua?", "apa ini https://x.id/a?", "apa " + "x" * 130 + "?"):
            self.assertEqual(A.message_weight(t), "biasa", t)


class TestConcise(Base):
    def test_hint_only_on_light_questions_and_system_prompt_unchanged(self):
        llm, msgs = self.ask("apa itu QRIS?")
        self.assertIn(A.SHORT_HINT, msgs[1]["content"])
        a = llm.log[0][1][0]["content"]
        llm, msgs = self.ask("jelaskan apa itu QRIS")
        self.assertNotIn(A.SHORT_HINT, msgs[1]["content"])
        self.assertEqual(a, llm.log[0][1][0]["content"])       # prompt sistem sama: cache awal prompt tetap kena
        os.environ["ARVE_CONCISE"] = "1"                       # mode manual sudah meminta padat: tidak dobel
        self.assertNotIn(A.SHORT_HINT, self.ask("apa itu QRIS?")[1][1]["content"])

    def test_not_when_agent_just_asked(self):
        msgs = [{"role": "system", "content": ""}, {"role": "user", "content": "x"},
                {"role": "assistant", "content": "Mau yang A atau B?"}]
        self.assertNotIn(A.SHORT_HINT, self.ask("apa bedanya?", msgs=msgs)[1][3]["content"])

    def test_off_and_background_work_untouched(self):
        self.models()
        os.environ["ARVE_AUTO_HEMAT"] = "0"
        llm, msgs = self.ask("apa itu QRIS?")
        self.assertNotIn(A.SHORT_HINT, msgs[1]["content"])
        self.assertEqual(llm.models_used, ["utama-x"])
        os.environ.pop("ARVE_AUTO_HEMAT")
        with mock.patch.object(A, "CURRENT_ROLE", "riset"):    # divisi: model dan gaya diatur perannya
            self.assertEqual(self.ask("apa itu QRIS?")[0].models_used, ["utama-x"])


class TestModel(Base):
    def test_unset_keeps_main(self):
        for t in ("bro", "apa itu QRIS?", "perbaiki bug di kode ini"):
            self.assertEqual(self.ask(t)[0].models_used, ["utama-x"], t)

    def test_routing(self):
        self.models()
        for t, want in (("bro", "cepat-x"), ("apa itu QRIS?", "cepat-x"), ("berapa stok beras?", "utama-x"),
                        ("jelaskan apa itu QRIS", "utama-x"), ("perbaiki bug di kode ini", "kuat-x")):
            self.assertEqual(self.ask(t)[0].models_used, [want], t)

    def test_continue_keeps_strong(self):
        self.models()
        llm, msgs = self.ask("perbaiki bug di kode ini")
        self.ask("lanjut", llm, msgs)
        self.ask("jelaskan hasilnya", llm, msgs)
        self.assertEqual(llm.models_used, ["kuat-x", "kuat-x", "utama-x"])

    def test_tool_needed_goes_to_main_without_running_fast_models_call(self):
        self.models()
        call = {"role": "assistant", "content": "", "tool_calls": [tool_call("1", "remember", {"note": "jangan"})]}
        llm, msgs = self.ask("apa itu QRIS?", LLM(lambda m, ms: call if m == "cepat-x" else "dari utama"))
        self.assertEqual(llm.models_used, ["cepat-x", "utama-x"])
        self.assertEqual([m["role"] for m in msgs], ["system", "user", "assistant"])
        self.assertFalse(A.MEMORY_FILE.exists())

    def test_failure_falls_back_and_rests(self):
        self.models()
        llm = LLM(lambda m, ms: RuntimeError("HTTP 404") if m != "utama-x" else "ok")
        for t in ("bro", "apa itu QRIS?", "perbaiki bug di kode ini"):
            self.assertEqual(self.ask(t, llm)[1][-1]["content"], "ok")
        self.assertEqual(llm.models_used, ["cepat-x", "utama-x", "utama-x", "kuat-x", "utama-x"])

    def test_long_history_or_after_tools_stays_on_main(self):
        self.models()
        long = [{"role": "system", "content": ""}]
        for _ in range(4):
            long += [{"role": "user", "content": "x" * 3000}, {"role": "assistant", "content": "y" * 3000}]
        self.assertEqual(self.ask("apa itu QRIS?", msgs=long)[0].models_used, ["utama-x"])
        used = [{"role": "system", "content": ""}, {"role": "user", "content": "x"},
                {"role": "assistant", "content": "", "tool_calls": [tool_call("1", "read_file", {"path": "a"})]},
                {"role": "tool", "tool_call_id": "1", "content": "isi"}, {"role": "assistant", "content": "beres"}]
        self.assertEqual(self.ask("apa artinya?", msgs=used)[0].models_used, ["utama-x"])

    def test_pinned_role_model_and_marker_not_sent(self):
        self.models()
        llm = LLM()
        llm.pinned = True
        self.assertEqual(self.ask("bro", llm)[0].models_used, ["utama-x"])
        srv_body = {}

        def fake_open(req, timeout=0):
            srv_body["b"] = req.data.decode()
            raise OSError("cukup")
        real = A.LLM("http://uji/v1", "", "m")
        real.retries = 1
        with mock.patch.object(A.urllib.request, "urlopen", fake_open), self.assertRaises(RuntimeError):
            real.chat([{"role": "system", "content": "s", "_t": "kuat"}, {"role": "user", "content": "u"}], tools=[])
        self.assertNotIn("_t", srv_body["b"])


class TestMemory(Base):
    NOTES = "".join(f"- Catatan nomor {i}: pengguna suka sekali kopi hitam di pagi hari ya\n" for i in range(40))

    def short(self, model=None, messages=None):
        return "- Suka kopi hitam pagi; catatan " + " ".join(str(i) for i in range(40))

    def test_compacts_after_answer_once(self):
        A.MEMORY_FILE.write_text(self.NOTES)
        th = A.auto_compact(LLM(self.short))
        th.join(10)
        self.assertLess(len(A.MEMORY_FILE.read_text()), 200)
        baks = list(A.HOME.glob("memory.md.bak-*"))
        self.assertTrue(any(b.read_text() == self.NOTES for b in baks))
        A.MEMORY_FILE.write_text(self.NOTES)
        self.assertFalse(A.auto_compact_due())                  # paling sering sekali sehari

    def test_turn_triggers_and_new_note_not_lost(self):
        A.MEMORY_FILE.write_text(self.NOTES)

        def script(model, messages):
            if messages[0]["content"] == A.COMPACT_PROMPT:
                A.t_remember("catatan baru")                    # datang selagi model memadatkan
                return self.short()
            return "ok"
        before = set(A._threading.enumerate())
        self.ask("jelaskan apa itu QRIS", LLM(script))
        for th in set(A._threading.enumerate()) - before:
            th.join(10)
        text = A.MEMORY_FILE.read_text()
        self.assertIn("catatan baru", text)
        self.assertIn("Catatan nomor 39", text)                 # tidak ditimpa hasil yang sudah basi

    def test_not_due(self):
        A.MEMORY_FILE.write_text("- pendek\n")
        self.assertFalse(A.auto_compact_due())
        A.MEMORY_FILE.write_text(self.NOTES)
        self.assertTrue(A.auto_compact_due())
        with mock.patch.object(A, "over_budget", lambda: "harian"):
            self.assertFalse(A.auto_compact_due())
        os.environ["ARVE_AUTO_HEMAT"] = "0"
        self.assertFalse(A.auto_compact_due())


class TestCommand(Base):
    def test_command_and_api(self):
        self.assertIn("AKTIF", A.auto_command(""))
        self.assertIn("dimatikan", A.auto_command("off"))
        self.assertFalse(A.auto_on())
        self.assertIn("ARVE_AUTO_HEMAT=0", (A.HOME / ".env").read_text())
        code, _ = A.api_v1(None, "PATCH", "/api/v1/settings", {}, {"ARVE_AUTO_HEMAT": "1"})
        self.assertEqual((code, A.auto_on()), (200, True))

    def test_works_in_app_chat_without_model_call(self):
        path, llm = A.db_path(), LLM()
        for mode in ("agent", "ceo"):
            cid = A.DB.conv_create(path, "x", mode)
            tid = A.DB.task_add(path, "/hemat", mode, A.DB.PENDING, "/hemat", "api", "x")
            A.DB.task_link(path, tid, cid)
            A.chat_run(llm, cid, tid, "/hemat", mode, A.TaskStream.open(tid))
            t = A.DB.task_get(path, tid)
            self.assertEqual(t["status"], A.DB.COMPLETED)
            self.assertIn("Mode hemat otomatis AKTIF", t["result"])
        self.assertEqual(llm.log, [])

    def test_reset_forgets_earlier_messages_also_after_restart(self):
        path, llm = A.db_path(), LLM()
        cid = A.DB.conv_create(path, "x", "agent")
        A.DB.msg_add(path, cid, "user", "rahasia lama")
        A.DB.msg_add(path, cid, "assistant", "oke")

        def send(text):
            tid = A.DB.task_add(path, text, "chat", A.DB.PENDING, text, "api", "x")
            A.DB.task_link(path, tid, cid)
            A.DB.msg_add(path, cid, "user", text, task_id=tid)
            A.chat_run(llm, cid, tid, text, "agent", A.TaskStream.open(tid))
            return A.DB.task_get(path, tid)["result"]

        A.CONV_MSGS.pop(cid, None)
        self.assertIn("direset", send("/reset"))
        A.DB.msg_add(path, cid, "user", "pesan baru")
        A.DB.msg_add(path, cid, "assistant", "jawaban baru")
        A.DB.msg_add(path, cid, "user", "sekarang")
        A.CONV_MSGS.pop(cid, None)                          # seperti setelah server dimulai ulang
        seen = [m["content"] for m in A._conv_history(cid)[1:]]
        self.assertEqual(seen, ["pesan baru", "jawaban baru"])
        self.assertEqual(llm.log, [])

    def test_stop_command_cancels_this_conversation_only(self):
        path = A.db_path()
        mine, other = A.DB.conv_create(path, "a", "agent"), A.DB.conv_create(path, "b", "agent")

        def running(cid):
            tid = A.DB.task_add(path, "kerja", "chat", A.DB.PENDING, "kerja", "api", "x")
            A.DB.task_link(path, tid, cid)
            A.DB.task_update(path, tid, "x", status=A.DB.RUNNING, actor="agent")
            return tid

        a, b = running(mine), running(other)
        self.assertIn("Dihentikan", A.chat_stop(mine, 0))
        self.assertEqual(A.DB.task_get(path, a)["status"], A.DB.CANCELLED)
        self.assertEqual(A.DB.task_get(path, b)["status"], A.DB.RUNNING)
        A.DB.task_update(path, b, "x", status=A.DB.CANCELLED, actor="agent")
        self.assertIn("Tidak ada tugas", A.chat_stop(mine, 0))

    def test_split_and_redact(self):
        self.assertEqual(A.split_command("  /Status@bot  "), ("/status", ""))
        self.assertEqual(A.split_command("/etc/hosts isinya apa"), ("", ""))
        self.assertEqual(A.redact_command("/tavily tvly-abc12345"), "/tavily ••••")
        self.assertEqual(A.redact_command("/tavily off"), "/tavily off")
        self.assertEqual(A.redact_command("/mcp add x https://a.b/mcp?k=1 tok123456"), "/mcp add x ••••")


if __name__ == "__main__":
    unittest.main()
