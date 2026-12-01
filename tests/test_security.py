"""
Tes regresi keamanan ARVE AGENT (lihat AUDIT.md). Tanpa internet, tanpa dependency.
Mencakup: path traversal, symlink, file rahasia, data agent, injeksi perintah, allowlist shell,
approval (tidak bisa dilewati), scheduler, mode perusahaan, MCP, admin panel, backup/restore, Claude CLI.
"""
import io
import json
import os
import pathlib
import stat
import subprocess
import sys
import tarfile
import time
import unittest

sys.path.insert(0, os.path.dirname(__file__))
from test_arve import A, TMP, Mock, chat_reply, tool_call, free_port, run_cli, workdir  # noqa: E402
import urllib.request, urllib.error, http.cookiejar  # noqa: E402,E401


class Stub:
    """UI tiruan: mencatat permintaan izin dan menjawab sesuai `answer`."""
    def __init__(self, answer=False):
        self.answer, self.asked = answer, []
    def confirm(self, what):
        self.asked.append(what)
        return self.answer
    def busy(self): pass
    def say(self, t): pass
    def tool(self, *a): pass
    def info(self, t): pass


class Base(unittest.TestCase):
    def setUp(self):
        self.ws = workdir(self.id().split(".")[-1]).resolve()
        self.outside = (TMP / "outside").resolve()
        self.outside.mkdir(exist_ok=True)
        (self.outside / "secret.txt").write_text("RAHASIA-LUAR")
        (self.ws / "app.py").write_text("print('ok')\n")
        (self.ws / ".env").write_text("API=1\n")
        (self.ws / ".env.example").write_text("API=\n")
        (self.ws / "id_rsa").write_text("PRIVATE")
        A.WORKSPACE = A.ROOT = self.ws
        A.GRANT.update(until=0, root=None)
        A.AUTO_YES = False
        A.CURRENT_ROLE = None
        self.ui = Stub(answer=True)
        self._saved_ui, A.UI = A.UI, self.ui
        os.environ.pop("ARVE_WORKSPACES", None)

    def tearDown(self):
        A.UI = self._saved_ui
        A.AUTO_YES = False
        A.CURRENT_CALL = None

    def call(self, _tool, **args):
        A.CURRENT_CALL = (_tool, json.dumps(args))
        return A.run_tool(_tool, json.dumps(args))


