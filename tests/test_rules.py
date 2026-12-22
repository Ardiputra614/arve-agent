"""Aturan izin tetap (jangan pernah / tanya dulu / tidak usah tanya), batas keras, dan kartu izin di chat."""
import json
import os
import sys
import threading
import time
import unittest

sys.path.insert(0, os.path.dirname(__file__))
from test_arve import A, TMP  # noqa: E402
from test_security import Base, Stub  # noqa: E402
from arve import rules as R  # noqa: E402


class Fake:
    readonly_tools = set()

    def __init__(self, name="github"):
        self.name, self.calls = name, []

    def call(self, tool, args):
        self.calls.append(tool)
        return "OK"


class TestRulesModule(unittest.TestCase):
    def setUp(self):
        self.home = TMP / f"rules-{self.id().split('.')[-1]}"
        self.home.mkdir(parents=True, exist_ok=True)
        (self.home / "rules.json").unlink(missing_ok=True)

    def test_strictest_wins(self):
        R.add(self.home, "allow", "github:*")
        R.add(self.home, "ask", "github:create_*")
        R.add(self.home, "never", "github:create_issue")
        self.assertEqual(R.decide(self.home, "github:list_repos")[0], "allow")
        self.assertEqual(R.decide(self.home, "github:create_branch")[0], "ask")
        self.assertEqual(R.decide(self.home, "github:create_issue")[0], "never")
        self.assertIsNone(R.decide(self.home, "buffer:create_post")[0])

    def test_shell_prefix_and_normalize(self):
        R.add(self.home, "allow", "shell:npm   test")
        self.assertEqual(R.decide(self.home, "shell:npm test -- --watch=false")[0], "allow")
        self.assertIsNone(R.decide(self.home, "shell:npm testx")[0])
        self.assertIsNone(R.decide(self.home, "npm test")[0])      # tool bawaan bukan shell
        self.assertEqual(R.clean_pattern("github__create_branch"), "github:create_branch")

    def test_same_pattern_replaced_and_too_wide_refused(self):
        R.add(self.home, "allow", "write_file")
        R.add(self.home, "never", "write_file")
        self.assertEqual([r["action"] for r in R.load(self.home)], ["never"])
        for bad in ("*", "shell:*", "", "*:*"):
            with self.assertRaises(ValueError):
                R.add(self.home, "allow", bad)

    def test_file_private(self):
        R.add(self.home, "ask", "write_file")
        self.assertEqual(oct((self.home / "rules.json").stat().st_mode & 0o777), "0o600")

    def test_hard_limits(self):
        hard = ["github:delete_repository", "github:deleteRepo", "stripe:create_payment", "github:add_collaborator",
                "shell:rm -rf build", "shell:git push --force origin main", "shell:git reset --hard HEAD~1",
                "shell:gh repo delete x/y", "shell:passwd root", "bank:transfer_funds"]
        for k in hard:
            self.assertIsNotNone(R.hard_limit(k), k)
        for k in ("github:create_branch", "github:list_branches", "shell:npm test", "write_file", "buffer:create_post",
                  "github:push_files", "shell:ls -la"):
            self.assertIsNone(R.hard_limit(k), k)
        self.assertEqual(R.hard_limit("github:update_repository", '{"visibility": "public"}'), "keamanan akun")
        self.assertIsNone(R.hard_limit("write_file", '{"content": "{\\"private\\": false}"}'))

    def test_suggest(self):
        self.assertEqual(R.suggest("shell:git commit -m x"), "shell:git commit")
        self.assertEqual(R.suggest("shell:pytest -q"), "shell:pytest")
        self.assertIsNone(R.suggest("shell:ls | sh"))
        self.assertIsNone(R.suggest("github:delete_branch"))
        self.assertEqual(R.suggest("github:create_branch"), "github:create_branch")


