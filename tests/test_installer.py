"""
Tes regresi keamanan installer (install.sh). Tanpa jaringan.

1. Validator path (mode `--check`, tanpa efek samping): WORK_DIR, home agent, folder program.
2. Instalasi sungguhan di HOME sementara yang HARUS berhenti sebelum mengubah apa pun:
   konfigurasi lama berbahaya, ARVE_WORK_DIR berbahaya, symlink yang ditanam, file bukan milik agent.
Instalasi lengkap yang valid (user `arve`, systemd) diuji di GitHub Actions (job `installer`).
"""
import os
import pathlib
import shutil
import stat
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
INSTALL = ROOT / "install.sh"
IS_ROOT = os.geteuid() == 0
HAS_TOOLS = shutil.which("bash") and shutil.which("realpath")


def check(kind, *args):
    r = subprocess.run(["bash", str(INSTALL), "--check", kind, *map(str, args)], capture_output=True, text=True)
    return r.returncode, (r.stdout + r.stderr).strip()


@unittest.skipUnless(HAS_TOOLS, "butuh bash & realpath")
class TestPathValidators(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = pathlib.Path(tempfile.mkdtemp(prefix="arve-inst-")).resolve()
        cls.home = cls.tmp / "home" / "arve"
        (cls.home / ".arve").mkdir(parents=True)
        (cls.home / "arve-workspace").mkdir()
        (cls.home / "ke-produksi").symlink_to("/etc")                  # symlink ke direktori sistem
        (cls.home / "ke-luar").symlink_to(cls.tmp)                     # symlink keluar home

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_workdir_dangerous_rejected(self):
        for p in ("/", "/var/www", "/var/www/html", "/home", "/root", "/etc", "/usr/local", "/srv", "/opt",
                  "/var", "/tmp", str(self.home / "ke-produksi"), str(self.home / "ke-produksi" / "x"),
                  str(self.home / "ke-luar"), str(self.home), str(self.home / ".arve"), str(self.home / ".arve" / "x"),
                  str(self.home / "arve-workspace" / ".." / ".." / ".."), "relatif/path", "~/x"):
            code, msg = check("workdir", p, self.home)
            self.assertNotEqual(code, 0, f"{p} seharusnya ditolak ({msg})")

    def test_workdir_valid_accepted(self):
        for p in (self.home / "arve-workspace", self.home / "proyek" / "baru"):
            code, msg = check("workdir", p, self.home)
            self.assertEqual(code, 0, f"{p}: {msg}")

    def test_home_rules(self):
        bad = [("/var/www", 1, 1, 0), ("/", 1, 1, 0), ("/root", 1, 1, 0), ("/home", 1, 1, 0), ("/etc", 0, 1, 1),
               ("/var/lib/x", 0, 0, 0), ("/tmp/x", 1, 1, 0)]
        for p, sep, root, asroot in bad:
            self.assertNotEqual(check("home", p, sep, root, asroot)[0], 0, p)
        good = [("/home/arve", 1, 1, 0), ("/root", 0, 1, 1), ("/home/budi", 0, 0, 0)]
        for p, sep, root, asroot in good:
            self.assertEqual(check("home", p, sep, root, asroot)[0], 0, p)

    def test_home_symlink_rejected_for_separate_user(self):
        link = self.tmp / "home" / "palsu"
        link.symlink_to(self.home)
        code, msg = check("home", link, 1, 1, 0)
        self.assertNotEqual(code, 0, msg)

    def test_appdir_rules(self):
        for p in ("/", "/opt", "/usr/local/bin", "/etc/arve", "/home/arve/app", "/tmp/app", str(self.home / "x")):
            self.assertNotEqual(check("appdir", p, self.home, 1)[0], 0, p)
        self.assertEqual(check("appdir", "/opt/arve-agent", self.home, 1)[0], 0)
        self.assertEqual(check("appdir", str(self.home / "app"), self.home, 0)[0], 0)   # non-root, home sendiri


@unittest.skipUnless(HAS_TOOLS, "butuh bash & realpath")
class TestInstallerAbortsSafely(unittest.TestCase):
    """Menjalankan install.sh sungguhan; semua kasus harus berhenti SEBELUM operasi filesystem."""

    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="arve-inst-run-")).resolve()
        self.home = self.tmp / "home"
        self.conf = self.home / ".arve"
        self.conf.mkdir(parents=True)
        (self.conf / ".env").write_text("OPENROUTER_API_KEY=sk-test\n")
        os.chmod(self.conf / ".env", 0o600)
        self.app = pathlib.Path(f"/opt/arve-test-{os.getpid()}-{id(self)}") if IS_ROOT else self.home / "app"
        self.canary = self.tmp / "canary"
        self.canary.write_text("JANGAN-DIUBAH")
        os.chmod(self.canary, 0o640)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)
        if IS_ROOT and self.app.exists() and str(self.app).startswith("/opt/arve-test-"):
            shutil.rmtree(self.app, ignore_errors=True)

    def run_install(self, **env):
        e = {k: v for k, v in os.environ.items() if not k.startswith("ARVE_")}
        e.update(HOME=str(self.home), ARVE_NONINTERACTIVE="1", ARVE_APP_DIR=str(self.app), **env)
        if IS_ROOT:
            e["ARVE_RUN_AS_ROOT"] = "1"        # tanpa membuat user sistem di mesin uji
        return subprocess.run(["bash", str(INSTALL)], env=e, capture_output=True, text=True, timeout=120)

    def assert_aborted_cleanly(self, r, words):
        out = r.stdout + r.stderr
        self.assertNotEqual(r.returncode, 0, out)
        self.assertIn("Tidak aman", out)
        for w in words:
            self.assertIn(w, out)
        self.assertNotIn("1/6", out)                                    # berhenti sebelum langkah apa pun
        self.assertFalse(self.app.exists(), "folder program tidak boleh dibuat")
        self.assertEqual((self.conf / ".env").read_text(), "OPENROUTER_API_KEY=sk-test\n")
        self.assertEqual(self.canary.read_text(), "JANGAN-DIUBAH")
        self.assertEqual(stat.S_IMODE(self.canary.stat().st_mode), 0o640)

    def test_reinstall_with_dangerous_old_workdir(self):
        for bad in ("/var/www", "/", "/etc", "/home", "/root"):
            (self.conf / "workdir").write_text(bad + "\n")
            r = self.run_install()
            self.assert_aborted_cleanly(r, ["konfigurasi lama"])
            self.assertEqual((self.conf / "workdir").read_text(), bad + "\n")   # tidak diubah/dipindah

    def test_dangerous_env_workdir(self):
        for bad in ("/", "/var/www", str(self.home)):
            self.assert_aborted_cleanly(self.run_install(ARVE_WORK_DIR=bad), ["ARVE_WORK_DIR"])

    def test_workdir_symlink_to_production(self):
        (self.home / "ws").symlink_to("/etc")
        self.assert_aborted_cleanly(self.run_install(ARVE_WORK_DIR=str(self.home / "ws")), ["/etc"])

    def test_planted_env_symlink(self):
        (self.conf / ".env").rename(self.conf / ".env.asli")
        (self.conf / ".env").symlink_to(self.canary)                    # serangan: arahkan .env ke file lain
        r = self.run_install()
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("symlink", r.stdout + r.stderr)
        self.assertEqual(self.canary.read_text(), "JANGAN-DIUBAH")
        self.assertEqual(stat.S_IMODE(self.canary.stat().st_mode), 0o640)
        self.assertFalse(self.app.exists())

    def test_planted_workdir_file_symlink(self):
        (self.conf / "workdir").symlink_to(self.canary)
        r = self.run_install()
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual(self.canary.read_text(), "JANGAN-DIUBAH")

    def test_conf_dir_symlink(self):
        shutil.rmtree(self.conf)
        target = self.tmp / "conf-asli"
        target.mkdir()
        self.conf.symlink_to(target)
        r = self.run_install()
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual(list(target.iterdir()), [])

    @unittest.skipUnless(IS_ROOT, "butuh root untuk membuat file milik user lain")
    def test_foreign_owned_file_in_conf(self):
        f = self.conf / "milik-orang-lain"
        f.write_text("x")
        os.chown(f, 65534, 65534)                                        # nobody
        r = self.run_install()
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("bukan milik", r.stdout + r.stderr)
        self.assertEqual(f.stat().st_uid, 65534)                         # TIDAK di-chown otomatis


if __name__ == "__main__":
    unittest.main(verbosity=2)