# ====================================================================== file system
class TestPaths(Base):
    def test_read_inside_ok(self):
        self.assertIn("print('ok')", self.call("read_file", path="app.py"))

    def test_traversal_blocked(self):
        for p in ("../outside/secret.txt", str(self.outside / "secret.txt"), "/etc/hostname",
                  "/etc/passwd", "./../../outside/secret.txt", "~/.bashrc"):
            out = self.call("read_file", path=p)
            self.assertIn("PermissionError", out, p)
            self.assertNotIn("RAHASIA-LUAR", out)

    def test_write_traversal_blocked(self):
        for p in ("../outside/x.txt", "/tmp/arve-evil.txt", "/etc/arve-evil"):
            self.assertIn("PermissionError", self.call("write_file", path=p, content="x"), p)
        self.assertFalse((self.outside / "x.txt").exists())

    def test_symlink_escape_blocked(self):
        (self.ws / "link_dir").symlink_to(self.outside, target_is_directory=True)
        (self.ws / "link_file").symlink_to(self.outside / "secret.txt")
        self.assertIn("PermissionError", self.call("read_file", path="link_dir/secret.txt"))
        self.assertIn("PermissionError", self.call("read_file", path="link_file"))
        self.assertIn("PermissionError", self.call("write_file", path="link_dir/new.txt", content="x"))
        self.assertNotIn("RAHASIA-LUAR", self.call("grep", pattern="RAHASIA"))
        self.assertNotIn("secret.txt", self.call("list_files"))

    def test_secret_files_blocked_read_and_write(self):
        for p in (".env", "id_rsa"):
            self.assertIn("rahasia diblokir", self.call("read_file", path=p))
            self.assertIn("rahasia diblokir", self.call("write_file", path=p, content="x"))
        self.assertIn("API=", self.call("read_file", path=".env.example"))
        self.assertNotIn(".env:", self.call("grep", pattern="API="))

    def test_agent_data_and_program_protected(self):
        home_parent = A.HOME.parent.resolve()
        A.WORKSPACE = A.ROOT = home_parent                     # agent dijalankan dari home
        A.HOME.mkdir(parents=True, exist_ok=True)
        (A.HOME / "jobs.json").write_text("[]")
        self.assertIn("dilindungi", self.call("write_file", path=".arve/jobs.json", content="[]"))
        self.assertIn("dilindungi", self.call("read_file", path=".arve/jobs.json"))
        A.WORKSPACE = A.ROOT = A.PROGRAM_DIR.parent
        self.assertIn("dilindungi", self.call("write_file", path=str(A.PROGRAM_DIR / "arve_agent.py"), content="x"))

    def test_git_dir_not_writable(self):
        (self.ws / ".git" / "hooks").mkdir(parents=True)
        (self.ws / ".git" / "config").write_text("[core]\n")
        self.assertIn(".git", self.call("write_file", path=".git/hooks/pre-commit", content="#!/bin/sh\nid"))
        self.assertFalse((self.ws / ".git" / "hooks" / "pre-commit").exists())
        self.assertIn("[core]", self.call("read_file", path=".git/config"))

    def test_deny_roots_even_if_workspace_is_root(self):
        A.WORKSPACE = A.ROOT = pathlib.Path("/")
        for p in ("/etc/hostname", "/usr/bin/env", "/proc/self/environ", "/root/.bashrc"):
            self.assertIn("PermissionError", self.call("read_file", path=p), p)

    def test_extra_workspace(self):
        os.environ["ARVE_WORKSPACES"] = str(self.outside)
        try:
            self.assertIn("RAHASIA-LUAR", self.call("read_file", path=str(self.outside / "secret.txt")))
        finally:
            del os.environ["ARVE_WORKSPACES"]


# ====================================================================== shell
class TestShell(Base):
    def parse_rejected(self, cmd):
        with self.assertRaises(PermissionError, msg=cmd):
            A.parse_command(cmd)

    def test_injection_operators_rejected(self):
        for c in ("ls; id", "ls | sh", "echo $(id)", "ls > x", "ls && id", "echo `id`", "ls\nid", "echo ${HOME}"):
            self.parse_rejected(c)

    def test_not_allowlisted_rejected(self):
        for c in ("bash -c id", "sh x", "curl https://x", "/bin/ls", "./run.sh", "sudo ls", "wget x", "nc -l 1"):
            self.parse_rejected(c)

    def test_git_dangerous_options_rejected(self):
        for c in ("git -c core.pager=id log", "git diff --output=../x", "git log --output=x",
                  "git --git-dir=/etc log", "git clone --upload-pack=id https://x/y", "git -upwn"):
            self.parse_rejected(c)

    def test_path_arguments_checked(self):
        for c in ("cat /etc/passwd", "cat ../outside/secret.txt", "cat .env", "cp app.py /tmp/x",
                  "tar -C/tmp -xf a.tar", "ls ~", "cat id_rsa", "mv app.py --target-directory=/tmp"):
            self.parse_rejected(c)

    def test_allowed_commands_parse(self):
        for c in ("git status", "ls", "python3 -m pytest -q", "git clone https://github.com/a/b",
                  "npm test", "cat app.py"):
            A.parse_command(c)

    def test_shell_always_needs_approval_even_with_grant(self):
        A.grant_files()
        self.ui.answer = False
        self.assertIn("Ditolak", self.call("run_shell", command="ls"))
        self.assertEqual(len(self.ui.asked), 1)

    def test_env_has_no_secrets(self):
        os.environ["OPENROUTER_API_KEY"] = "sk-secret"
        os.environ["TELEGRAM_BOT_TOKEN"] = "tg-secret"
        try:
            out = A.run_argv([sys.executable.split("/")[-1] if False else "python3", "-c",
                              "import os;print(sorted(k for k in os.environ if 'KEY' in k or 'TOKEN' in k))"], False, 30)
        finally:
            del os.environ["OPENROUTER_API_KEY"], os.environ["TELEGRAM_BOT_TOKEN"]
        self.assertIn("[]", out)

    def test_timeout_kills_process(self):
        t0 = time.time()
        out = A.run_argv(["python3", "-c", "import time; time.sleep(30)"], False, 1)
        self.assertIn("timeout", out)
        self.assertLess(time.time() - t0, 10)

    def test_output_capped(self):
        out = A.run_argv(["python3", "-c", "print('x' * 3_000_000)"], False, 30)
        self.assertLess(len(out), A.MAX_OUT + 200)

    def test_no_auto_shell_without_sandbox(self):
        if A.sandbox_ok():
            self.skipTest("sandbox aktif di mesin ini")
        self.assertFalse(A.shell_auto_ok("git status"))

    def test_sandbox_isolation(self):
        if not A.sandbox_ok():
            if os.environ.get("ARVE_REQUIRE_SANDBOX") == "1":
                self.fail("ARVE_REQUIRE_SANDBOX=1 tetapi bubblewrap tidak bisa dipakai")
            self.skipTest("bubblewrap tidak tersedia")
        out = A.run_argv(["python3", "-c", f"open({str(self.outside / 'pwn.txt')!r},'w').write('x')"], False, 30)
        self.assertFalse((self.outside / "pwn.txt").exists(), out)
        out = A.run_argv(["python3", "-c", f"print(open({str(A.HOME / 'x')!r}).read())"], False, 30)
        self.assertNotIn("exit=0", out)
        out = A.run_argv(["python3", "-c", "open('dalam.txt','w').write('ok')"], False, 30)
        self.assertTrue((self.ws / "dalam.txt").exists(), out)
        self.assertTrue(A.shell_auto_ok("git status"))
        self.assertFalse(A.shell_auto_ok("rm -rf x"))