class TestRulesInAgent(Base):
    def setUp(self):
        super().setUp()
        A.HOME.mkdir(parents=True, exist_ok=True)
        (A.HOME / "rules.json").unlink(missing_ok=True)
        self.saved_mode = os.environ.pop("ARVE_APPROVAL", None)

    def tearDown(self):
        (A.HOME / "rules.json").unlink(missing_ok=True)
        if self.saved_mode is not None:
            os.environ["ARVE_APPROVAL"] = self.saved_mode
        else:
            os.environ.pop("ARVE_APPROVAL", None)
        for k in [k for k in A.MCP_TOOLS if k.startswith("github__")]:
            A.MCP_TOOLS.pop(k)
        super().tearDown()

    def mcp(self, tool, readonly=False):
        cl = Fake()
        A.MCP_TOOLS["github__" + tool] = (cl, tool, {"annotations": {"readOnlyHint": readonly}})
        return cl

    def test_never_blocks_even_readonly_without_asking(self):
        cl = self.mcp("list_branches", readonly=True)
        R.add(A.HOME, "never", "github:list_branches")
        out = self.call("github__list_branches")
        self.assertIn("aturan tetap", out)
        self.assertEqual((cl.calls, self.ui.asked), ([], []))

    def test_ask_rule_asks_for_readonly(self):
        cl = self.mcp("list_branches", readonly=True)
        R.add(A.HOME, "ask", "github:list_*")
        self.call("github__list_branches")
        self.assertEqual(len(self.ui.asked), 1)
        self.assertEqual(cl.calls, ["list_branches"])

    def test_ask_rule_on_builtin_read_tool_asks_once(self):
        R.add(A.HOME, "ask", "read_file")
        self.assertIn("print('ok')", self.call("read_file", path="app.py"))
        self.assertEqual(len(self.ui.asked), 1)

    def test_allow_rule_skips_question(self):
        cl = self.mcp("create_branch")
        R.add(A.HOME, "allow", "github:create_branch")
        self.call("github__create_branch", name="fitur")
        self.assertEqual((cl.calls, self.ui.asked), (["create_branch"], []))

    def test_without_rule_write_still_asks(self):
        self.mcp("create_branch")
        self.call("github__create_branch", name="fitur")
        self.assertEqual(len(self.ui.asked), 1)

    def test_hard_limit_beats_allow_rule_and_mode_all(self):
        os.environ["ARVE_APPROVAL"] = "all"
        self.mcp("delete_repository")
        R.add(A.HOME, "allow", "github:*")
        self.call("github__delete_repository", repo="x")
        self.assertEqual(len(self.ui.asked), 1)
        self.assertEqual(A.CONFIRM_CTX.get("hard"), "hapus data")
        self.assertIsNone(A.CONFIRM_CTX.get("pattern"))          # tidak ada tombol "selalu izinkan"

    def test_hard_limit_shell_in_mode_all(self):
        os.environ["ARVE_APPROVAL"] = "all"
        self.ui.answer = False
        self.call("run_shell", command="rm -rf build")
        self.assertEqual(len(self.ui.asked), 1)

    def test_never_beats_hard_limit(self):
        self.mcp("delete_repository")
        R.add(A.HOME, "never", "github:delete_*")
        self.assertIn("DITOLAK", self.call("github__delete_repository"))
        self.assertEqual(self.ui.asked, [])

    def test_allow_rule_not_used_by_scheduled_job(self):
        self.mcp("create_branch")
        R.add(A.HOME, "allow", "github:create_branch")
        job = A.JobUI({"id": 1, "perms": "", "prompt": "x"})
        saved, A.UI = A.UI, job
        try:
            out = self.call("github__create_branch")
        finally:
            A.UI = saved
        self.assertIn("MENUNGGU PERSETUJUAN", out)

    def test_hard_limit_not_auto_allowed_by_job_perms(self):
        job = A.JobUI({"id": 2, "perms": "write,shell", "prompt": "x"})
        job.perms = {"write", "shell"}
        saved, A.UI = A.UI, job
        try:
            out = self.call("run_shell", command="git reset --hard HEAD")
        finally:
            A.UI = saved
        self.assertIn("MENUNGGU PERSETUJUAN", out)

    def test_tool_never_and_ask_saved_directly_allow_needs_yes(self):
        self.ui.answer = False
        self.assertIn("OK", self.call("permission_rules", action="add", rule="never", pattern="github:create_issue"))
        self.assertEqual(self.ui.asked, [])
        self.assertIn("Ditolak", self.call("permission_rules", action="add", rule="allow", pattern="github:create_branch"))
        self.assertEqual(len(self.ui.asked), 1)
        os.environ["ARVE_APPROVAL"] = "all"                    # walau mode all, tetap ditanya (batas keras)
        self.call("permission_rules", action="add", rule="allow", pattern="shell:npm test")
        self.assertEqual(len(self.ui.asked), 2)
        self.assertIn("batas keras", self.call("permission_rules", action="add", rule="allow",
                                               pattern="github:delete_repository"))
        self.assertEqual([r["pattern"] for r in R.load(A.HOME)], ["github:create_issue"])

    def test_tool_remove_stricter_rule_needs_yes(self):
        r = R.add(A.HOME, "never", "github:create_issue")
        self.ui.answer = False
        self.assertIn("Ditolak", self.call("permission_rules", action="remove", id=r["id"]))
        self.ui.answer = True
        self.assertIn("dihapus", self.call("permission_rules", action="remove", id=r["id"]))
        self.assertEqual(R.load(A.HOME), [])

    def test_tool_is_deferred_and_excluded_from_jobs(self):
        self.assertIn("permission_rules", A.DEFERRED_TOOLS)
        self.assertIn("permission_rules", A.JOB_EXCLUDE)
        self.assertIn("permission_rules", A.enable_tools_for("tidak usah tanya untuk buat branch"))


