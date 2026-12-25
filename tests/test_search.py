"""grep dan list_files: baris sekitar, glob dengan folder, satu file, daftar file."""
import pathlib
import shutil
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from test_arve import A, workdir  # noqa: E402


class TestSearch(unittest.TestCase):
    def setUp(self):
        saved = (A.ROOT, A.WORKSPACE)
        A.ROOT = A.WORKSPACE = ws = workdir("cari")
        self.dir = ws / "cari-tmp"

        def restore():
            A.ROOT, A.WORKSPACE = saved
            shutil.rmtree(ws, ignore_errors=True)
        self.addCleanup(restore)
        files = {"src/a.ts": "satu\ndua\n    target()\nempat\nlima\nenam\ntujuh\n    Target()\n",
                 "src/dalam/b.tsx": "target\n", "catatan.md": "target\n", "gambar.bin": "target\x00\n"}
        for name, text in files.items():
            (self.dir / name).parent.mkdir(parents=True, exist_ok=True)
            (self.dir / name).write_text(text)

    def test_context_keeps_indent_and_separates_groups(self):
        out = A.t_grep("target\\(", "cari-tmp/src/a.ts", context=1, ignore_case=True)
        self.assertEqual(out.splitlines(), [
            "cari-tmp/src/a.ts-2- dua", "cari-tmp/src/a.ts:3:     target()", "cari-tmp/src/a.ts-4- empat", "--",
            "cari-tmp/src/a.ts-7- tujuh", "cari-tmp/src/a.ts:8:     Target()"])

    def test_single_file_and_old_format(self):
        self.assertEqual(A.t_grep("target", "cari-tmp/catatan.md"), "cari-tmp/catatan.md:1: target")

    def test_glob_with_folders_and_braces(self):
        out = A.t_grep("target", "cari-tmp", "src/**/*.{ts,tsx}", files_only=True)
        self.assertEqual(out.splitlines(), ["cari-tmp/src/a.ts (1)", "cari-tmp/src/dalam/b.tsx (1)"])
        self.assertEqual(A.t_list_files("cari-tmp", "src/*.ts*"), "cari-tmp/src/a.ts")
        self.assertIn("b.tsx", A.t_list_files("cari-tmp", "*.tsx"))

    def test_binary_is_skipped_and_bad_regex_explained(self):
        self.assertNotIn("gambar.bin", A.t_grep("target", "cari-tmp"))
        self.assertIn("regex tidak valid", A.t_grep("target(", "cari-tmp"))
        self.assertIn("tidak ada", A.t_grep("xyz", "cari-tmp", files_only="false").lower())

    def test_result_limit_with_context(self):
        (self.dir / "banyak.txt").write_text("x\n" * 500)
        out = A.t_grep("x", "cari-tmp/banyak.txt", context=2)
        self.assertEqual(sum(":" in line.split(" ")[0][-6:] for line in out.splitlines()), A.GREP_HITS)
        self.assertIn("dibatasi", out)


if __name__ == "__main__":
    unittest.main()