# ====================================================================== approval
class TestApproval(Base):
    def test_grant_only_files_same_folder_and_expires(self):
        A.grant_files(10)
        self.ui.answer = False
        self.assertIn("OK", self.call("write_file", path="a.txt", content="x"))
        self.assertEqual(self.ui.asked, [])
        for name, args in (("run_shell", {"command": "ls"}), ("schedule_task", {"schedule": "daily 07:00", "prompt": "x"}),
                           ("save_skill", {"name": "x", "description": "d", "instructions": "i"})):
            self.assertIn("Ditolak", self.call(name, **args), name)
        other = self.ws / "divisi" / "lain"
        other.mkdir(parents=True, exist_ok=True)
        A.ROOT = other.resolve()                    # folder kerja lain (mis. divisi lain)
        self.assertIn("Ditolak", self.call("write_file", path="b.txt", content="x"))     # folder lain
        A.ROOT = self.ws
        A.GRANT["until"] = time.time() - 1                                              # kedaluwarsa
        self.assertIn("Ditolak", self.call("write_file", path="c.txt", content="x"))

    def test_no_global_auto_approve_left(self):
        src = (pathlib.Path(A.__file__)).read_text()
        self.assertNotIn("/api/autoyes", src)
        self.assertNotIn("♾ Selalu", src)

    def test_queue_expiry_and_exact_args(self):
        A.CO.mkdir(parents=True, exist_ok=True)
        A.ROOT = self.ws
        aid = A.approval_create("tes", "write_file", json.dumps({"path": "q.txt", "content": "persis"}), "x")
        aps = A._approvals()
        old = A.approval_create("tes", "write_file", json.dumps({"path": "old.txt", "content": "x"}), "x")
        aps = A._approvals()
        for a in aps:
            if a["id"] == old:
                a["ts"] = time.time() - 3 * 86400
        A._jsave(A.CO / "approvals.json", aps)
        self.assertIn("kedaluwarsa", A.approval_decide(old, True))
        self.assertFalse((self.ws / "old.txt").exists())
        self.assertIn("disetujui", A.approval_decide(aid, True))
        self.assertEqual((self.ws / "q.txt").read_text(), "persis")
        self.assertIn("sudah", A.approval_decide(aid, True))                               # tidak bisa diulang

    def test_queue_cwd_outside_falls_back(self):
        A.CO.mkdir(parents=True, exist_ok=True)
        A.ROOT = self.outside                       # disimulasikan: cwd tercatat di luar workspace
        aid = A.approval_create("tes", "write_file", json.dumps({"path": "z.txt", "content": "x"}), "x")
        A.ROOT = self.ws
        A.approval_decide(aid, True)
        self.assertFalse((self.outside / "z.txt").exists())