class TestFreeMode(Base):
    def setUp(self):
        super().setUp()
        A.HOME.mkdir(parents=True, exist_ok=True)
        (A.HOME / "rules.json").unlink(missing_ok=True)
        R.free_off(A.HOME)

    def tearDown(self):
        R.free_off(A.HOME)
        (A.HOME / "rules.json").unlink(missing_ok=True)
        A.MCP_TOOLS.pop("github__create_branch", None)
        A.MCP_TOOLS.pop("github__delete_repository", None)
        super().tearDown()

    def test_free_mode_skips_questions_but_not_hard_limits(self):
        A.MCP_TOOLS["github__create_branch"] = (Fake(), "create_branch", {})
        A.MCP_TOOLS["github__delete_repository"] = (Fake(), "delete_repository", {})
        R.free_set(A.HOME, None)
        self.call("github__create_branch")
        self.assertEqual(self.ui.asked, [])
        self.call("github__delete_repository")
        self.assertEqual(len(self.ui.asked), 1)

    def test_ask_and_never_rules_still_hold(self):
        A.MCP_TOOLS["github__create_branch"] = (Fake(), "create_branch", {})
        R.free_set(A.HOME, 10)
        R.add(A.HOME, "ask", "github:create_branch")
        self.call("github__create_branch")
        self.assertEqual(len(self.ui.asked), 1)

    def test_not_for_scheduled_jobs(self):
        A.MCP_TOOLS["github__create_branch"] = (Fake(), "create_branch", {})
        R.free_set(A.HOME, None)
        saved, A.UI = A.UI, A.JobUI({"id": 3, "perms": [], "prompt": "x"})
        try:
            self.assertIn("MENUNGGU PERSETUJUAN", self.call("github__create_branch"))
        finally:
            A.UI = saved

    def test_background_tasks_and_sub_agents(self):
        """Sejak 2.7.0 semua kerja jalan di latar belakang: Mode bebas juga berlaku di sana dan di sub-agent-nya."""
        A.MCP_TOOLS["github__create_branch"] = (Fake(), "create_branch", {})
        A.MCP_TOOLS["github__delete_repository"] = (Fake(), "delete_repository", {})
        asked = []

        class Rec(A.BgUI):
            def confirm(self, what):
                asked.append(what)
                return True
        R.free_set(A.HOME, None)
        saved = A.UI
        try:
            for ui in (Rec(None), A.SubUI(Rec(None), "dev")):
                A.UI = ui
                self.call("github__create_branch")
                self.assertEqual(asked, [])
                self.call("github__delete_repository")       # batas keras tetap ditanya
                self.assertEqual(len(asked), 1)
                asked.clear()
            A.UI = A.SubUI(A.JobUI({"id": 3, "perms": [], "prompt": "x"}), "dev")
            self.assertTrue(A.autonomous_ui())
        finally:
            A.UI = saved

    def test_prompt_states_real_permission_settings(self):
        p = A.system_prompt()
        self.assertIn("Mode bebas mati", p)
        self.assertNotIn("Jangan mengarang", p)            # hemat token: penjelasan panjang hanya saat membahas izin
        A.enable_tools_for("kenapa harus minta izin terus?")
        self.addCleanup(A.ENABLED_EXTRA.clear)
        self.assertIn("Jangan mengarang", A.system_prompt())
        R.free_set(A.HOME, None)
        self.assertIn("Mode bebas aktif sampai dimatikan", A.system_prompt())
        self.assertIn("tugas latar belakang", A.rules_text())

    def test_expiry_and_limits(self):
        st = R.free_set(A.HOME, 10)
        self.assertTrue(st["on"])
        self.assertAlmostEqual(st["until"], time.time() + 600, delta=5)
        (A.HOME / "free_mode.json").write_text(json.dumps({"on": True, "until": time.time() - 1}))
        self.assertFalse(R.free_get(A.HOME)["on"])
        with self.assertRaises(ValueError):
            R.free_set(A.HOME, 0)
        self.assertFalse(R.free_off(A.HOME)["on"])


