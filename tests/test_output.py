"""Output perintah dirapatkan sebelum masuk riwayat."""
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from test_arve import A  # noqa: E402


class TestCompactOutput(unittest.TestCase):
    def test_colors_and_progress_are_removed(self):
        raw = "\x1b[32mok\x1b[0m\r\nunduh 10%\runduh 60%\runduh 100%\nselesai"
        self.assertEqual(A.compact_output(raw), "ok\nunduh 100%\nselesai")

    def test_only_long_repeats_are_collapsed(self):
        self.assertEqual(A.compact_output("}\n}\n}"), "}\n}\n}")
        self.assertEqual(A.compact_output("x\n" * 50 + "akhir"), "x\n…(baris di atas berulang 49× lagi)\nakhir")

    def test_long_output_keeps_the_end(self):
        data = "\n".join(f"baris {i}" for i in range(20000)) + "\nFAILED: tes_gaji"
        out = A._clip_output("exit=1", data)
        self.assertTrue(out.startswith("exit=1\nbaris 0"))
        self.assertTrue(out.endswith("FAILED: tes_gaji"))
        self.assertLess(len(out), A.MAX_OUT + 100)

    def test_very_large_output_of_a_command_keeps_the_end(self):
        out = A.run_argv(["python3", "-c", "for i in range(60000): print('baris', i)\nprint('PALING AKHIR')"],
                         False, 30)
        self.assertIn("PALING AKHIR", out)


if __name__ == "__main__":
    unittest.main()