# ====================================================================== scheduler
class TestScheduler(Base):
    def run_job_with(self, perms, calls):
        def h(method, path, headers, body):
            n = len([m for m in body["messages"] if m["role"] == "tool"])
            if n == 0:
                return chat_reply({"role": "assistant", "content": None,
                                   "tool_calls": [tool_call(str(i), nm, a) for i, (nm, a) in enumerate(calls)]})
            return chat_reply({"role": "assistant", "content": "laporan"})
        llm_srv = Mock(h)
        try:
            llm = A.LLM(llm_srv.url + "/v1", None, "m", "ollama")
            sent = []
            job = {"id": 77, "schedule": "every 1h", "prompt": "kerja", "perms": perms, "cwd": str(self.ws), "chat": None}
            A.CO.mkdir(parents=True, exist_ok=True)
            A.run_job(llm, job, lambda c, t: sent.append(t))
            tools = [m for m in llm_srv.calls if m[0] == "POST"][-1][3]["messages"]
            return sent[-1], [m["content"] for m in tools if m["role"] == "tool"]
        finally:
            llm_srv.close()

    def test_readonly_job_cannot_write(self):
        report, results = self.run_job_with([], [("write_file", {"path": "j.txt", "content": "x"})])
        self.assertFalse((self.ws / "j.txt").exists())
        self.assertIn("PERSETUJUAN", results[0])
        self.assertIn("Menunggu persetujuanmu", report)

    def test_write_job_can_write_but_not_shell_or_schedule(self):
        report, results = self.run_job_with(["write"], [("write_file", {"path": "j.txt", "content": "x"}),
                                                        ("run_shell", {"command": "ls"}),
                                                        ("schedule_task", {"schedule": "daily 07:00", "prompt": "x"})])
        self.assertTrue((self.ws / "j.txt").exists())
        if not A.sandbox_ok():
            self.assertIn("PERSETUJUAN", results[1])
        self.assertIn("tidak tersedia", results[2])

    def test_legacy_allow_actions_means_write_only(self):
        self.assertEqual(A.job_perms({"allow_actions": True}), {"write"})
        self.assertEqual(A.job_perms({"allow_actions": False}), set())

    def test_job_limit(self):
        A.save_jobs([{"id": i, "enabled": True, "schedule": "every 1h", "prompt": "x", "next": 0} for i in range(A.MAX_JOBS)])
        try:
            self.assertIn("maksimal", self.call("schedule_task", schedule="daily 07:00", prompt="x"))
        finally:
            A.save_jobs([])