class TestChatCard(Base):
    """ApiUI: kartu izin membawa pola 'Selalu izinkan' dan jawaban 'r' menyimpan aturan."""
    def setUp(self):
        super().setUp()
        (A.HOME / "rules.json").unlink(missing_ok=True)

    def tearDown(self):
        (A.HOME / "rules.json").unlink(missing_ok=True)
        A.MCP_TOOLS.pop("github__create_branch", None)
        super().tearDown()

    def _run(self, answer, tool="create_branch"):
        class S:
            tid, events = 77, []
            def emit(self, ev, **d):
                self.events.append((ev, d))
        s = S()
        ui = A.ApiUI(s)
        cl = Fake()
        A.MCP_TOOLS["github__" + tool] = (cl, tool, {})
        saved, A.UI = A.UI, ui
        orig = A.DB.task_update
        A.DB.task_update = lambda *a, **k: None

        def answer_later():
            for _ in range(200):
                if A.CHAT_CONFIRM:
                    c = next(iter(A.CHAT_CONFIRM.values()))
                    self.card = A.pending_ask(77)
                    A.chat_confirm(77, c["id"], answer)
                    return
                time.sleep(0.01)
        th = threading.Thread(target=answer_later)
        th.start()
        try:
            out = self.call("github__" + tool)
        finally:
            th.join()
            A.UI = saved
            A.DB.task_update = orig
            A.MCP_TOOLS.pop("github__" + tool, None)
        return out, s.events, cl

    def test_always_allow_saves_rule(self):
        out, ev, cl = self._run("r")
        req = [d for e, d in ev if e == "approval.required"][0]
        self.assertEqual(req["rule_pattern"], "github:create_branch")
        self.assertEqual(self.card["rule_pattern"], "github:create_branch")
        self.assertEqual(cl.calls, ["create_branch"])
        self.assertEqual(R.decide(A.HOME, "github:create_branch")[0], "allow")

    def test_hard_limit_card_has_no_always_and_r_counts_once(self):
        out, ev, cl = self._run("r", tool="delete_branch")
        req = [d for e, d in ev if e == "approval.required"][0]
        self.assertIsNone(req["rule_pattern"])
        self.assertEqual(req["hard_limit"], "hapus data")
        self.assertEqual(cl.calls, ["delete_branch"])
        self.assertEqual(R.load(A.HOME), [])


if __name__ == "__main__":
    unittest.main()