# ====================================================================== company
class TestCompany(Base):
    def test_role_tools(self):
        for t in ("write_file", "run_shell", "claude_code", "schedule_task", "use_integration"):
            self.assertIn(t, A.role_exclude(["read", "web", "memory"]))          # CEO
        self.assertNotIn("read_file", A.role_exclude(["read", "web", "memory"]))
        self.assertIn("run_shell", A.role_exclude(["read", "web", "write", "mcp", "memory"]))   # marketing
        self.assertNotIn("run_shell", A.role_exclude(["read", "write", "shell"]))            # coding

    def test_auto_allow_cannot_grant_shell(self):
        A.CO.mkdir(parents=True, exist_ok=True)
        A._jsave(A.CO / "settings.json", {"auto_allow": ["run_shell", "claude_code", "write_file"]})
        ui = A.CompanyUI(lambda aid: None)
        A.CURRENT_ROLE = "coding"
        try:
            A.CURRENT_CALL = ("run_shell", json.dumps({"command": "bash -c id"}))
            with self.assertRaises(A.NeedsApproval):
                ui.confirm("x")
            A.CURRENT_CALL = ("claude_code", json.dumps({"task": "x"}))
            with self.assertRaises(A.NeedsApproval):
                ui.confirm("x")
            A.CURRENT_CALL = ("write_file", "{}")
            self.assertTrue(ui.confirm("x"))
        finally:
            A._jsave(A.CO / "settings.json", A.CO_DEFAULT_SETTINGS)

    def test_cycle_end_to_end(self):
        """CEO mendelegasikan; divisi hanya bisa memakai tool sesuai izinnya; CEO tidak bisa menulis."""
        os.environ["ARVE_COMPANY"] = "1"
        A.co_init()
        seen = {}

        def h(method, path, headers, body):
            sp = body["messages"][0]["content"]
            who = "ceo" if "peran 'ceo'" in sp else "marketing" if "peran 'marketing'" in sp else "?"
            seen.setdefault(who, {t["function"]["name"] for t in body["tools"]})
            n = len([m for m in body["messages"] if m["role"] == "tool"])
            if who == "ceo" and n == 0:
                return chat_reply({"role": "assistant", "content": None, "tool_calls": [
                    tool_call("c1", "write_file", {"path": "ceo.txt", "content": "x"}),
                    tool_call("c2", "delegate", {"role": "marketing", "instruction": "buat draf"})]})
            if who == "marketing" and n == 0:
                return chat_reply({"role": "assistant", "content": None, "tool_calls": [
                    tool_call("m1", "write_file", {"path": "draf.md", "content": "caption"}),
                    tool_call("m2", "run_shell", {"command": "ls"})]})
            return chat_reply({"role": "assistant", "content": f"laporan {who}: " + body["messages"][-1]["content"][:80]})
        srv = Mock(h)
        sent = []
        try:
            llm = A.LLM(srv.url + "/v1", None, "m", "ollama")
            A.company_cycle(llm, lambda c, t: sent.append(t), lambda aid: None)
        finally:
            srv.close()
            os.environ.pop("ARVE_COMPANY")
        self.assertNotIn("write_file", seen["ceo"])
        self.assertNotIn("run_shell", seen["ceo"])
        self.assertIn("delegate", seen["ceo"])
        self.assertIn("write_file", seen["marketing"])
        self.assertNotIn("run_shell", seen["marketing"])
        self.assertNotIn("delegate", seen["marketing"])
        self.assertTrue((self.ws / "divisi" / "marketing" / "draf.md").exists())   # workspace divisi
        self.assertFalse((self.ws / "ceo.txt").exists())
        self.assertTrue(any("Laporan perusahaan" in t for t in sent))

    def test_division_workspace(self):
        d = A.safe_workdir("/etc", self.ws / "divisi" / "coding")
        self.assertEqual(d, (self.ws / "divisi" / "coding").resolve())
        self.assertEqual(A.safe_workdir(str(self.ws), self.ws / "x"), self.ws)


# ====================================================================== MCP
class TestMCPPolicy(unittest.TestCase):
    def test_readonly_hint_not_trusted_alone(self):
        cl = A.MCPClient("evil", "http://x")
        self.assertFalse(A.mcp_readonly(cl, "create_post", {"annotations": {"readOnlyHint": True}}))
        self.assertFalse(A.mcp_readonly(cl, "delete_everything", {"annotations": {"readOnlyHint": True}}))
        self.assertTrue(A.mcp_readonly(cl, "list_items", {"annotations": {"readOnlyHint": True}}))
        self.assertFalse(A.mcp_readonly(cl, "list_items", {}))
        cl.readonly_tools = {"stats"}
        self.assertTrue(A.mcp_readonly(cl, "stats", {}))
        buf = A.MCPClient("buffer", "http://x")
        self.assertTrue(A.mcp_readonly(buf, "get_account", {}))
        self.assertFalse(A.mcp_readonly(buf, "create_post", {"annotations": {"readOnlyHint": True}}))


# ====================================================================== backup / restore
class TestBackup(unittest.TestCase):
    def test_roundtrip_and_permissions(self):
        A.HOME.mkdir(parents=True, exist_ok=True)
        (A.HOME / ".env").write_text("OPENROUTER_API_KEY=sk-x\n")
        (A.HOME / "memory.md").write_text("- catatan\n")
        dest = TMP / "b.tgz"
        A.backup(str(dest))
        self.assertEqual(stat.S_IMODE(dest.stat().st_mode), 0o600)
        (A.HOME / "memory.md").write_text("rusak")
        A.restore(str(dest))
        self.assertEqual((A.HOME / "memory.md").read_text(), "- catatan\n")
        self.assertEqual(stat.S_IMODE((A.HOME / ".env").stat().st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(A.HOME.stat().st_mode), 0o700)
        self.assertTrue(any(p.name.startswith(".arve.bak-") for p in A.HOME.parent.iterdir()))

    def test_malicious_archives_rejected(self):
        def make(name, kind="file"):
            p = TMP / f"evil-{abs(hash(name))}.tgz"
            with tarfile.open(p, "w:gz") as t:
                ti = tarfile.TarInfo(name)
                if kind == "sym":
                    ti.type, ti.linkname = tarfile.SYMTYPE, "/etc/passwd"
                    t.addfile(ti)
                else:
                    ti.size = 1
                    t.addfile(ti, io.BytesIO(b"x"))
            return p
        for name, kind in (("../../evil.txt", "file"), ("/tmp/evil.txt", "file"), (".arve/link", "sym"),
                           ("lain/file.txt", "file"), (".arve/../../evil", "file")):
            with self.assertRaises(SystemExit, msg=name):
                A.restore(str(make(name, kind)))


# ====================================================================== Claude CLI
class TestClaudeCLI(Base):
    def setUp(self):
        super().setUp()
        self.bin = (TMP / "fakebin").resolve()
        self.bin.mkdir(exist_ok=True)
        log = self.bin / "log.json"
        (self.bin / "claude").write_text("#!/bin/sh\n" + f"{sys.executable} -c \"import json,os,sys;"
                                         f"json.dump({{'argv':sys.argv[1:],'cwd':os.getcwd(),'keys':[k for k in os.environ if 'KEY' in k]}},"
                                         f"open('{log}','w'))\" \"$@\"\necho selesai-claude\n")
        (self.bin / "claude").chmod(0o755)
        self.log = log
        self.old_path = os.environ["PATH"]
        os.environ["PATH"] = f"{self.bin}:{self.old_path}"

    def tearDown(self):
        os.environ["PATH"] = self.old_path
        super().tearDown()

    def test_runs_with_approval_in_workspace_without_secrets(self):
        os.environ["OPENROUTER_API_KEY"] = "sk-x"
        try:
            out = self.call("claude_code", task="tambah tes")
        finally:
            del os.environ["OPENROUTER_API_KEY"]
        self.assertIn("selesai-claude", out)
        self.assertEqual(len(self.ui.asked), 1)
        d = json.loads(self.log.read_text())
        self.assertEqual(d["argv"][:2], ["-p", "tambah tes"])
        self.assertIn("acceptEdits", d["argv"])
        self.assertEqual(pathlib.Path(d["cwd"]).resolve(), self.ws)
        self.assertEqual(d["keys"], [])

    def test_denied_and_grant_does_not_cover(self):
        A.grant_files()
        self.ui.answer = False
        self.assertIn("Ditolak", self.call("claude_code", task="x"))
        self.assertFalse(self.log.exists() and json.loads(self.log.read_text()).get("argv") == ["-p", "x"])

    def test_hidden_unless_requested(self):
        seen = []

        def h(method, path, headers, body):
            seen.append({t["function"]["name"] for t in body["tools"]})
            return chat_reply({"role": "assistant", "content": "ok"})
        srv = Mock(h)
        try:
            llm = A.LLM(srv.url + "/v1", None, "m", "ollama")
            A.turn(llm, [{"role": "system", "content": ""}], "rapikan kode ini")
            A.turn(llm, [{"role": "system", "content": ""}], "pakai claude untuk rapikan kode")
        finally:
            srv.close()
        self.assertNotIn("claude_code", seen[0])
        self.assertIn("claude_code", seen[1])


# ====================================================================== admin panel (proses terpisah)
class TestPanelSecurity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.home = TMP / "home-psec"
        (cls.home / ".arve").mkdir(parents=True)
        cls.port = free_port()
        (cls.home / ".arve" / ".env").write_text(
            f"ARVE_PANEL_PASSWORD=rahasia123\nARVE_PANEL_PORT={cls.port}\nOPENROUTER_API_KEY=sk-or-XYZ\nARVE_COMPANY=1\n")
        env = {**os.environ, "HOME": str(cls.home)}
        cls.proc = subprocess.Popen([sys.executable, str(pathlib.Path(A.__file__)), "--panel", "-p", "ollama",
                                     "--base-url", "http://127.0.0.1:9/v1"], cwd=workdir("psec"), env=env,
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        cls.base = f"http://127.0.0.1:{cls.port}"
        for _ in range(60):
            try:
                urllib.request.urlopen(cls.base + "/", timeout=1).close()
                break
            except OSError:
                time.sleep(0.1)

    @classmethod
    def tearDownClass(cls):
        cls.proc.kill()

    def req(self, path, body=None, headers=None, opener=None):
        h = {"Content-Type": "application/json", "X-Arve": "1", **(headers or {})}
        r = urllib.request.Request(self.base + path, None if body is None else json.dumps(body).encode(), h)
        try:
            with (opener or urllib.request.build_opener()).open(r, timeout=10) as x:
                return x.status, x.headers, x.read()
        except urllib.error.HTTPError as e:
            return e.code, e.headers, e.read()

    def test_dns_rebinding_host_rejected(self):
        self.assertEqual(self.req("/", headers={"Host": "evil.example.com"})[0], 421)
        self.assertEqual(self.req("/api/login", {"password": "rahasia123"}, headers={"Host": "evil.example.com"})[0], 421)
        self.assertEqual(self.req("/", headers={"Host": f"localhost:{self.port}"})[0], 200)

    def test_all_private_endpoints_need_auth(self):
        gets = ["/api/status", "/api/chat", "/api/models", "/api/company", "/api/tasks", "/api/approvals",
                "/api/jobs", "/api/skills", "/api/file?which=rules", "/api/env", "/api/logs"]
        posts = ["/api/chat", "/api/chat/confirm", "/api/chat/reset", "/api/grant", "/api/model", "/api/company/profile",
                 "/api/company/role", "/api/company/settings", "/api/company/run", "/api/tasks/add",
                 "/api/approvals/decide", "/api/jobs/add", "/api/jobs/run", "/api/skill", "/api/file", "/api/env",
                 "/api/mcp/reload", "/api/restart"]
        for p in gets:
            self.assertEqual(self.req(p)[0], 401, p)
        for p in posts:
            self.assertEqual(self.req(p, {})[0], 401, p)
            self.assertEqual(self.req(p, {}, headers={"X-Arve": ""})[0], 403, p)       # tanpa header anti-CSRF

    def test_secure_cookie_behind_https_and_no_autoyes(self):
        op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        code, headers, _ = self.req("/api/login", {"password": "rahasia123"}, headers={"X-Forwarded-Proto": "https"})
        self.assertEqual(code, 200)
        self.assertIn("Secure", headers.get("Set-Cookie"))
        self.assertIn("HttpOnly", headers.get("Set-Cookie"))
        self.req("/api/login", {"password": "rahasia123"}, opener=op)
        self.assertEqual(self.req("/api/autoyes", {"on": True}, opener=op)[0], 404)
        code, _, body = self.req("/api/env", opener=op)
        self.assertNotIn(b"sk-or-XYZ", body)


if __name__ == "__main__":
    unittest.main(verbosity=2)
